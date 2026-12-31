"""Character Customization Engine — 8-direction faces (all 9 species M/F), Kobold frills, hairs & accessories.

Matches Alikhann's exact head-layer specification (`tools/rostos.py`, `tools/cabelos.py`, `tools/povos.py`):
  - Canvas: 448x56 RGBA PNG (8 directions x 56x56, MID=(28,28), order S/SE/E/NE/N/NW/W/SW)
  - Strictly binary alpha (0 or 255), >= 2px transparent safety margin
  - Tintable parts (Kobold frills, hairs, Isok tufts): pure grayscale ramp (R==G==B) for Godot tinting
"""
from __future__ import annotations

import base64
import html
import io
import json
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

HS = 56
MID = 28
DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
SPECIES_LIST = ("humano", "elfo", "anao", "halfling", "goblin", "isok", "amurrun", "fungo", "kobold")
FACE_STYLES = ("sereno", "severo", "astuto", "ancestral")
GENDERS = ("m", "f")

# Pure grayscale tintable ramp (outline=30 .. highlight=250) matching cabelos.py / rostos.py.
G_OUT = (30, 30, 30)
G1 = (74, 74, 74)
G2 = (104, 104, 104)
G3 = (140, 140, 140)
G4 = (178, 178, 178)
G5 = (220, 220, 220)
G6 = (250, 250, 250)

INK = (22, 16, 22)
WHITE = (244, 240, 232)
GOLD = (212, 164, 68)
GOLD_HI = (250, 222, 134)
GOLD_DK = (128, 90, 32)
SILVER = (178, 188, 206)
SILVER_HI = (232, 238, 246)
RED = (168, 44, 48)
RED_LO = (112, 28, 36)
CRIMSON = (204, 58, 62)
TEAL = (84, 206, 204)
TEAL_DK = (36, 114, 122)
LEAF = (74, 136, 62)
LEAF_HI = (132, 194, 88)
LEAF_DK = (38, 76, 36)
LEATHER = (96, 62, 46)
LEATHER_DK = (52, 34, 28)
SCAR = (196, 92, 82)
SCAR_LO = (142, 54, 54)
CLOTH_DARK = (46, 48, 62)
CLOTH_MID = (78, 82, 104)

# Alikhann's 13 hair/scale tint hexes from data/looks.json (fallback if unavailable).
DEFAULT_TINTS = [
    ("#262228", "Preto"), ("#5c3c28", "Castanho"), ("#8c5c34", "Mel"), ("#c89c54", "Loiro"),
    ("#9c3e2a", "Ruivo"), ("#a8a4a2", "Grisalho"), ("#e2ddd4", "Branco"), ("#4c6e46", "Musgo"),
    ("#3c5e8c", "Cobalto"), ("#7c3e4c", "Vinho"), ("#b85e36", "Cobre"), ("#4c8e8c", "Turquesa"), ("#6c4c7c", "Ameixa"),
]

# Species palettes for faces & demo compositing.
SPECIES_PALETTES: dict[str, dict] = {
    "humano":   {"skin": (214, 174, 140), "hi": (238, 204, 172), "sh": (166, 122, 92),  "eye": (64, 96, 122),  "brow": (86, 54, 40),   "lip": (176, 94, 86),  "ear": (204, 152, 126), "w": 5, "h": 6, "snout": False},
    "elfo":     {"skin": (228, 198, 174), "hi": (248, 226, 206), "sh": (182, 146, 122), "eye": (74, 148, 118), "brow": (122, 96, 62),  "lip": (184, 104, 96), "ear": (224, 186, 160), "w": 5, "h": 6, "snout": False},
    "anao":     {"skin": (202, 154, 120), "hi": (226, 182, 148), "sh": (150, 104, 76),  "eye": (92, 68, 48),   "brow": (94, 58, 38),   "lip": (162, 86, 76),  "ear": (190, 138, 108), "w": 6, "h": 6, "snout": False},
    "halfling": {"skin": (218, 178, 142), "hi": (240, 206, 172), "sh": (172, 128, 96),  "eye": (96, 124, 74),  "brow": (106, 72, 46),  "lip": (188, 102, 92), "ear": (210, 164, 130), "w": 6, "h": 5, "snout": False},
    "goblin":   {"skin": (111, 148, 70),  "hi": (151, 184, 88),  "sh": (70, 104, 58),   "eye": (240, 204, 76), "brow": (46, 68, 44),   "lip": (132, 72, 68),  "ear": (184, 112, 92),  "w": 5, "h": 6, "snout": False},
    "isok":     {"skin": (138, 126, 118), "hi": (176, 164, 154), "sh": (92, 82, 76),    "eye": (40, 28, 30),   "brow": (66, 56, 54),   "lip": (178, 106, 106),"ear": (184, 122, 122), "w": 5, "h": 6, "snout": True},
    "amurrun":  {"skin": (213, 132, 63),  "hi": (248, 212, 156), "sh": (152, 84, 42),   "eye": (140, 196, 92), "brow": (106, 52, 32),  "lip": (196, 104, 104),"ear": (216, 138, 128), "w": 6, "h": 6, "snout": True},
    "fungo":    {"skin": (196, 178, 146), "hi": (228, 214, 184), "sh": (138, 118, 92),  "eye": (44, 34, 46),   "brow": (94, 74, 58),   "lip": (142, 110, 92), "ear": (174, 146, 116), "w": 5, "h": 6, "snout": False},
    "kobold":   {"skin": (189, 81, 54),   "hi": (228, 152, 104), "sh": (126, 44, 36),   "eye": (244, 208, 76), "brow": (74, 26, 30),   "lip": (164, 74, 70),  "ear": (124, 90, 60),   "w": 6, "h": 6, "snout": True},
}

KOBOLD_FRILLS = (
    "frill_leque",
    "frill_espinhos",
    "frill_chifres_longos",
    "frill_chifres_ariete",
    "frill_coroa_real",
    "frill_barbela",
    "frill_crista_alta",
    "frill_quebrado",
)

NEW_HAIRS = (
    "cab_lobo",
    "cab_undercut",
    "cab_viking_tranca",
    "cab_ondas_longas",
    "cab_coque_duplo",
    "cab_meio_preso",
    "cab_franja_olho",
    "cab_crespo_curto",
    "isok_cab_mohawk_tranca",
    "isok_cab_orelha_laco",
    "fungo_cab_amanita",
    "fungo_cab_morel",
)

NEW_ACCESSORIES = (
    "marca_oculos",
    "marca_monoculo",
    "marca_argola_nariz",
    "marca_piercing_sobrancelha",
    "marca_flor_orelha",
    "marca_diadema_runa",
    "marca_mascara_meia",
    "marca_cicatriz_garra",
    "marca_runas_arcanas",
    "marca_lenco_pirata",
    "marca_coroa_folhas",
    "marca_aneis_chifre",
)

ASYMMETRIC_PARTS = {
    "frill_quebrado",
    "cab_franja_olho",
    "isok_cab_orelha_laco",
    "marca_monoculo",
    "marca_piercing_sobrancelha",
    "marca_flor_orelha",
    "marca_cicatriz_garra",
}


def _strip_from_dict(table: dict[int, dict[tuple[int, int], tuple[int, int, int]]], mirror_missing: bool = True, outline: tuple[int, int, int] | None = None) -> Image.Image:
    """Render 8-direction 448x56 RGBA strip from per-direction {(dx,dy): (r,g,b)} maps."""
    sheet = Image.new("RGBA", (HS * 8, HS), (0, 0, 0, 0))
    px = sheet.load()
    for d in range(8):
        mir = mirror_missing and d not in table and d > 4
        src = table.get(8 - d if mir else d, {})
        cell: dict[tuple[int, int], tuple[int, int, int]] = {}
        for (dx, dy), col in src.items():
            # Mirror strictly around pixel-grid center (HS-1)/2 to match ImageOps.mirror().
            x = (HS - 1 - (MID + dx)) if mir else (MID + dx)
            y = MID + dy
            if 2 <= x < HS - 2 and 2 <= y < HS - 2:
                cell[(x, y)] = col
        if outline is not None:
            for (x, y) in list(cell.keys()):
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + ox, y + oy
                    if (nx, ny) not in cell and 2 <= nx < HS - 2 and 2 <= ny < HS - 2:
                        cell[(nx, ny)] = outline
        ox0 = d * HS
        for (x, y), col in cell.items():
            px[ox0 + x, y] = (col[0], col[1], col[2], 255)
    return sheet


def _line_pts(pts_dict: dict, x0: int, y0: int, x1: int, y1: int, col: tuple[int, int, int]) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        u = i / steps
        pts_dict[(int(round(x0 + (x1 - x0) * u)), int(round(y0 + (y1 - y0) * u)))] = col


def _ellipse_pts(pts_dict: dict, cx: float, cy: float, rx: float, ry: float, col: tuple[int, int, int]) -> None:
    for y in range(int(math.floor(cy - ry)) - 1, int(math.ceil(cy + ry)) + 2):
        for x in range(int(math.floor(cx - rx)) - 1, int(math.ceil(cx + rx)) + 2):
            if ((x - cx) / max(rx, 0.5)) ** 2 + ((y - cy) / max(ry, 0.5)) ** 2 <= 1.0:
                pts_dict[(x, y)] = col


def _put_box(pts_dict: dict, x0: int, y0: int, x1: int, y1: int, col: tuple[int, int, int]) -> None:
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            pts_dict[(x, y)] = col


# ------------------------------------------------------------------ A. Faces (9 species x 2 genders x 4 styles)

def _build_base_head(species: str, gender: str, d: int) -> dict[tuple[int, int], tuple[int, int, int]]:
    sp = SPECIES_PALETTES[species]
    sk, hi, sh = sp["skin"], sp["hi"], sp["sh"]
    rx = sp["w"] - (0.3 if gender == "f" else 0.0)
    ry = sp["h"] - (0.3 if species == "halfling" else 0.0)
    pts: dict[tuple[int, int], tuple[int, int, int]] = {}
    _ellipse_pts(pts, 0, -0.5, rx, ry, sk)
    # Top-left key highlight & lower-right shade for clear 3D volume (no pillow shading!).
    for (x, y) in list(pts.keys()):
        if y <= -2 and x <= 1:
            pts[(x, y)] = hi
        elif y >= 3 or (d in (0, 1, 2) and x >= 3):
            pts[(x, y)] = sh
    # Species silhouettes (snouts / ears / throat / jaw)
    if sp["snout"]:
        if d == 0:
            _put_box(pts, -2, 1, 2, 3, hi if species != "kobold" else (236, 196, 154))
        elif d == 1:
            _put_box(pts, 1, 0, 5, 3, hi if species != "kobold" else (236, 196, 154))
        elif d == 2:
            _put_box(pts, 3, 0, 7, 3, hi if species != "kobold" else (236, 196, 154))
    if species == "kobold" and d in (0, 1, 2):
        _put_box(pts, -2 + d, 4, 2 + d, 5, (238, 198, 154))  # lighter throat scales
    if species in ("elfo", "goblin") and d in (0, 4):
        span = 3 if species == "elfo" else 5
        for side in (-1, 1):
            _line_pts(pts, side * int(rx), -1, side * (int(rx) + span), -3 if species == "elfo" else -2, sp["ear"])
    if species == "amurrun" and d in (0, 4):
        for side in (-1, 1):
            _put_box(pts, side * 3 - (1 if side < 0 else 0), -8, side * 4 + (0 if side < 0 else 0), -5, sk)
            if d == 0:
                pts[(side * 3, -6)] = sp["ear"]
    if species == "isok" and d in (0, 4):
        for side in (-1, 1):
            _ellipse_pts(pts, side * 5, -6, 2.2, 2.2, sk)
            if d == 0:
                pts[(side * 5, -6)] = sp["ear"]
    if species == "anao" and d in (0, 1, 2):
        # Broad squared dwarven jaw & strong cheekbones (both M and F — never a shrunken human).
        if gender == "m":
            _put_box(pts, -5 + d, 2, 5 + d // 2, 5, sk)
            _put_box(pts, -4 + d, 4, 4 + d // 2, 5, sh)
        else:
            _put_box(pts, -4 + d, 2, 4 + d // 2, 4, sk)
            _put_box(pts, -3 + d, 4, 3 + d // 2, 4, sh)
        # Sculpted brow ridge shelf catching top-left light
        if d == 0:
            _line_pts(pts, -4, -3, 4, -3, hi)
        elif d == 1:
            _line_pts(pts, -2, -3, 5, -3, hi)
        elif d == 2:
            _line_pts(pts, 1, -3, 5, -3, hi)
        # Prominent bulbous dwarven nose (3-tone: bridge + tip highlight + under-shadow)
        if d == 0:
            _put_box(pts, -1, -1, 1, 1, sk)
            pts[(-1, 0)] = hi
            pts[(0, 0)] = hi
            pts[(0, 1)] = hi if gender == "f" else sk
            pts[(1, 1)] = sk
            _line_pts(pts, -1, 2, 1, 2, sh)
            if gender == "m":
                pts[(-2, 1)] = sk
                pts[(2, 1)] = sh
        elif d == 1:
            _put_box(pts, 2, -1, 4, 1, sk)
            pts[(3, 0)] = hi
            pts[(4, 0)] = hi
            _line_pts(pts, 2, 2, 4, 2, sh)
        elif d == 2:
            _put_box(pts, 4, -1, 6, 1, sk)
            pts[(5, 0)] = hi
            pts[(6, 0)] = hi
            _line_pts(pts, 4, 2, 6, 2, sh)
    return pts


def _paint_face_features(pts: dict, species: str, gender: str, style: str, d: int) -> None:
    if d in (3, 4):
        # Back / back-three-quarter: subtle species nape/scale/stripe markings only.
        if species == "amurrun":
            for y in (-3, -1, 1):
                pts[(0, y)] = SPECIES_PALETTES[species]["sh"]
        elif species == "kobold":
            for y in (-4, -2, 0, 2):
                pts[(0, y)] = (74, 26, 30)
        return

    sp = SPECIES_PALETTES[species]
    eye, brow, lip = sp["eye"], sp["brow"], sp["lip"]
    sx = 0 if d == 0 else (2 if d == 1 else 3)
    ey = -1 if species != "halfling" else 0
    # Eye positions
    eyes = [(-2, ey), (2, ey)] if d == 0 else ([(-1, ey), (3, ey)] if d == 1 else [(3, ey)])
    if species == "anao":
        # Heavy overhanging V-brow ridge shadowing deep vivid eyes (Warcraft/LOTR scowl).
        brow_dk = (max(0, brow[0] - 28), max(0, brow[1] - 20), max(0, brow[2] - 16))
        eyes_d = [(-3, -1), (3, -1)] if d == 0 else ([(-1, -1), (4, -1)] if d == 1 else [(3, -1)])
        vivid_eye = (72, 168, 128) if gender == "f" else (78, 146, 206)
        if style == "ancestral":
            vivid_eye = (224, 178, 72)
        elif style == "severo":
            vivid_eye = (92, 174, 224)
        for ex, y in eyes_d:
            # Deep shadowed socket + bright iris dot
            pts[(ex, y - 1)] = brow_dk
            pts[(ex, y)] = INK
            pts[(ex, y + 1)] = vivid_eye
            if d == 0:
                inner_x = ex + (1 if ex < 0 else -1)
                outer_x = ex + (-1 if ex < 0 else 1)
                pts[(inner_x, y - 1)] = brow_dk if style != "astuto" else brow
                pts[(outer_x, y - 2 if style in ("severo", "ancestral") else y - 1)] = brow
                if style == "astuto" and ex > 0:
                    pts[(ex, y - 2)] = brow
                if gender == "f":
                    pts[(ex, y)] = INK
                    pts[(outer_x, y)] = INK  # bold expressive lash
                    pts[(ex, y + 1)] = vivid_eye
        # Nose furrow & brow shadow in V
        if d == 0:
            pts[(0, -2)] = sp["sh"] if style == "sereno" else brow_dk
            # Re-sculpt crisp bulbous nose tip so brow shadow never eats it.
            pts[(0, 0)] = sp["hi"]
            pts[(-1, 0)] = sp["hi"]
            pts[(1, 0)] = sp["skin"]
            pts[(-1, 1)] = sp["skin"]
            pts[(0, 1)] = sp["hi"] if gender == "f" else sp["skin"]
            pts[(1, 1)] = sp["sh"]
            _line_pts(pts, -1, 2, 1, 2, sp["sh"])
        # Strong cheekbones & grim mouth
        my = 3
        if style == "severo":
            _line_pts(pts, sx - 2, my, sx + 2, my, INK)
            if d == 0:
                pts[(-2, my + 1)] = sp["sh"]
                pts[(2, my + 1)] = sp["sh"]
        elif style == "astuto":
            _line_pts(pts, sx - 1, my, sx + 1, my, lip if gender == "f" else INK)
            pts[(sx + 2, my - 1)] = lip if gender == "f" else INK
        elif style == "ancestral":
            _line_pts(pts, sx - 1, my, sx + 1, my, lip if gender == "f" else INK)
            if d in (0, 1):
                pts[(sx, -4)] = GOLD_HI
                pts[(sx, -3)] = GOLD
                pts[(sx - 1, -4)] = GOLD_DK
                pts[(sx + 1, -4)] = GOLD_DK
        else:
            _line_pts(pts, sx - 1, my, sx + 1, my, lip if gender == "f" else (112, 58, 52))
        if gender == "f" and d in (0, 1):
            blush = (min(255, sp["skin"][0] + 18), max(0, sp["skin"][1] - 16), max(0, sp["skin"][2] - 10))
            if d == 0:
                pts[(-3, 2)] = blush
                pts[(3, 2)] = blush
            else:
                pts[(0, 2)] = blush
        return
    for ex, y in eyes:
        if style == "severo":
            pts[(ex, y)] = INK
            pts[(ex, y + 1)] = eye
            pts[(ex, y - 1)] = brow
        elif style == "astuto":
            pts[(ex, y)] = eye
            pts[(ex + (1 if ex > 0 else -1), y)] = WHITE
            pts[(ex, y - 2 if ex > 0 else y - 1)] = brow  # cocked skeptical brow!
        elif style == "ancestral":
            pts[(ex, y)] = INK
            pts[(ex, y + 1)] = eye if species != "fungo" else TEAL
            pts[(ex, y + 2)] = sp["sh"]  # weathered under-eye line
        else:  # sereno
            pts[(ex, y)] = WHITE
            pts[(ex, y + 1)] = eye
            pts[(ex, y - 1)] = brow
        if gender == "f":
            pts[(ex, y - 1)] = INK  # crisp upper lash
            if d == 0:
                pts[(ex + (-1 if ex < 0 else 1), y - 1)] = INK

    # Mouth & nose / fangs / snout nose
    my = 2 if species != "halfling" else 2
    if sp["snout"]:
        nx = 0 if d == 0 else (4 if d == 1 else 6)
        pts[(nx, 1)] = (196, 104, 104) if species != "kobold" else (74, 26, 30)
    if style == "severo":
        _line_pts(pts, sx - 1, my, sx + 1, my, INK)
        if species in ("goblin", "kobold", "amurrun"):
            pts[(sx - 1, my + 1)] = WHITE
            pts[(sx + 1, my + 1)] = WHITE
    elif style == "astuto":
        _line_pts(pts, sx - 1, my, sx, my, lip if gender == "f" else INK)
        pts[(sx + 1, my - 1)] = lip if gender == "f" else INK  # sly smirk
    elif style == "ancestral":
        _line_pts(pts, sx - 1, my, sx + 1, my, lip if gender == "f" else INK)
        # Signature species heritage mark
        if species == "humano" or species == "elfo":
            pts[(sx, -3)] = TEAL if species == "elfo" else GOLD
        elif species == "anao":
            _line_pts(pts, -3 + sx, 0, -2 + sx, 0, brow)
        elif species == "fungo":
            pts[(-2 + sx, -4)] = (232, 224, 188)
            pts[(2 + sx, -3)] = (232, 224, 188)
        elif species == "kobold":
            pts[(-2 + sx, -3)] = GOLD_HI
            pts[(2 + sx, -3)] = GOLD_HI
        else:
            pts[(sx, -3)] = sp["sh"]
    else:
        _line_pts(pts, sx - 1, my, sx + 1, my, lip if gender == "f" else (112, 58, 52))
    if gender == "f" and d in (0, 1):
        # Soft cheek blush / highlight
        pts[(-3 + d, 1)] = (min(255, sp["skin"][0] + 18), max(0, sp["skin"][1] - 12), max(0, sp["skin"][2] - 8))


def generate_face_strip(species: str, gender: str, style: str) -> Image.Image:
    table: dict[int, dict] = {}
    for d in range(5):
        pts = _build_base_head(species, gender, d)
        _paint_face_features(pts, species, gender, style, d)
        table[d] = pts
    # Astuto keeps asymmetric brow/smirk across all 8 directions explicitly.
    if style == "astuto":
        for d in (5, 6, 7):
            pts = _build_base_head(species, gender, 8 - d)
            pts = {(-x, y): c for (x, y), c in pts.items()}
            _paint_face_features(pts, species, gender, style, 0 if d == 0 else (1 if d == 7 else 2))
            table[d] = pts
        return _strip_from_dict(table, mirror_missing=False, outline=INK)
    return _strip_from_dict(table, mirror_missing=True, outline=INK)


# ------------------------------------------------------------------ B. Kobold Frills (8 grayscale-tintable strips)

def generate_kobold_frill(frill_id: str) -> Image.Image:
    """Pure grayscale (R==G==B) 8-direction Kobold frill/horn/crest strip."""
    table: dict[int, dict] = {}
    for d in range(8 if frill_id == "frill_quebrado" else 5):
        pts: dict[tuple[int, int], tuple[int, int, int]] = {}
        back = d in (3, 4, 5)
        shade = G2 if back else G4
        hi = G3 if back else G5
        dk = G1

        if frill_id == "frill_leque":
            # Lush webbed 5-spine open dragon frill fan hugging both sides of the skull.
            if d in (0, 4):
                for s in (-1, 1):
                    _ellipse_pts(pts, s * 8.5, -1, 4.2, 5.2, shade)
                    for ang_i, (ex, ey) in enumerate(((11, -7), (13, -3), (13, 1), (11, 5))):
                        _line_pts(pts, s * 5, -3 + ang_i * 2, s * ex, ey, hi if ang_i % 2 == 0 else G5)
            elif d in (1, 3, 5, 7):
                s = -1 if d in (1, 3) else 1
                _ellipse_pts(pts, s * 8.0, -1, 3.8, 4.8, shade)
                for ang_i, (ex, ey) in enumerate(((11, -6), (12, -2), (12, 2), (10, 5))):
                    _line_pts(pts, s * 4, -3 + ang_i * 2, s * ex, ey, hi)
                _line_pts(pts, -s * 5, -3, -s * 8, -5, dk)
            else:
                s = -1 if d == 2 else 1
                _ellipse_pts(pts, s * 7.5, -1, 3.4, 4.8, shade)
                for ang_i, (ex, ey) in enumerate(((10, -6), (11, -2), (11, 2), (9, 5))):
                    _line_pts(pts, s * 4, -3 + ang_i * 2, s * ex, ey, hi)

        elif frill_id == "frill_espinhos":
            # Swept-back serrated dorsal spines.
            if d in (0, 4):
                for y_i, (xoff, yy) in enumerate(((0, -10), (-3, -9), (3, -9), (-5, -6), (5, -6))):
                    _line_pts(pts, xoff, yy + 3, xoff + (xoff // 2), yy - 2, G5 if not back else G3)
            else:
                s = -1 if d in (1, 2, 3) else 1
                for yy in (-8, -5, -2, 1):
                    _line_pts(pts, s * 3, yy, s * 10, yy - 3, G5 if not back else G3)
                    pts[(s * 8, yy - 1)] = G2

        elif frill_id == "frill_chifres_longos":
            # Bold tapered swept-back drake horns + cheek fins.
            for s in (-1, 1):
                if d in (2, 6) and ((d == 2 and s > 0) or (d == 6 and s < 0)):
                    continue
                _put_box(pts, min(s * 4, s * 6), -7, max(s * 4, s * 6), -5, G2)
                _line_pts(pts, s * 4, -6, s * 9, -11, shade)
                _line_pts(pts, s * 5, -5, s * 10, -10, shade)
                _line_pts(pts, s * 9, -11, s * 13, -13, G5 if not back else G3)
                _line_pts(pts, s * 5, -1, s * 9, 1, dk)

        elif frill_id == "frill_chifres_ariete":
            # Thick curved ram horns hugging the sides of the skull.
            for s in (-1, 1):
                if d in (2, 6) and ((d == 2 and s > 0) or (d == 6 and s < 0)):
                    continue
                _ellipse_pts(pts, s * 6.5, -5.5, 2.8, 3.0, shade)
                _ellipse_pts(pts, s * 6.5, -5.0, 1.0, 1.2, G1)
                _line_pts(pts, s * 5, -8, s * 8, -7, hi)
                _line_pts(pts, s * 8, -3, s * 6, -1, G4)

        elif frill_id == "frill_coroa_real":
            # 4-horn royal draconic crown rising symmetrically.
            if d in (0, 4):
                for hx, hy in ((-6, -12), (-2, -14), (2, -14), (6, -12)):
                    _line_pts(pts, hx // 2, -7, hx, hy, G5 if abs(hx) == 2 else G4)
                _put_box(pts, -6, -7, 6, -6, G2)
            else:
                s = -1 if d in (1, 2, 3) else 1
                for hx, hy in ((s * 6, -12), (0, -14), (-s * 4, -12)):
                    _line_pts(pts, hx // 2, -7, hx, hy, G5 if hx == 0 else G4)
                _put_box(pts, -5, -7, 5, -6, G2)

        elif frill_id == "frill_barbela":
            # Throat dewlap / lower-jaw gills.
            if d in (0, 1, 7):
                _ellipse_pts(pts, 0, 5, 4.5, 3.0, shade)
                for s in (-1, 1):
                    _line_pts(pts, s * 4, 2, s * 9, 4, hi)
                    _line_pts(pts, s * 4, 4, s * 8, 6, dk)
            elif d in (2, 6):
                s = -1 if d == 2 else 1
                _line_pts(pts, s * 2, 3, s * 8, 5, hi)
                _put_box(pts, -2, 4, 3, 6, shade)
            else:
                for s in (-1, 1):
                    _line_pts(pts, s * 4, 3, s * 8, 5, dk)

        elif frill_id == "frill_crista_alta":
            # Tall central dragon crest running forehead to nape.
            if d in (0, 4):
                _put_box(pts, -1, -15, 1, -6, G4)
                _put_box(pts, 0, -15, 0, -7, G5)
                for s in (-1, 1):
                    pts[(s * 2, -9)] = G2
            else:
                s = -1 if d in (1, 2, 3) else 1
                for i in range(6):
                    _line_pts(pts, -s * 2 + s * i, -8 - (2 if i % 2 == 0 else 0), s * 2 + s * i, -14 + i // 2, G5 if i % 2 == 0 else G3)

        else:  # frill_quebrado (veteran asymmetric broken left horn + notched frill)
            # Right intact long horn
            _line_pts(pts, 4, -6, 10, -11, G4)
            _line_pts(pts, 10, -11, 14, -14, G5)
            # Left snapped stump!
            _line_pts(pts, -4, -6, -7, -8, G2)
            pts[(-8, -8)] = G5  # pale broken cross-section
            # Intact right cheek frill, torn left frill
            _line_pts(pts, 5, -2, 12, -4, G4)
            _line_pts(pts, 5, 1, 11, 3, G3)
            _line_pts(pts, -5, 0, -9, 1, G2)
            if d in (3, 4, 5):
                pts = {(x, y): G2 if c == G4 else (G3 if c == G5 else c) for (x, y), c in pts.items()}

        table[d] = pts
    return _strip_from_dict(table, mirror_missing=(frill_id != "frill_quebrado"), outline=G_OUT)


# ------------------------------------------------------------------ C. New Hairstyles & Caps (12 strips)

def generate_hair_or_cap(hair_id: str) -> Image.Image:
    table: dict[int, dict] = {}
    is_fungo = hair_id.startswith("fungo_cab_")
    is_isok = hair_id.startswith("isok_cab_")
    is_asym = hair_id in ASYMMETRIC_PARTS

    for d in range(8 if is_asym else 5):
        pts: dict[tuple[int, int], tuple[int, int, int]] = {}
        back = d in (3, 4, 5)
        shade = G2 if back else G3
        hi = G4 if back else G5

        if hair_id == "fungo_cab_amanita":
            cap_col, cap_hi, spot = (182, 42, 46), (222, 82, 78), WHITE
            _ellipse_pts(pts, 0, -7, 11.0, 5.5, cap_col)
            _put_box(pts, -10, -4, 10, -3, (226, 212, 184))  # gills underside
            for sx, sy in ((-6, -8), (0, -10), (6, -8), (-3, -6), (4, -6)):
                _ellipse_pts(pts, sx, sy, 1.3, 1.0, spot)
            _line_pts(pts, -6, -9, 2, -10, cap_hi)

        elif hair_id == "fungo_cab_morel":
            cap_col, ridge_dk, ridge_hi = (146, 106, 68), (88, 60, 38), (192, 152, 106)
            _ellipse_pts(pts, 0, -9, 7.5, 8.0, cap_col)
            for ry in range(-15, -3, 3):
                for rx in range(-5, 6, 3):
                    if ((rx) / 7.0) ** 2 + ((ry + 9) / 7.5) ** 2 <= 0.85:
                        pts[(rx, ry)] = ridge_dk
                        pts[(rx + 1, ry)] = ridge_hi

        elif hair_id == "isok_cab_mohawk_tranca":
            for yy in range(-12, -3):
                pts[(0, yy)] = hi if yy % 2 == 0 else shade
                pts[(1, yy)] = shade
            if d in (1, 2, 3, 4, 5, 6, 7):
                s = -1 if d in (1, 2, 3) else 1
                _line_pts(pts, s * 2, -7, s * 9, -2, shade)
                _line_pts(pts, s * 9, -2, s * 9, 4, G5)

        elif hair_id == "isok_cab_orelha_laco":
            # Cute tuft + asymmetric ear bow/ribbon (tinted grayscale).
            _ellipse_pts(pts, 0, -8, 3.0, 2.5, shade)
            _put_box(pts, 4, -8, 8, -6, hi)
            pts[(6, -7)] = G1

        elif hair_id == "cab_lobo":  # Shaggy wolf cut
            _ellipse_pts(pts, 0, -5, 7.2, 5.2, shade)
            _line_pts(pts, -6, -7, 4, -9, hi)
            for s in (-1, 1):
                _line_pts(pts, s * 6, -4, s * 8, 3, shade)
                _line_pts(pts, s * 5, 1, s * 7, 6, G2)
            if back:
                _put_box(pts, -6, -3, 6, 6, shade)

        elif hair_id == "cab_undercut":
            _put_box(pts, -5, -5, 5, -2, G1)  # shaved sides
            _ellipse_pts(pts, 0, -8, 6.2, 3.0, shade)
            _line_pts(pts, -4, -9, 5, -8, hi)

        elif hair_id == "cab_viking_tranca":
            _ellipse_pts(pts, 0, -6, 6.8, 4.0, shade)
            for s in (-1, 1):
                _line_pts(pts, s * 5, -4, s * 6, 9, G4)
                for y in range(-2, 9, 3):
                    pts[(s * 6, y)] = G1  # braid segments

        elif hair_id == "cab_ondas_longas":
            _ellipse_pts(pts, 0, -6, 7.2, 4.6, shade)
            _line_pts(pts, -5, -8, 4, -8, hi)
            for s in (-1, 1):
                for yy in range(-3, 10):
                    wx = s * (6 + int(round(math.sin(yy * 0.7) * 1.2)))
                    pts[(wx, yy)] = shade
                    pts[(wx - s, yy)] = G2
            if back:
                _put_box(pts, -6, -3, 6, 10, shade)

        elif hair_id == "cab_coque_duplo":  # Double buns
            _ellipse_pts(pts, 0, -6, 6.4, 3.8, shade)
            for s in (-1, 1):
                _ellipse_pts(pts, s * 6, -10, 2.8, 2.6, shade)
                pts[(s * 6, -11)] = hi

        elif hair_id == "cab_meio_preso":  # Half-up flowing (keeps face completely open!)
            _ellipse_pts(pts, 0, -6, 6.8, 4.2, shade)
            _ellipse_pts(pts, 0, -9, 2.8, 2.0, hi)
            if back:
                _put_box(pts, -4, -3, 4, 8, shade)
            elif d in (1, 2):
                _put_box(pts, -7, -3, -4, 7, shade)
            elif d in (6, 7):
                _put_box(pts, 4, -3, 7, 7, shade)

        elif hair_id == "cab_franja_olho":  # Asymmetric sweep bang covering one eye
            _ellipse_pts(pts, 0, -6, 7.0, 4.2, shade)
            if d in (0, 1, 7):
                _put_box(pts, 0, -4, 4, 0, shade)
                _line_pts(pts, 1, -4, 3, -1, hi)
            if back:
                _put_box(pts, -6, -3, 6, 4, shade)

        else:  # cab_crespo_curto (tight textured curls)
            _ellipse_pts(pts, 0, -6.5, 6.8, 4.5, shade)
            for cx, cy in ((-4, -9), (0, -10), (4, -9), (-6, -6), (6, -6), (-2, -8), (2, -8)):
                pts[(cx, cy)] = hi
                pts[(cx + 1, cy + 1)] = G1

        table[d] = pts
    return _strip_from_dict(table, mirror_missing=not is_asym, outline=INK if is_fungo else G_OUT)


# ------------------------------------------------------------------ D. New Accessories & Marks (12 strips)

def generate_accessory(acc_id: str) -> Image.Image:
    table: dict[int, dict] = {}
    is_asym = acc_id in ASYMMETRIC_PARTS
    for d in range(8 if is_asym else 5):
        pts: dict[tuple[int, int], tuple[int, int, int]] = {}
        front = d in (0, 1, 7)

        if acc_id == "marca_oculos":
            if d == 0:
                for cx in (-2, 2):
                    _put_box(pts, cx - 1, -2, cx + 1, 0, GOLD)
                    pts[(cx, -1)] = TEAL
                pts[(0, -1)] = GOLD
            elif d in (1, 7):
                s = 1 if d == 1 else -1
                _put_box(pts, s * 1 - 1, -2, s * 1 + 1, 0, GOLD)
                pts[(s * 1, -1)] = TEAL
                _line_pts(pts, -s * 4, -1, -s * 1, -1, GOLD_DK)
            elif d in (2, 6):
                s = 1 if d == 2 else -1
                _line_pts(pts, -s * 2, -1, s * 4, -1, GOLD_DK)
                pts[(s * 4, -1)] = TEAL

        elif acc_id == "marca_monoculo":
            if d in (0, 1, 7):
                _put_box(pts, 1, -2, 3, 0, GOLD)
                pts[(2, -1)] = TEAL
                _line_pts(pts, 3, 0, 4, 4, GOLD_HI)  # hanging chain

        elif acc_id == "marca_argola_nariz":
            if front:
                _put_box(pts, -1, 1, 1, 2, GOLD_HI)
                pts[(0, 1)] = GOLD_DK

        elif acc_id == "marca_piercing_sobrancelha":
            if front:
                pts[(-3, -3)] = SILVER_HI
                pts[(-2, -2)] = SILVER

        elif acc_id == "marca_flor_orelha":
            _ellipse_pts(pts, 5, -3, 2.0, 2.0, CRIMSON)
            pts[(5, -3)] = GOLD_HI
            pts[(6, -1)] = LEAF_HI

        elif acc_id == "marca_diadema_runa":
            _line_pts(pts, -5, -4, 5, -4, SILVER if d not in (3, 4, 5) else (120, 128, 144))
            if front:
                pts[(0, -5)] = TEAL
                pts[(0, -4)] = WHITE

        elif acc_id == "marca_mascara_meia":
            if d in (0, 1, 7):
                _put_box(pts, -4, 1, 4, 4, CLOTH_DARK)
                _line_pts(pts, -3, 2, 3, 2, CLOTH_MID)
            elif d in (2, 6):
                _line_pts(pts, -4, 2, 4, 2, CLOTH_DARK)

        elif acc_id == "marca_cicatriz_garra":
            if front:
                for ox in (-2, 0, 2):
                    pts[(ox, -2)] = SCAR
                    pts[(ox + 1, 0)] = SCAR
                    pts[(ox + 1, 2)] = SCAR_LO

        elif acc_id == "marca_runas_arcanas":
            if front:
                for s in (-1, 1):
                    pts[(s * 3, -1)] = TEAL
                    pts[(s * 3, 1)] = TEAL_DK
                    pts[(s * 2, 2)] = TEAL
            else:
                pts[(0, -2)] = TEAL

        elif acc_id == "marca_lenco_pirata":
            _put_box(pts, -5, -6, 5, -4, RED)
            _line_pts(pts, -5, -4, 5, -4, RED_LO)
            if d in (3, 4, 5):
                _line_pts(pts, 1, -4, 4, 1, RED)
                _line_pts(pts, -1, -4, -3, 0, RED_LO)

        elif acc_id == "marca_coroa_folhas":
            _line_pts(pts, -5, -5, 5, -5, LEAF_DK)
            for lx in (-4, -2, 0, 2, 4):
                pts[(lx, -6)] = LEAF_HI if lx % 4 == 0 else LEAF

        else:  # marca_aneis_chifre (decorative gold rings for horns/ears)
            for s in (-1, 1):
                _put_box(pts, s * 6 - (1 if s < 0 else 0), -8, s * 7 + (0 if s < 0 else 0), -7, GOLD)
                pts[(s * 6, -8)] = GOLD_HI

        table[d] = pts
    return _strip_from_dict(table, mirror_missing=not is_asym, outline=INK)


# ------------------------------------------------------------------ Generation, Audit, Packing & Visual Sheets

def _pack_and_audit_via_mcp(pack_dir: Path, audit_jobs: list[dict], pack_jobs: list[dict]) -> dict:
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe missing"}
    payload = {"audit": audit_jobs, "pack": pack_jobs}
    script = """
import asyncio, json, sys
from aseprite_mcp.tools import customization

async def main():
    data = json.loads(sys.stdin.read())
    aud_res = {}
    for j in data["audit"]:
        r = json.loads(await customization.audit_head_strip(**j["args"]))
        aud_res[j["id"]] = r
    pk_ok = 0
    for j in data["pack"]:
        r = json.loads(await customization.pack_head_strip_to_aseprite(**j["args"]))
        if r.get("ok"):
            pk_ok += 1
    print("__JSON__" + json.dumps({"audits": aud_res, "packed_ok": pk_ok, "packed_total": len(data["pack"])}))

asyncio.run(main())
"""
    proc = subprocess.run(
        [str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=240,
    )
    if proc.returncode != 0:
        return {"ok": False, "error": proc.stderr[-500:]}
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__JSON__"):
            d = json.loads(line[len("__JSON__"):])
            d["ok"] = True
            return d
    return {"ok": False, "error": proc.stdout[-400:]}


def _tint_gray_img(img: Image.Image, hex_color: str) -> Image.Image:
    r_t, g_t, b_t = (int(hex_color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    rgba = img.convert("RGBA")
    out = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
    sp = rgba.load()
    dp = out.load()
    for y in range(rgba.height):
        for x in range(rgba.width):
            r, g, b, a = sp[x, y]
            if a == 0:
                continue
            dp[x, y] = (int(round(r * r_t)), int(round(g * g_t)), int(round(b * b_t)), 255)
    return out


def _compose_cell(layers: list[Image.Image], d: int, scale: int = 2) -> Image.Image:
    cell = Image.new("RGBA", (HS, HS), (26, 28, 40, 255))
    for ly in layers:
        if ly is None:
            continue
        cell.alpha_composite(ly.crop((d * HS, 0, (d + 1) * HS, HS)))
    return cell.resize((HS * scale, HS * scale), Image.Resampling.NEAREST) if scale != 1 else cell


def _img_uri(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _render_faces_sheet(faces: dict[str, Image.Image], out_path: Path) -> Path:
    cs = 84  # 1.5x nearest-neighbor so all 72 faces read clearly!
    pad = 4
    cols = 8  # 4 styles x (M, F)
    hdr_h = 46
    row_h = cs + 14
    canvas = Image.new("RGB", (110 + cols * (cs + pad) + 12, hdr_h + len(SPECIES_LIST) * row_h + 10), (14, 16, 24))
    d = ImageDraw.Draw(canvas)
    d.text((14, 12), "ALIKHANN — 72 ROSTOS (9 ESPECIES x M/F x 4 ESTILOS: sereno / severo / astuto / ancestral)", fill=(236, 198, 118))
    labels = [f"{st[:3]}_{g}" for st in FACE_STYLES for g in GENDERS]
    for ci, lb in enumerate(labels):
        d.text((112 + ci * (cs + pad) + 16, 30), lb, fill=(140, 228, 222))
    for ri, sp in enumerate(SPECIES_LIST):
        y = hdr_h + ri * row_h
        d.text((14, y + 34), sp.upper(), fill=(224, 218, 206))
        for ci, (st, g) in enumerate([(st, g) for st in FACE_STYLES for g in GENDERS]):
            key = f"{sp}_{g}_face_{st}"
            cell = _compose_cell([faces[key]], 0, scale=1).resize((cs, cs), Image.Resampling.NEAREST)
            canvas.paste(cell.convert("RGB"), (110 + ci * (cs + pad), y))
            d.rectangle([110 + ci * (cs + pad), y, 110 + ci * (cs + pad) + cs - 1, y + cs - 1], outline=(58, 66, 86))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def _render_kobold_frills_sheet(kob_face: Image.Image, frills: dict[str, Image.Image], out_path: Path) -> Path:
    cs = 64
    views = (0, 1, 2, 4)  # S, SE, E, N
    tints = ("#c89c54", "#9c3e2a", "#4c8e8c")
    canvas = Image.new("RGB", (185 + (len(views) + len(tints)) * (cs + 6), 48 + len(frills) * (cs + 12)), (14, 16, 24))
    d = ImageDraw.Draw(canvas)
    d.text((14, 12), "KOBOLD FRILLS / CHIFRES / CRISTAS (8 ESTILOS x S/SE/E/N + 3 CORES DE TINTING)", fill=(236, 198, 118))
    hdrs = ["S", "SE", "E", "N", "GOLD", "CRIM", "TEAL"]
    for ci, lb in enumerate(hdrs):
        d.text((185 + ci * (cs + 6) + 18, 30), lb, fill=(140, 228, 222))
    for ri, (fid, fim) in enumerate(frills.items()):
        y = 46 + ri * (cs + 12)
        d.text((12, y + 24), fid.replace("frill_", ""), fill=(224, 218, 206))
        for ci, di in enumerate(views):
            cell = _compose_cell([kob_face, fim], di, scale=1).resize((cs, cs), Image.Resampling.NEAREST)
            canvas.paste(cell.convert("RGB"), (185 + ci * (cs + 6), y))
            d.rectangle([185 + ci * (cs + 6), y, 185 + ci * (cs + 6) + cs - 1, y + cs - 1], outline=(58, 66, 86))
        for ti, hx in enumerate(tints):
            ci = len(views) + ti
            tinted = _tint_gray_img(fim, hx)
            cell = _compose_cell([kob_face, tinted], 0, scale=1).resize((cs, cs), Image.Resampling.NEAREST)
            canvas.paste(cell.convert("RGB"), (185 + ci * (cs + 6), y))
            d.rectangle([185 + ci * (cs + 6), y, 185 + ci * (cs + 6) + cs - 1, y + cs - 1], outline=(58, 66, 86))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def _render_hairs_accessories_sheet(faces: dict[str, Image.Image], hairs: dict[str, Image.Image], accs: dict[str, Image.Image], out_path: Path) -> Path:
    cs = 56
    rows = [("H", k, v) for k, v in hairs.items()] + [("A", k, v) for k, v in accs.items()]
    half = (len(rows) + 1) // 2
    canvas = Image.new("RGB", (2 * (175 + 4 * (cs + 4) + 18), 46 + half * (cs + 8)), (14, 16, 24))
    d = ImageDraw.Draw(canvas)
    d.text((14, 12), "12 NOVOS CABELOS/CHAPEUS + 12 NOVOS ACESSORIOS/MARCAS (S / SE / E / N)", fill=(236, 198, 118))
    for idx, (kind, name, im) in enumerate(rows):
        col_grp = 0 if idx < half else 1
        ri = idx if idx < half else idx - half
        ox = 14 + col_grp * (175 + 4 * (cs + 4) + 18)
        y = 40 + ri * (cs + 8)
        base_key = "fungo_m_face_sereno" if name.startswith("fungo_") else ("isok_m_face_sereno" if name.startswith("isok_") else ("kobold_m_face_sereno" if name == "marca_aneis_chifre" else "humano_m_face_sereno"))
        draw_im = _tint_gray_img(im, "#8c5c34") if (kind == "H" and not name.startswith("fungo_")) else im
        d.text((ox, y + 20), f"[{kind}] {name.replace('marca_', '').replace('cab_', '')[:18]}", fill=(224, 218, 206))
        for ci, di in enumerate((0, 1, 2, 4)):
            cell = _compose_cell([faces[base_key], draw_im], di, scale=1)
            canvas.paste(cell.convert("RGB"), (ox + 165 + ci * (cs + 4), y))
            d.rectangle([ox + 165 + ci * (cs + 4), y, ox + 165 + ci * (cs + 4) + cs - 1, y + cs - 1], outline=(58, 66, 86))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def _generate_lab_html(out_path: Path, faces: dict, frills: dict, hairs: dict, accs: dict, tints: list) -> Path:
    data = {
        "species": list(SPECIES_LIST),
        "styles": list(FACE_STYLES),
        "tints": tints,
        "faces": {k: _img_uri(v) for k, v in faces.items()},
        "frills": {k: _img_uri(v) for k, v in frills.items()},
        "hairs": {k: _img_uri(v) for k, v in hairs.items()},
        "accs": {k: _img_uri(v) for k, v in accs.items()},
    }
    doc = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Alikhann Customization Lab</title>
<style>
body{{background:#0d0f18;color:#e6e2d4;font-family:Segoe UI,system-ui,sans-serif;margin:20px}}
h1{{color:#e8c474}} .wrap{{display:flex;gap:20px;flex-wrap:wrap}}
.panel{{background:#151928;border:1px solid #2b3248;border-radius:8px;padding:16px}}
label{{display:block;margin:8px 0 4px;color:#8ee8e0;font-size:13px}}
select,button{{background:#22283e;color:#e6e2d4;border:1px solid #4a5578;padding:6px 10px;border-radius:4px;width:240px}}
canvas{{image-rendering:pixelated;border:1px solid #4a5578;background:#1a1c28;width:280px;height:280px}}
</style></head><body>
<h1>Alikhann — Character Customization Lab (104 Strips, 8-Dir)</h1>
<div class="wrap">
<div class="panel">
  <label>Espécie</label><select id="sp"></select>
  <label>Gênero</label><select id="gen"><option value="m">Masculino</option><option value="f">Feminino</option></select>
  <label>Rosto</label><select id="st"></select>
  <label>Frill Kobold / Cabelo</label><select id="hr"></select>
  <label>Cor (tinting)</label><select id="tn"></select>
  <label>Acessório / Marca</label><select id="ac"></select>
  <label>Direção</label><input id="dir" type="range" min="0" max="7" value="0" style="width:240px"> <span id="dirLbl">S</span>
</div>
<div class="panel">
  <canvas id="cv" width="56" height="56"></canvas>
  <p style="font-size:12px;color:#9aa2b8">Escala 5× pixel-perfect (56×56 → 280×280)</p>
</div>
</div>
<script>
const D = {json.dumps(data)};
const DIRS=['S','SE','E','NE','N','NW','W','SW'];
const sp=document.getElementById('sp'), gen=document.getElementById('gen'), st=document.getElementById('st'), hr=document.getElementById('hr'), tn=document.getElementById('tn'), ac=document.getElementById('ac'), dir=document.getElementById('dir');
D.species.forEach(s=>sp.add(new Option(s,s)));
D.styles.forEach(s=>st.add(new Option(s,s)));
hr.add(new Option('Nenhum',''));
Object.keys(D.frills).forEach(k=>hr.add(new Option('[Frill] '+k, 'F:'+k)));
Object.keys(D.hairs).forEach(k=>hr.add(new Option('[Hair] '+k, 'H:'+k)));
D.tints.forEach(([h,n])=>tn.add(new Option(n+' '+h, h)));
ac.add(new Option('Nenhum',''));
Object.keys(D.accs).forEach(k=>ac.add(new Option(k,k)));
sp.value='kobold'; hr.value='F:frill_leque';
const cv=document.getElementById('cv'), ctx=cv.getContext('2d');
function loadImg(u){{return new Promise(r=>{{const im=new Image();im.onload=()=>r(im);im.src=u;}});}}
function drawTint(im, dx, hex){{
  const off=document.createElement('canvas'); off.width=56; off.height=56;
  const ox=off.getContext('2d'); ox.drawImage(im,dx*56,0,56,56,0,0,56,56);
  const id=ox.getImageData(0,0,56,56), d=id.data;
  const rt=parseInt(hex.slice(1,3),16)/255, gt=parseInt(hex.slice(3,5),16)/255, bt=parseInt(hex.slice(5,7),16)/255;
  for(let i=0;i<d.length;i+=4){{if(d[i+3]>0){{d[i]=Math.round(d[i]*rt);d[i+1]=Math.round(d[i+1]*gt);d[i+2]=Math.round(d[i+2]*bt);}}}}
  ox.putImageData(id,0,0); ctx.drawImage(off,0,0);
}}
async function render(){{
  const di=parseInt(dir.value); document.getElementById('dirLbl').textContent=DIRS[di];
  ctx.clearRect(0,0,56,56);
  const fkey=`${{sp.value}}_${{gen.value}}_face_${{st.value}}`;
  if(D.faces[fkey]){{const im=await loadImg(D.faces[fkey]); ctx.drawImage(im,di*56,0,56,56,0,0,56,56);}}
  if(hr.value){{
    const [k,id]=hr.value.split(':');
    const im=await loadImg(k==='F'?D.frills[id]:D.hairs[id]);
    if(k==='H' && id.startsWith('fungo_')) ctx.drawImage(im,di*56,0,56,56,0,0,56,56);
    else drawTint(im,di,tn.value);
  }}
  if(ac.value){{const im=await loadImg(D.accs[ac.value]); ctx.drawImage(im,di*56,0,56,56,0,0,56,56);}}
}}
[sp,gen,st,hr,tn,ac,dir].forEach(el=>el.addEventListener('input',render));
render();
</script></body></html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def export_pack_to_head_dir(root: Path, target_dir: Path) -> dict:
    """Copy all generated 448x56 PNG head strips into any target assets/characters/head/ directory."""
    pack = root / "art_src/aseprite/customization_pack"
    if not pack.is_dir():
        raise FileNotFoundError(f"Customization pack missing at {pack}. Run customization-qa first.")
    target_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for png in sorted(pack.rglob("*.png")):
        shutil.copy2(png, target_dir / png.name)
        copied += 1
    return {"copied": copied, "target": str(target_dir)}


def run_customization_pipeline(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    pack = root / "art_src/aseprite/customization_pack"
    for sub in ("faces", "kobold_frills", "hairs", "accessories"):
        (pack / sub).mkdir(parents=True, exist_ok=True)

    faces: dict[str, Image.Image] = {}
    frills: dict[str, Image.Image] = {}
    hairs: dict[str, Image.Image] = {}
    accs: dict[str, Image.Image] = {}
    audit_jobs: list[dict] = []
    pack_jobs: list[dict] = []

    # 1. Generate 72 faces
    for sp in SPECIES_LIST:
        for g in GENDERS:
            for st in FACE_STYLES:
                key = f"{sp}_{g}_face_{st}"
                im = generate_face_strip(sp, g, st)
                fp = pack / "faces" / f"{key}.png"
                im.save(fp, "PNG")
                faces[key] = im
                # Only S/N/SE/SW/E/W symmetric check when face is mirrored (not astuto).
                audit_jobs.append({"id": key, "args": {"filename": str(fp), "check_grayscale": False, "check_symmetry": (st != "astuto"), "max_colors": 24}})
                if st in ("sereno",) and g == "m":
                    pack_jobs.append({"args": {"input_png": str(fp), "output_aseprite": str(pack / "faces" / f"{key}.aseprite"), "layer_name": key, "overwrite": True}})

    # 2. Generate 8 Kobold frills (all tintable grayscale + all 8 packed as editable .aseprite)
    for fid in KOBOLD_FRILLS:
        im = generate_kobold_frill(fid)
        fp = pack / "kobold_frills" / f"{fid}.png"
        im.save(fp, "PNG")
        frills[fid] = im
        audit_jobs.append({"id": fid, "args": {"filename": str(fp), "check_grayscale": True, "check_symmetry": (fid not in ASYMMETRIC_PARTS), "max_colors": 16}})
        pack_jobs.append({"args": {"input_png": str(fp), "output_aseprite": str(pack / "kobold_frills" / f"{fid}.aseprite"), "layer_name": fid, "overwrite": True}})

    # 3. Generate 12 hairs & caps
    for hid in NEW_HAIRS:
        im = generate_hair_or_cap(hid)
        fp = pack / "hairs" / f"{hid}.png"
        im.save(fp, "PNG")
        hairs[hid] = im
        is_gray = not hid.startswith("fungo_")
        audit_jobs.append({"id": hid, "args": {"filename": str(fp), "check_grayscale": is_gray, "check_symmetry": (hid not in ASYMMETRIC_PARTS), "max_colors": 16}})
        if hid in ("cab_lobo", "cab_viking_tranca", "cab_ondas_longas", "cab_coque_duplo", "isok_cab_mohawk_tranca", "fungo_cab_amanita"):
            pack_jobs.append({"args": {"input_png": str(fp), "output_aseprite": str(pack / "hairs" / f"{hid}.aseprite"), "layer_name": hid, "overwrite": True}})

    # 4. Generate 12 accessories & marks
    for aid in NEW_ACCESSORIES:
        im = generate_accessory(aid)
        fp = pack / "accessories" / f"{aid}.png"
        im.save(fp, "PNG")
        accs[aid] = im
        audit_jobs.append({"id": aid, "args": {"filename": str(fp), "check_grayscale": False, "check_symmetry": (aid not in ASYMMETRIC_PARTS), "max_colors": 16}})
        if aid in ("marca_oculos", "marca_monoculo", "marca_diadema_runa", "marca_mascara_meia", "marca_coroa_folhas", "marca_aneis_chifre"):
            pack_jobs.append({"args": {"input_png": str(fp), "output_aseprite": str(pack / "accessories" / f"{aid}.aseprite"), "layer_name": aid, "overwrite": True}})

    # 5. Live aseprite-mcp audit + editable .aseprite packing
    mcp_rep = _pack_and_audit_via_mcp(pack, audit_jobs, pack_jobs) if run_mcp else {"ok": False, "skipped": True, "audits": {}, "packed_ok": 0, "packed_total": len(pack_jobs)}
    failed_audits = {k: v["issues"] for k, v in mcp_rep.get("audits", {}).items() if not v.get("valid", False)}

    # 6. Load real tint colors from data/looks.json if present
    tints = DEFAULT_TINTS
    looks_p = root / "data/looks.json"
    if looks_p.is_file():
        lk = json.loads(looks_p.read_text(encoding="utf-8"))
        if "hair_color" in lk:
            tints = [[str(x[0]), str(x[1])] for x in lk["hair_color"]]

    # 7. Render visual contact sheets + HTML lab + looks.json patch
    faces_sheet = _render_faces_sheet(faces, out / "custom_faces_sheet.png")
    frills_sheet = _render_kobold_frills_sheet(faces["kobold_m_face_sereno"], frills, out / "custom_kobold_frills_sheet.png")
    ha_sheet = _render_hairs_accessories_sheet(faces, hairs, accs, out / "custom_hairs_accessories_sheet.png")
    lab_html = _generate_lab_html(out / "customization_lab.html", faces, frills, hairs, accs, tints)

    patch = {
        "face_style_options": [[s, s.capitalize()] for s in FACE_STYLES],
        "kobold_frills_options": [[f, f.replace("frill_", "").replace("_", " ").capitalize()] for f in KOBOLD_FRILLS],
        "new_hair_options": [[h, h.replace("cab_", "").replace("isok_", "").replace("fungo_", "").replace("_", " ").capitalize()] for h in NEW_HAIRS],
        "new_accessory_options": [[a, a.replace("marca_", "").replace("_", " ").capitalize()] for a in NEW_ACCESSORIES],
        "looks_gd_integration_note": "Add optional 'face_style' and 'frill' keys to Looks.BLANK (backward-compatible default '' / 'sereno').",
    }
    patch_p = out / "customization_looks_patch.json"
    patch_p.write_text(json.dumps(patch, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "counts": {
            "faces": len(faces),
            "kobold_frills": len(frills),
            "hairs_and_caps": len(hairs),
            "accessories": len(accs),
            "total_strips": len(faces) + len(frills) + len(hairs) + len(accs),
            "aseprite_packed": mcp_rep.get("packed_ok", 0),
        },
        "mcp_ok": mcp_rep.get("ok", False),
        "failed_audits": failed_audits,
        "outputs": {
            "faces_sheet": str(faces_sheet),
            "kobold_frills_sheet": str(frills_sheet),
            "hairs_accessories_sheet": str(ha_sheet),
            "lab_html": str(lab_html),
            "looks_patch": str(patch_p),
            "qa_json": str(out / "customization_qa.json"),
        },
    }
    (out / "customization_qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
