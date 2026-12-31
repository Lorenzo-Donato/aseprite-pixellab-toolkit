"""Warcraft / LOTR Heroic Dwarf Overhaul Engine.

Produces:
  - 8 monumental grayscale-tintable dwarf beards (448x56, 8 dirs, S..SW) + metal-clasp showcase tinting
  - 8 sculpted scowling dwarf faces (4M + 4F: carrancudo, veterano, forjador, anciao; 448x56, 8 dirs)
  - High-detail 8-direction full-body sheets (640x80 = 8x80x80, feet_y=64) for Male & Female Heroic Dwarves
    featuring massive trapezoidal shoulders, sunken neck, sculpted bulbous nose, overhanging V-brow,
    overlapping scale mail, rune belt buckle, ram-inspired bronze pauldrons, riveted bracers,
    oversized smith hands, heavy cuffed riveted boots, and braided beards with golden clasps.
  - Runs both bodies through aseprite-mcp's `detail.refine_pixel_craft` (sel-out + directional 3-tone form relief)
    and packs editable .aseprite sources in `art_src/aseprite/dwarf_overhaul/`.
  - Renders 3 crisp visual inspection sheets:
      * docs/art_reports/dwarf_before_after_sheet.png
      * docs/art_reports/dwarf_beards_faces_sheet.png
      * docs/art_reports/dwarf_craft_closeup_sheet.png
"""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _ui_font(size: int = 13, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()

from . import customization_engine as ce

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

HS = 56
MID = 28
BODY_CELL = 80
FEET_Y = 64
DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")

# Pure grayscale tintable beard ramp (R == G == B) matching Alikhann head-layer contract.
G_OUT = (30, 30, 30)
G1 = (72, 72, 72)
G2 = (106, 106, 106)
G3 = (144, 144, 144)
G4 = (182, 182, 182)
G5 = (222, 222, 222)
G6 = (250, 250, 250)

INK = (22, 15, 22)
GOLD_DK = (118, 78, 26)
GOLD = (198, 148, 52)
GOLD_HI = (248, 218, 122)
BRONZE_DK = (92, 58, 30)
BRONZE = (156, 104, 52)
BRONZE_HI = (212, 160, 92)
STEEL_DK = (58, 66, 82)
STEEL = (104, 114, 134)
STEEL_HI = (164, 176, 198)
STEEL_GL = (220, 228, 240)
LEATHER_DK = (56, 36, 26)
LEATHER = (104, 66, 44)
LEATHER_HI = (146, 98, 66)
FUR_DK = (82, 68, 58)
FUR = (128, 110, 94)
FUR_HI = (176, 156, 136)
HOOD_DK = (34, 66, 36)
HOOD = (58, 108, 56)
HOOD_HI = (98, 158, 86)
RUNE_CYAN = (104, 226, 246)
RUNE_CORE = (224, 252, 255)
RED_DK = (112, 28, 34)
RED = (172, 46, 48)
RED_HI = (218, 84, 72)

SKIN_M = {"dk": (144, 96, 70), "mid": (196, 144, 110), "hi": (232, 186, 148), "tip": (244, 206, 172)}
SKIN_F = {"dk": (156, 108, 84), "mid": (214, 166, 136), "hi": (242, 202, 176), "tip": (250, 224, 202)}

DWARF_BEARDS = (
    "anao_barba_trancas_duplas",
    "anao_barba_bigode_asa",
    "anao_barba_forja_tripla",
    "anao_barba_vento_selvagem",
    "anao_barba_escudo_real",
    "anao_barba_garfo",
    "anao_barba_cinto",
    "anao_barba_trancas_aneis_f",
)

DWARF_FACE_STYLES = ("carrancudo", "veterano", "forjador", "anciao")
DWARF_TINTS = (
    ("Ruivo Forja", (196, 86, 34)),
    ("Ouro Bronze", (214, 162, 64)),
    ("Carvão", (76, 72, 82)),
    ("Branco Ancião", (228, 224, 218)),
)

# Clasp band coordinates (per-beard metadata for showcase overlays / future shader masks)
BEARD_CLASP_Y: dict[str, tuple[tuple[int, int], ...]] = {
    "anao_barba_trancas_duplas": ((-4, 14), (4, 14), (-4, 19), (4, 19)),
    "anao_barba_bigode_asa": ((0, 12),),
    "anao_barba_forja_tripla": ((-5, 13), (0, 16), (5, 13)),
    "anao_barba_vento_selvagem": (),
    "anao_barba_escudo_real": ((0, 11), (0, 16)),
    "anao_barba_garfo": ((-3, 14), (3, 14)),
    "anao_barba_cinto": ((-5, 12), (5, 12), (0, 18)),
    "anao_barba_trancas_aneis_f": ((-6, 8), (6, 8), (-7, 14), (7, 14)),
}


def _line(pts: dict, x0: int, y0: int, x1: int, y1: int, col: tuple[int, int, int]) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        u = i / steps
        pts[(int(round(x0 + (x1 - x0) * u)), int(round(y0 + (y1 - y0) * u)))] = col


def _box(pts: dict, x0: int, y0: int, x1: int, y1: int, col: tuple[int, int, int]) -> None:
    for y in range(min(y0, y1), max(y0, y1) + 1):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            pts[(x, y)] = col


def _ell(pts: dict, cx: float, cy: float, rx: float, ry: float, col: tuple[int, int, int]) -> None:
    for y in range(int(math.floor(cy - ry)) - 1, int(math.ceil(cy + ry)) + 2):
        for x in range(int(math.floor(cx - rx)) - 1, int(math.ceil(cx + rx)) + 2):
            if ((x - cx) / max(rx, 0.5)) ** 2 + ((y - cy) / max(ry, 0.5)) ** 2 <= 1.0:
                pts[(x, y)] = col


def _braid_strand(pts: dict, cx: int, y0: int, y1: int, half_w: int = 2, back: bool = False) -> None:
    """Sculpt a chevron herringbone braided tail with alternating highlight/groove clusters."""
    for y in range(y0, y1 + 1):
        phase = ((y - y0) // 2) % 2
        for dx in range(-half_w, half_w + 1):
            ad = abs(dx)
            if back:
                col = G2 if ad < half_w else G1
            elif ad == half_w:
                col = G1 if dx > 0 else G2
            elif ad == 0:
                col = G5 if phase == 0 else G2
            else:
                col = G4 if ((dx < 0 and phase == 1) or (dx > 0 and phase == 0)) else G3
            pts[(cx + dx, y)] = col
        # Taper tip cleanly below y1 - 2
        if y >= y1 - 1 and half_w >= 2:
            pts.pop((cx - half_w, y), None)
            pts.pop((cx + half_w, y), None)


def _mustache_wing(pts: dict, sx: int, y0: int, span: int = 8, thick: int = 2, back: bool = False) -> None:
    """Sculpted Warcraft-style sweeping chevron mustache."""
    if back:
        return
    for s in (-1, 1):
        for i in range(0, span + 1):
            x = sx + s * i
            drop = int(i * 0.42)
            for t in range(thick + (1 if 1 <= i <= span - 3 else 0)):
                yy = y0 + drop + t
                if t == 0:
                    col = G5 if i <= span - 2 else G4
                elif t == 1:
                    col = G4 if i % 2 == 0 else G3
                else:
                    col = G2
                pts[(x, yy)] = col


def _tint_gray(im: Image.Image, target_rgb: tuple[int, int, int]) -> Image.Image:
    """Multiply-tint a grayscale beard strip across Alikhann's hair ramps."""
    tr, tg, tb = target_rgb
    out = im.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
                continue
            if r <= 34:
                px[x, y] = (24, 16, 22, 255)
            else:
                lum = r / 235.0
                nr = min(255, int(tr * lum * 1.08))
                ng = min(255, int(tg * lum * 1.02))
                nb = min(255, int(tb * lum * 0.96))
                px[x, y] = (nr, ng, nb, 255)
    return out


# ------------------------------------------------------------------ 1. 8 Monumental Dwarf Beards (448x56)

def generate_dwarf_beard(beard_id: str, include_clasps_preview: bool = False) -> Image.Image:
    """Render an 8-direction 448x56 pure-grayscale tintable dwarf beard strip."""
    table: dict[int, dict[tuple[int, int], tuple[int, int, int]]] = {}
    for d in range(5):
        pts: dict[tuple[int, int], tuple[int, int, int]] = {}
        back = d in (3, 4)
        sx = 0 if d == 0 else (2 if d == 1 else (3 if d == 2 else 0))

        if beard_id == "anao_barba_trancas_duplas":
            if d == 0:
                # Full cheek/jaw volume + twin monumental chest braids + chevron mustache
                _ell(pts, 0, 6, 7.2, 5.2, G3)
                for (x, y) in list(pts.keys()):
                    if y < 6 and x < 2:
                        pts[(x, y)] = G4
                    elif x >= 4 or y >= 9:
                        pts[(x, y)] = G2
                _braid_strand(pts, -4, 9, 22, half_w=2)
                _braid_strand(pts, 4, 9, 22, half_w=2)
                _braid_strand(pts, 0, 9, 17, half_w=1)
                _mustache_wing(pts, 0, 1, span=9, thick=2)
            elif d == 1:
                _ell(pts, 2, 6, 6.2, 5.0, G3)
                _braid_strand(pts, 0, 9, 22, half_w=2)
                _braid_strand(pts, 5, 9, 21, half_w=2)
                _mustache_wing(pts, 3, 1, span=6, thick=2)
            elif d == 2:
                _ell(pts, 4, 6, 5.0, 5.0, G3)
                _braid_strand(pts, 5, 9, 22, half_w=2)
                _line(pts, 4, 1, 10, 4, G5)
                _line(pts, 4, 2, 9, 5, G4)
            elif d == 3:
                _braid_strand(pts, -2, 8, 18, half_w=2, back=True)
            else:
                _braid_strand(pts, -4, 9, 16, half_w=2, back=True)
                _braid_strand(pts, 4, 9, 16, half_w=2, back=True)

        elif beard_id == "anao_barba_bigode_asa":
            # Classic Warcraft massive triangular chest beard + huge sweeping wing mustache
            if d == 0:
                for y in range(2, 23):
                    hw = max(1, int(round(8.2 * (1.0 - max(0, y - 4) / 19.5))))
                    for dx in range(-hw, hw + 1):
                        groove = (abs(dx) % 2 == 1 and y > 6)
                        col = G2 if groove else (G5 if dx < -1 and y < 14 else (G4 if dx <= 1 else G3))
                        pts[(dx, y)] = col
                _mustache_wing(pts, 0, 1, span=12, thick=3)
            elif d == 1:
                for y in range(2, 23):
                    hw = max(1, int(round(6.8 * (1.0 - max(0, y - 4) / 19.5))))
                    for dx in range(-hw, hw + 1):
                        pts[(2 + dx, y)] = G2 if (dx % 2 == 0 and y > 7) else (G4 if dx < 1 else G3)
                _mustache_wing(pts, 3, 1, span=8, thick=3)
            elif d == 2:
                for y in range(2, 22):
                    hw = max(1, int(round(5.4 * (1.0 - max(0, y - 4) / 19.0))))
                    for dx in range(-hw, hw + 1):
                        pts[(4 + dx, y)] = G4 if dx > 1 else G3
                _line(pts, 2, 1, 12, 5, G5)
                _line(pts, 2, 2, 12, 6, G4)
                _line(pts, 2, 3, 11, 6, G2)
            elif d == 3:
                _ell(pts, -2, 8, 3.0, 5.0, G2)
            else:
                _box(pts, -6, 6, 6, 13, G2)

        elif beard_id == "anao_barba_forja_tripla":
            # 3 thick braids (long center + twin flank braids)
            if d == 0:
                _ell(pts, 0, 6, 7.6, 5.0, G3)
                _braid_strand(pts, -5, 8, 19, half_w=2)
                _braid_strand(pts, 5, 8, 19, half_w=2)
                _braid_strand(pts, 0, 8, 24, half_w=2)
                _mustache_wing(pts, 0, 1, span=10, thick=2)
            elif d == 1:
                _ell(pts, 2, 6, 6.2, 4.8, G3)
                _braid_strand(pts, -2, 8, 19, half_w=2)
                _braid_strand(pts, 3, 8, 24, half_w=2)
                _mustache_wing(pts, 3, 1, span=6, thick=2)
            elif d == 2:
                _braid_strand(pts, 5, 8, 24, half_w=2)
                _braid_strand(pts, 1, 8, 18, half_w=1)
                _line(pts, 3, 1, 10, 4, G5)
                _line(pts, 3, 2, 9, 5, G3)
            elif d == 3:
                _braid_strand(pts, -2, 8, 16, half_w=2, back=True)
            else:
                _braid_strand(pts, -4, 8, 14, half_w=1, back=True)
                _braid_strand(pts, 4, 8, 14, half_w=1, back=True)

        elif beard_id == "anao_barba_vento_selvagem":
            # Wild mountain wind-swept beard flaring boldly to the side
            if d == 0:
                _ell(pts, 0, 6, 8.0, 5.5, G3)
                for i in range(0, 13):
                    wave = int(math.sin(i * 0.55) * 1.4)
                    _line(pts, -5 + i // 3, 6 + i, 3 + i, 7 + i + wave, G4 if i % 2 == 0 else G3)
                for y in range(10, 22):
                    _line(pts, -6 + (y - 10) // 3, y, 6 + (y - 10) // 2, y - 1, G2 if y % 3 == 0 else G5 if y < 14 else G3)
                _mustache_wing(pts, 0, 1, span=11, thick=2)
            elif d == 1:
                for y in range(3, 21):
                    _line(pts, -1, y, 8 + (y // 3), y - 2, G4 if y % 2 == 0 else G2)
                _mustache_wing(pts, 3, 1, span=8, thick=2)
            elif d == 2:
                for y in range(3, 21):
                    _line(pts, 2, y, 10 + (y // 3), y - 2, G4 if y % 2 == 0 else G3)
            else:
                _ell(pts, 0, 8, 7.0, 4.5, G2)

        elif beard_id == "anao_barba_escudo_real":
            # Heavy layered square royal shield-beard
            if d == 0:
                for y in range(3, 22):
                    w = 8 if y < 17 else 7 - (y - 17)
                    for dx in range(-w, w + 1):
                        tier = ((y - 3) // 5)
                        edge = abs(dx) == w
                        groove = (y in (8, 13, 18)) or (abs(dx) in (3, 6) and y > 6)
                        col = G1 if (edge or groove) else (G5 if dx < -2 and tier == 0 else (G4 if dx < 2 else G3))
                        pts[(dx, y)] = col
                _mustache_wing(pts, 0, 1, span=10, thick=3)
            elif d == 1:
                for y in range(3, 21):
                    w = 7 if y < 16 else 6 - (y - 16)
                    for dx in range(-w, w + 1):
                        pts[(2 + dx, y)] = G1 if (abs(dx) == w or y in (9, 15)) else (G4 if dx < 1 else G3)
                _mustache_wing(pts, 3, 1, span=7, thick=2)
            elif d == 2:
                _box(pts, 2, 3, 9, 19, G3)
                _box(pts, 2, 3, 4, 18, G2)
                _line(pts, 8, 4, 8, 18, G5)
                _line(pts, 2, 10, 9, 10, G1)
                _line(pts, 2, 15, 9, 15, G1)
            else:
                _box(pts, -6, 6, 6, 15, G2)

        elif beard_id == "anao_barba_garfo":
            # Twin heavy forked points + stern arched mustache
            if d == 0:
                _ell(pts, 0, 6, 7.6, 4.8, G3)
                for y in range(8, 23):
                    spread = 2 + (y - 8) // 4
                    hw = max(1, 3 - (y - 8) // 6)
                    for s in (-1, 1):
                        for dx in range(-hw, hw + 1):
                            pts[(s * spread + dx, y)] = G5 if dx < 0 and y < 16 else (G3 if dx == 0 else G2)
                _mustache_wing(pts, 0, 1, span=10, thick=2)
            elif d == 1:
                _ell(pts, 2, 6, 6.2, 4.8, G3)
                for y in range(8, 22):
                    pts[(0, y)] = G4
                    pts[(1, y)] = G3
                    pts[(5, y)] = G5
                    pts[(6, y)] = G3
                    pts[(7, y)] = G2
                _mustache_wing(pts, 3, 1, span=6, thick=2)
            elif d == 2:
                _ell(pts, 4, 6, 4.8, 4.6, G3)
                for y in range(8, 22):
                    pts[(4, y)] = G4
                    pts[(5, y)] = G3
                    pts[(6, y)] = G2
            else:
                _box(pts, -5, 7, 5, 13, G2)

        elif beard_id == "anao_barba_cinto":
            # Epic elder belt-length forge beard descending down to the bottom margin
            if d == 0:
                _ell(pts, 0, 6, 8.2, 5.2, G3)
                for y in range(7, 25):
                    hw = 7 if y < 14 else max(2, 7 - (y - 14) // 2)
                    for dx in range(-hw, hw + 1):
                        rib = (abs(dx) % 2 == 0)
                        col = G5 if (rib and dx <= 0 and y < 18) else (G4 if rib else (G2 if dx > 2 else G3))
                        pts[(dx, y)] = col
                _braid_strand(pts, -6, 8, 20, half_w=1)
                _braid_strand(pts, 6, 8, 20, half_w=1)
                _mustache_wing(pts, 0, 1, span=11, thick=2)
            elif d == 1:
                for y in range(4, 24):
                    hw = 6 if y < 14 else max(2, 6 - (y - 14) // 2)
                    for dx in range(-hw, hw + 1):
                        pts[(2 + dx, y)] = G4 if dx % 2 == 0 else G3
                _mustache_wing(pts, 3, 1, span=7, thick=2)
            elif d == 2:
                for y in range(4, 24):
                    hw = 5 if y < 15 else max(2, 5 - (y - 15) // 2)
                    for dx in range(-hw, hw + 1):
                        pts[(4 + dx, y)] = G5 if dx > 1 else G3
            else:
                _box(pts, -6, 6, 6, 16, G2)

        elif beard_id == "anao_barba_trancas_aneis_f":
            # Warcraft-inspired twin thick side-braids (for female or clean-shaven dwarves)
            if d == 0:
                _braid_strand(pts, -7, 0, 21, half_w=2)
                _braid_strand(pts, 7, 0, 21, half_w=2)
            elif d == 1:
                _braid_strand(pts, -6, 0, 21, half_w=2)
                _braid_strand(pts, 6, 2, 19, half_w=1)
            elif d == 2:
                _braid_strand(pts, -3, 0, 21, half_w=2)
            elif d == 3:
                _braid_strand(pts, -6, 0, 21, half_w=2, back=True)
                _braid_strand(pts, 2, 1, 18, half_w=1, back=True)
            else:
                _braid_strand(pts, -7, 0, 21, half_w=2, back=True)
                _braid_strand(pts, 7, 0, 21, half_w=2, back=True)

        table[d] = pts

    # Build strip with exact symmetric mirroring around (HS - 1) / 2
    sheet = Image.new("RGBA", (HS * 8, HS), (0, 0, 0, 0))
    px = sheet.load()
    for d in range(8):
        mir = d > 4
        src = table[8 - d if mir else d]
        cell: dict[tuple[int, int], tuple[int, int, int]] = {}
        for (dx, dy), col in src.items():
            x = (HS - 1 - (MID + dx)) if mir else (MID + dx)
            y = MID + dy
            if 2 <= x < HS - 2 and 2 <= y < HS - 2:
                cell[(x, y)] = col
        # 1px dark outline
        for (x, y) in list(cell.keys()):
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) not in cell and 2 <= nx < HS - 2 and 2 <= ny < HS - 2:
                    cell[(nx, ny)] = G_OUT
        ox0 = d * HS
        for (x, y), col in cell.items():
            px[ox0 + x, y] = (col[0], col[1], col[2], 255)

    if include_clasps_preview:
        clasps = BEARD_CLASP_Y.get(beard_id, ())
        for cx, cy in clasps:
            for ox in range(-2, 3):
                tx = MID + cx + ox
                ty = MID + cy
                if 2 <= tx < HS - 2 and 2 <= ty < HS - 2:
                    px[tx, ty] = (*(GOLD_HI if ox <= 0 else GOLD), 255)
                    if ty + 1 < HS - 2:
                        px[tx, ty + 1] = (*(GOLD_DK if ox >= 1 else GOLD), 255)
    return sheet


# ------------------------------------------------------------------ 2. 8 Sculpted Scowling Dwarf Faces (448x56)

def generate_dwarf_face(gender: str, style: str) -> Image.Image:
    """High-detail sculpted Warcraft/LOTR dwarf face strip (448x56, 8 dirs)."""
    pal = SKIN_M if gender == "m" else SKIN_F
    brow_col = (88, 52, 34) if gender == "m" else (112, 62, 38)
    brow_dk = (48, 28, 22)
    eye_col = {"carrancudo": (86, 174, 228), "veterano": (118, 198, 232), "forjador": (236, 152, 62), "anciao": (108, 206, 158)}[style]
    if gender == "f" and style == "carrancudo":
        eye_col = (84, 186, 128)
    lip_col = (168, 86, 78) if gender == "f" else (118, 62, 54)

    table: dict[int, dict[tuple[int, int], tuple[int, int, int]]] = {}
    for d in range(5):
        pts: dict[tuple[int, int], tuple[int, int, int]] = {}
        # Broad squared dwarven cranium & jaw
        rx = 6.2 if gender == "m" else 5.8
        ry = 6.4
        _ell(pts, 0, -1, rx, ry, pal["mid"])
        if d in (0, 1, 2):
            _box(pts, -5 + d, 1, 5 + d // 2, 5, pal["mid"])
        # Volumetric top-left light planes
        for (x, y) in list(pts.keys()):
            if y <= -4 and x <= 2:
                pts[(x, y)] = pal["hi"]
            elif x >= 4 or y >= 4:
                pts[(x, y)] = pal["dk"]
        # Thick rounded ears
        if d in (0, 4):
            for s in (-1, 1):
                _box(pts, s * 6, -1, s * 7, 1, pal["dk"] if d == 4 else pal["mid"])
                if d == 0:
                    pts[(s * 6, 0)] = pal["dk"]

        if d in (0, 1, 2):
            # Overhanging brow shelf highlight
            bx0, bx1 = (-5, 5) if d == 0 else ((-3, 5) if d == 1 else (0, 6))
            _line(pts, bx0, -3, bx1, -3, pal["hi"])
            if style == "anciao" and d in (0, 1):
                _line(pts, bx0 + 2, -5, bx1 - 2, -5, pal["dk"])
            # Heavy scowling V-brow ridge + deep shadowed eye sockets
            eyes = [(-3, -1), (3, -1)] if d == 0 else ([(-1, -1), (4, -1)] if d == 1 else [(3, -1)])
            for ex, ey in eyes:
                pts[(ex, ey - 1)] = brow_dk
                pts[(ex, ey)] = INK
                pts[(ex, ey + 1)] = eye_col
                if d == 0:
                    ix = ex + (1 if ex < 0 else -1)
                    ox = ex + (-1 if ex < 0 else 1)
                    pts[(ix, ey - 1)] = brow_dk
                    pts[(ox, ey - 2 if style in ("carrancudo", "veterano") else ey - 1)] = brow_col
                    pts[(ex, ey - 2)] = brow_col
                    pts[(ex, ey + 2)] = pal["dk"]  # deep lower socket
                    if gender == "f":
                        pts[(ox, ey)] = INK
            if d == 0:
                # Furrowed glabella crease
                pts[(0, -2)] = brow_dk
                pts[(0, -3)] = pal["dk"]
            # Sculpted prominent bulbous dwarven nose (3 tones: hi bridge/tip + mid sides + dark under-shadow)
            if d == 0:
                _box(pts, -2, 0, 2, 1, pal["mid"])
                pts[(-1, -1)] = pal["hi"]
                pts[(0, -1)] = pal["hi"]
                pts[(0, 0)] = pal["tip"]
                pts[(-1, 0)] = pal["hi"]
                pts[(1, 0)] = pal["mid"]
                pts[(0, 1)] = pal["tip"] if gender == "f" else pal["hi"]
                pts[(-1, 1)] = pal["mid"]
                pts[(1, 1)] = pal["dk"]
                pts[(-2, 1)] = pal["dk"]
                pts[(2, 1)] = pal["dk"]
                _line(pts, -1, 2, 1, 2, pal["dk"])
            elif d == 1:
                _box(pts, 2, -1, 5, 1, pal["mid"])
                pts[(3, -1)] = pal["hi"]
                pts[(4, 0)] = pal["tip"]
                pts[(5, 0)] = pal["hi"]
                _line(pts, 2, 2, 5, 2, pal["dk"])
            else:
                _box(pts, 4, -1, 7, 1, pal["mid"])
                pts[(5, -1)] = pal["hi"]
                pts[(6, 0)] = pal["tip"]
                pts[(7, 0)] = pal["hi"]
                _line(pts, 4, 2, 7, 2, pal["dk"])

            # Style-specific details
            if style == "veterano" and d in (0, 1):
                # Diagonal battle scar over left cheek/brow
                _line(pts, -4 + d * 2, -4, -2 + d * 2, 3, (176, 84, 78))
            elif style == "forjador" and d in (0, 1):
                # Subtle forge soot across cheekbones + ember glow highlight
                pts[(-4 + d, 1)] = (92, 68, 58)
                pts[(4 + d // 2, 1)] = (92, 68, 58)
            elif style == "anciao" and d in (0, 1):
                # Carved golden clan rune on forehead
                pts[(0 if d == 0 else 2, -5)] = GOLD_HI
                pts[(0 if d == 0 else 2, -4)] = GOLD

            # Determined grim mouth
            mx = 0 if d == 0 else (2 if d == 1 else 4)
            _line(pts, mx - 2, 4, mx + 2, 4, lip_col if gender == "f" else INK)
            if d == 0 and gender == "f":
                pts[(-3, 2)] = (224, 134, 122)
                pts[(3, 2)] = (224, 134, 122)
        table[d] = pts

    # Veterano is asymmetric (scar across one side), mirror-copy others strictly
    sheet = Image.new("RGBA", (HS * 8, HS), (0, 0, 0, 0))
    px = sheet.load()
    for d in range(8):
        mir = d > 4
        src = table[8 - d if mir else d]
        cell: dict[tuple[int, int], tuple[int, int, int]] = {}
        for (dx, dy), col in src.items():
            x = (HS - 1 - (MID + dx)) if mir else (MID + dx)
            y = MID + dy
            if 2 <= x < HS - 2 and 2 <= y < HS - 2:
                cell[(x, y)] = col
        for (x, y) in list(cell.keys()):
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if (nx, ny) not in cell and 2 <= nx < HS - 2 and 2 <= ny < HS - 2:
                    cell[(nx, ny)] = INK
        ox0 = d * HS
        for (x, y), col in cell.items():
            px[ox0 + x, y] = (col[0], col[1], col[2], 255)
    return sheet


# ------------------------------------------------------------------ 3. Full-Body Heroic Dwarf 8-Dir Sheets (640x80)

def _draw_scale_mail(px, ox: int, x0: int, x1: int, y0: int, y1: int) -> None:
    """Draw volumetric staggered diamond/U-shaped armored scales + bronze V-collar trim."""
    cx = (x0 + x1) * 0.5
    span = max(1.0, (x1 - x0) * 0.5)
    for y in range(y0, y1 + 1):
        row = (y - y0) // 2
        off = 1 if (row % 2 == 1) else 0
        for x in range(x0, x1 + 1):
            # Subtle cylindrical chest volume shading (lit left-front, deep right flank)
            nx = (x - cx) / span
            local_x = (x - x0 + off) % 3
            local_y = (y - y0) % 2
            # Staggered U-scale rims instead of flat horizontal stripes
            if local_y == 1 and local_x == 1:
                col = STEEL_DK
            elif local_y == 0 and local_x == 0:
                col = STEEL_GL if nx < -0.15 else (STEEL_HI if nx < 0.35 else STEEL)
            elif local_y == 1 and local_x != 1:
                col = STEEL if nx < 0.1 else STEEL_DK
            else:
                col = STEEL_HI if nx < -0.35 else (STEEL if nx < 0.35 else STEEL_DK)
            px[ox + x, y] = (*col, 255)
    # Diagonal dark leather chest strap + brass stud for Warcraft silhouette richness
    for i in range(0, min(y1 - y0, x1 - x0) - 2):
        sx = x0 + 2 + i
        sy = y0 + 1 + i
        if sx <= x1 - 1 and sy <= y1 - 3:
            px[ox + sx, sy] = (*LEATHER_DK, 255)
            if sx + 1 <= x1 - 1:
                px[ox + sx + 1, sy] = (*(GOLD_HI if i in (4, 8) else LEATHER), 255)


def _draw_ram_pauldron(px, ox: int, cx: int, cy: int, rx: int = 5, ry: int = 4, horned: bool = False) -> None:
    """Sculpted Warcraft-style bronze/gold ram pauldron with rim rivets."""
    for y in range(cy - ry, cy + ry + 1):
        for x in range(cx - rx, cx + rx + 1):
            if ((x - cx) / max(rx, 1)) ** 2 + ((y - cy) / max(ry, 1)) ** 2 <= 1.0:
                if y == cy - ry or x == cx - rx:
                    col = GOLD_HI if y < cy else BRONZE_HI
                elif y >= cy + ry - 1:
                    col = BRONZE_DK
                elif abs(x - cx) == rx - 1 and y == cy:
                    col = GOLD
                else:
                    col = BRONZE if y <= cy else BRONZE_DK
                px[ox + x, y] = (*col, 255)
    # Ram horn swirl highlight + rivets
    px[ox + cx, cy] = (*GOLD_HI, 255)
    px[ox + cx - 1, cy + 1] = (*GOLD, 255)
    px[ox + cx + 1, cy - 1] = (*GOLD_DK, 255)
    if horned:
        px[ox + cx, cy - ry - 1] = (*FUR_HI, 255)
        px[ox + cx + (1 if cx >= 40 else -1), cy - ry - 2] = (*FUR, 255)


def _draw_cuffed_boot(px, ox: int, x0: int, x1: int, y_top: int, y_bot: int, fur_trim: bool = True) -> None:
    """Heavy folded-cuff mountain boot with metallic rivets resting cleanly at feet_y=64."""
    for y in range(y_top, y_bot + 1):
        for x in range(x0, x1 + 1):
            if y <= y_top + 2:
                # Folded steel/fur cuff
                if fur_trim and y == y_top:
                    col = FUR_HI if x < (x0 + x1) // 2 + 1 else FUR
                else:
                    col = STEEL_HI if x == x0 + 1 else (STEEL_DK if y == y_top + 2 else STEEL)
            elif y >= y_bot - 1:
                col = STEEL_DK if (x - x0) % 2 == 0 else LEATHER_DK
            else:
                col = LEATHER_HI if x <= x0 + 1 else (LEATHER_DK if x >= x1 - 1 else LEATHER)
            px[ox + x, y] = (*col, 255)
    # Center boot buckle/rivet stud
    mx = (x0 + x1) // 2
    px[ox + mx, y_top + 1] = (*GOLD_HI, 255)
    px[ox + mx, y_bot - 2] = (*STEEL_GL, 255)


def _add_body_outline(im: Image.Image, cell_w: int = BODY_CELL) -> Image.Image:
    """Add crisp 1px dark outline inside each cell while preserving binary alpha."""
    out = im.copy()
    src = im.load()
    dst = out.load()
    w, h = im.size
    for cy0 in range(0, h, cell_w):
        for cx0 in range(0, w, cell_w):
            for y in range(cy0 + 1, min(h - 1, cy0 + cell_w - 1)):
                for x in range(cx0 + 1, min(w - 1, cx0 + cell_w - 1)):
                    if src[x, y][3] >= 128:
                        continue
                    touch = any(
                        src[x + dx, y + dy][3] >= 128
                        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    )
                    if touch:
                        dst[x, y] = (*INK, 255)
    return out


def build_dwarf_body_sheet(
    gender: str = "m",
    beard_rgb: tuple[int, int, int] = (196, 86, 34),
    beard_style: str = "trancas_duplas",
    cloak_rgb: tuple[int, int, int] | None = None,
    horned_helm: bool = False,
    weapon: str | None = None,
    shield: bool = False,
    glow_hammer: bool = False,
) -> Image.Image:
    """Render an authentic 8-direction 640x80 Warcraft/LOTR heroic dwarf body sheet (feet_y=64)."""
    sheet = Image.new("RGBA", (BODY_CELL * 8, BODY_CELL), (0, 0, 0, 0))
    px = sheet.load()
    skin = SKIN_M if gender == "m" else SKIN_F
    br, bg, bb = beard_rgb
    b_dk = (max(0, int(br * 0.48)), max(0, int(bg * 0.44)), max(0, int(bb * 0.46)))
    b_mid = beard_rgb
    b_hi = (min(255, int(br * 1.24 + 18)), min(255, int(bg * 1.18 + 14)), min(255, int(bb * 1.10 + 8)))

    is_m = gender == "m"
    # Render directions 0..4 (S, SE, E, NE, N); mirror 5..7 cleanly from 3..1.
    for d in range(5):
        ox = d * BODY_CELL
        cx = 40
        back = d in (3, 4)
        side = d == 2
        qtr = d in (1, 3)

        # ---- 1. Back cloak (optional hunter/thane cape) ----
        if cloak_rgb is not None and d in (0, 1, 2, 3, 4):
            cr, cg, cb = cloak_rgb
            c_dk = (max(0, cr - 28), max(0, cg - 28), max(0, cb - 24))
            c_hi = (min(255, cr + 32), min(255, cg + 32), min(255, cb + 24))
            if back or d == 0:
                cw0, cw1 = cx - (11 if is_m else 9), cx + (11 if is_m else 9)
                for y in range(34, 59):
                    for x in range(cw0, cw1 + 1):
                        if back or x <= cw0 + 2 or x >= cw1 - 2:
                            px[ox + x, y] = (*(c_hi if x < cx - 3 else (c_dk if x > cx + 4 else cloak_rgb)), 255)
            elif qtr or side:
                for y in range(34, 58):
                    for x in range(cx - 10, cx - 2):
                        px[ox + x, y] = (*(c_hi if x < cx - 7 else c_dk), 255)

        # ---- 2. Sturdy Dwarven Legs & Heavy Cuffed Boots (feet_y=64) ----
        if side:
            # Side profile thick thighs & oversized forward boot
            for y in range(50, 56):
                for x in range(cx - 4, cx + 5):
                    px[ox + x, y] = (*(LEATHER_HI if x < cx else LEATHER_DK), 255)
            _draw_cuffed_boot(px, ox, cx - 5, cx + 7, 55, FEET_Y - 1, fur_trim=True)
        else:
            lw = 6 if is_m else 5
            lx0, lx1 = cx - 9, cx - 9 + lw
            rx0, rx1 = cx + 9 - lw, cx + 9
            if qtr:
                lx0 += 1; lx1 += 1; rx0 -= 1; rx1 -= 1
            for y in range(49, 55):
                for x in range(lx0, lx1 + 1):
                    px[ox + x, y] = (*(LEATHER_HI if x == lx0 else LEATHER), 255)
                for x in range(rx0, rx1 + 1):
                    px[ox + x, y] = (*(LEATHER if x == rx0 else LEATHER_DK), 255)
            _draw_cuffed_boot(px, ox, lx0 - 1, lx1 + 1, 55, FEET_Y - 1, fur_trim=True)
            _draw_cuffed_boot(px, ox, rx0 - 1, rx1 + 1, 55, FEET_Y - 1, fur_trim=True)

        # ---- 3. Barrel Torso with Overlapping Scale Mail & Rune Belt ----
        if side:
            tx0, tx1 = cx - 6, cx + 6
        elif qtr:
            tx0, tx1 = cx - (9 if is_m else 8), cx + (9 if is_m else 8)
        else:
            tx0, tx1 = cx - (11 if is_m else 9), cx + (11 if is_m else 9)
        ty0, ty1 = 33, 50
        _draw_scale_mail(px, ox, tx0, tx1, ty0, ty1)
        # Fur-trimmed waist fauld/tasset below belt
        for y in range(49, 52):
            for x in range(tx0 - 1, tx1 + 2):
                px[ox + x, y] = (*(FUR_HI if (x + y) % 3 == 0 else (FUR if x < cx else FUR_DK)), 255)
        # Heavy leather belt + glowing gold rune buckle
        for y in range(45, 49):
            for x in range(tx0 - 1, tx1 + 2):
                px[ox + x, y] = (*(LEATHER_HI if y == 45 else (LEATHER_DK if y == 48 else LEATHER)), 255)
        bx0, bx1 = (cx - 2, cx + 3) if not side else (cx + 2, cx + 6)
        for y in range(45, 49):
            for x in range(bx0, bx1 + 1):
                is_border = x in (bx0, bx1) or y in (45, 48)
                px[ox + x, y] = (*(GOLD_HI if (is_border and y == 45) else (GOLD if is_border else GOLD_DK)), 255)
        if not back:
            px[ox + (bx0 + bx1) // 2, 46] = (*RUNE_CYAN, 255)

        # ---- 4. Massive Arms, Riveted Bracers & Huge Smith Hands ----
        if side:
            # Near foreground arm thick & forward
            for y in range(36, 44):
                for x in range(cx - 2, cx + 4):
                    px[ox + x, y] = (*(STEEL_HI if x < cx else STEEL_DK), 255)
            # Riveted bracer
            for y in range(43, 48):
                for x in range(cx - 2, cx + 5):
                    px[ox + x, y] = (*(LEATHER_HI if y == 44 else LEATHER_DK), 255)
            px[ox + cx + 1, 45] = (*GOLD_HI, 255)
            # Big smith fist
            for y in range(48, 53):
                for x in range(cx - 1, cx + 5):
                    px[ox + x, y] = (*(skin["hi"] if x <= cx + 1 else skin["dk"]), 255)
        else:
            aw = 5 if is_m else 4
            for side_s in (-1, 1):
                ax0 = cx + side_s * (11 if is_m else 9) - (aw - 1 if side_s < 0 else 0)
                ax1 = ax0 + aw - 1
                # Upper arm (scale/skin)
                for y in range(35, 42):
                    for x in range(ax0, ax1 + 1):
                        px[ox + x, y] = (*(skin["hi"] if (side_s < 0 and x == ax0) else skin["mid"] if x < ax1 else skin["dk"]), 255)
                # Riveted dark bracer
                for y in range(42, 47):
                    for x in range(ax0 - 1, ax1 + 2):
                        edge = x in (ax0 - 1, ax1 + 1)
                        px[ox + x, y] = (*(GOLD if y == 43 and edge else (LEATHER_HI if side_s < 0 else LEATHER_DK)), 255)
                px[ox + (ax0 + ax1) // 2, 44] = (*STEEL_GL, 255)
                # Oversized square dwarven hand/gauntlet
                for y in range(47, 52):
                    for x in range(ax0 - 1, ax1 + 2):
                        px[ox + x, y] = (*(skin["hi"] if (y == 47 and side_s < 0) else (skin["dk"] if y == 51 else skin["mid"])), 255)

        # ---- 5. Massive Ram-Inspired Bronze Pauldrons (Zero-neck silhouette!) ----
        if side:
            _draw_ram_pauldron(px, ox, cx, 35, rx=6, ry=4, horned=horned_helm)
        else:
            p_off = 12 if is_m else 10
            _draw_ram_pauldron(px, ox, cx - p_off, 34, rx=5 if is_m else 4, ry=4, horned=horned_helm)
            _draw_ram_pauldron(px, ox, cx + p_off, 34, rx=5 if is_m else 4, ry=4, horned=horned_helm)

        # ---- 6. Broad Dwarven Head (Sunken between shoulders, NO spindly neck!) ----
        hx0, hx1 = cx - (6 if is_m else 5), cx + (6 if is_m else 5)
        hy0, hy1 = 23, 35
        for y in range(hy0, hy1 + 1):
            for x in range(hx0, hx1 + 1):
                if ((x - cx) / max(6.0, 1)) ** 2 + ((y - 29) / 6.5) ** 2 <= 1.05:
                    col = skin["hi"] if (y <= 26 and x <= cx + 1) else (skin["dk"] if (x >= cx + 4 or y >= 33) else skin["mid"])
                    px[ox + x, y] = (*col, 255)
        # Hair / cap / back braids (layered locks, zero checkerboard noise!)
        if back:
            for y in range(23, 34):
                for x in range(hx0 - 1, hx1 + 2):
                    # Smooth curving lock shading across the back of the head
                    rel = x - cx
                    strand = ((x + (y // 3)) % 3 == 0)
                    if rel < -2:
                        col = b_hi if not strand else b_mid
                    elif rel <= 2:
                        col = b_mid if not strand else b_dk
                    else:
                        col = b_dk
                    px[ox + x, y] = (*col, 255)
            # Twin thick braided back tails anchored cleanly below the hair crown
            for bx in (cx - 5, cx + 5):
                for y in range(32, 44):
                    ph = ((y - 32) // 2) % 2
                    px[ox + bx - 1, y] = (*(b_hi if ph == 0 else b_mid), 255)
                    px[ox + bx, y] = (*(b_mid if ph == 0 else b_dk), 255)
                    px[ox + bx + 1, y] = (*(b_dk if ph == 0 else b_hi), 255)
                for ry in (38, 42):
                    px[ox + bx - 1, ry] = (*GOLD_HI, 255)
                    px[ox + bx, ry] = (*GOLD, 255)
                    px[ox + bx + 1, ry] = (*GOLD_DK, 255)
        else:
            # Crown hair with smooth 3-tone transition (no abrupt vertical center split!)
            for y in range(22, 26):
                for x in range(hx0 - 1, hx1 + 2):
                    if abs(x - cx) <= 6 - (24 - y if y < 24 else 0):
                        rel = x - cx
                        if rel <= -3:
                            col = b_hi
                        elif rel <= 1:
                            col = b_hi if (y == 22 or (x + y) % 3 == 0) else b_mid
                        elif rel <= 4:
                            col = b_mid
                        else:
                            col = b_dk
                        px[ox + x, y] = (*col, 255)
            # Heavy scowling V-brow ridge + deep vivid eyes
            eye_col = (84, 176, 228) if is_m else (84, 196, 128)
            if not side:
                ey = 27
                ex_list = (cx - 3, cx + 3) if d == 0 else (cx - 1, cx + 4)
                for ex in ex_list:
                    px[ox + ex, ey - 1] = (*b_dk, 255)
                    px[ox + ex, ey] = (*INK, 255)
                    px[ox + ex, ey + 1] = (*eye_col, 255)
                    if is_m:
                        px[ox + ex + (1 if ex < cx else -1), ey - 1] = (*b_dk, 255)
                        px[ox + ex + (-1 if ex < cx else 1), ey - 2] = (*b_mid, 255)
                # Sculpted bulbous dwarven nose (3 tones)
                nx = cx if d == 0 else cx + 3
                px[ox + nx, 28] = (*skin["tip"], 255)
                px[ox + nx - 1, 28] = (*skin["hi"], 255)
                px[ox + nx + 1, 28] = (*skin["mid"], 255)
                px[ox + nx, 29] = (*skin["tip"], 255)
                px[ox + nx - 1, 29] = (*skin["mid"], 255)
                px[ox + nx + 1, 29] = (*skin["dk"], 255)
                for bx_i in range(nx - 1, nx + 2):
                    px[ox + bx_i, 30] = (*skin["dk"], 255)
            else:
                # Side profile: prominent brow + sculpted nose jutting forward!
                px[ox + cx + 4, 26] = (*b_dk, 255)
                px[ox + cx + 4, 27] = (*INK, 255)
                px[ox + cx + 5, 27] = (*eye_col, 255)
                px[ox + cx + 6, 28] = (*skin["tip"], 255)
                px[ox + cx + 7, 29] = (*skin["tip"], 255)
                px[ox + cx + 6, 29] = (*skin["hi"], 255)
                px[ox + cx + 6, 30] = (*skin["dk"], 255)

            # ---- 7. Monumental Braided Beard / Female Twin Ringed Braids ----
            if is_m:
                if beard_style == "escudo_real":
                    for y in range(31, 47):
                        bw = 7 if y < 44 else 6 - (y - 44)
                        bx_c = cx if not side else cx + 4
                        for x in range(bx_c - (bw if not side else 4), bx_c + bw + 1):
                            groove = (y in (36, 41)) or ((x - bx_c) % 3 == 0 and y > 33)
                            px[ox + x, y] = (*(b_dk if groove else (b_hi if x < bx_c else b_mid)), 255)
                    # Central gold rune clasp
                    cx_cl = cx if not side else cx + 5
                    for yy in (39, 40):
                        for xx in range(cx_cl - 2, cx_cl + 3):
                            px[ox + xx, yy] = (*(GOLD_HI if yy == 39 else GOLD_DK), 255)
                elif beard_style == "vento_selvagem":
                    for y in range(31, 45):
                        shift = (y - 31) // 2
                        bx_c = cx if not side else cx + 4
                        for x in range(bx_c - 6, bx_c + 7 + shift):
                            px[ox + x, y] = (*(b_hi if (x + y) % 3 == 0 else (b_dk if y % 4 == 0 else b_mid)), 255)
                else:
                    # Twin thick braided chest tails with golden clasps + wide mustache
                    bx_c = cx if not side else cx + 4
                    if not side:
                        for y in range(31, 42):
                            hw = 7 - (y - 31) // 3
                            for x in range(bx_c - hw, bx_c + hw + 1):
                                px[ox + x, y] = (*(b_hi if x < bx_c - 1 and y < 37 else (b_dk if (x - bx_c) % 3 == 0 else b_mid)), 255)
                        for btx in (bx_c - 4, bx_c + 4):
                            for y in range(37, 48):
                                ph = ((y - 37) // 2) % 2
                                px[ox + btx - 1, y] = (*(b_hi if ph == 0 else b_mid), 255)
                                px[ox + btx, y] = (*(b_mid if ph == 0 else b_dk), 255)
                                px[ox + btx + 1, y] = (*(b_dk if ph == 0 else b_hi), 255)
                            # Golden binding rings
                            for ry in (41, 45):
                                px[ox + btx - 1, ry] = (*GOLD_HI, 255)
                                px[ox + btx, ry] = (*GOLD, 255)
                                px[ox + btx + 1, ry] = (*GOLD_DK, 255)
                    else:
                        for y in range(31, 47):
                            for x in range(cx + 2, cx + 8):
                                px[ox + x, y] = (*(b_hi if x > cx + 5 else (b_dk if y % 3 == 0 else b_mid)), 255)
                        for x in range(cx + 3, cx + 8):
                            px[ox + x, 41] = (*GOLD_HI, 255)
                # Wide sweeping mustache
                if not side:
                    for i in range(0, 9):
                        drop = i // 3
                        for s in (-1, 1):
                            px[ox + cx + s * i, 30 + drop] = (*(b_hi if i < 6 else b_mid), 255)
                            px[ox + cx + s * i, 31 + drop] = (*(b_mid if i < 5 else b_dk), 255)
            else:
                # Female: twin thick braided pigtails with golden rings + confident smile
                if not side:
                    for x in (cx - 1, cx, cx + 1):
                        px[ox + x, 32] = (*(184, 92, 84), 255)
                    for btx in (cx - 6, cx + 6):
                        for y in range(28, 45):
                            ph = ((y - 28) // 2) % 2
                            px[ox + btx - 1, y] = (*(b_hi if ph == 0 else b_mid), 255)
                            px[ox + btx, y] = (*(b_mid if ph == 0 else b_dk), 255)
                            px[ox + btx + 1, y] = (*(b_dk if ph == 0 else b_hi), 255)
                        for ry in (34, 41):
                            px[ox + btx - 1, ry] = (*GOLD_HI, 255)
                            px[ox + btx, ry] = (*GOLD, 255)
                            px[ox + btx + 1, ry] = (*GOLD_DK, 255)
                else:
                    for y in range(28, 45):
                        px[ox + cx - 2, y] = (*(b_hi if y % 2 == 0 else b_mid), 255)
                        px[ox + cx - 1, y] = (*b_dk, 255)
                    px[ox + cx - 2, 35] = (*GOLD_HI, 255)
                    px[ox + cx - 1, 35] = (*GOLD_DK, 255)

        # ---- 8. Optional Horned Mountain Helm ----
        if horned_helm:
            for y in range(20, 26):
                for x in range(cx - 7, cx + 8):
                    if abs(x - cx) <= 7 - max(0, 22 - y):
                        px[ox + x, y] = (*(STEEL_HI if (y == 21 or x < cx) else STEEL_DK), 255)
            # Crown gem
            if not back:
                px[ox + cx, 22] = (*GOLD_HI, 255)
                px[ox + cx, 23] = (*RED_HI, 255)
            # Curved great ivory horns
            for s in (-1, 1):
                for i in range(0, 9):
                    hx = cx + s * (7 + i // 2)
                    hy = 23 - i
                    px[ox + hx, hy] = (*(FUR_HI if i > 3 else FUR), 255)
                    px[ox + hx + s, hy] = (*FUR_DK, 255)

        # ---- 9. Optional Weapons & Shield ----
        if weapon == "axe" and not back:
            ax = cx + (17 if is_m else 14) + (1 if qtr else 0)
            # Forged ash haft with brass pommel & wrapped leather grip
            for y in range(18, 54):
                px[ox + ax, y] = (*(LEATHER_HI if y % 3 == 0 else (LEATHER if y % 3 == 1 else LEATHER_DK)), 255)
            px[ox + ax, 54] = (*GOLD_HI, 255)
            px[ox + ax - 1, 54] = (*GOLD_DK, 255)
            px[ox + ax + 1, 54] = (*GOLD_DK, 255)
            # Authentic solid double-bearded crescent Warcraft dwarven battle-axe
            for y in range(17, 30):
                dy = abs(y - 23.0)
                if dy <= 1.2:
                    for dx in range(-3, 4):
                        px[ox + ax + dx, y] = (*(GOLD_HI if dx == 0 else STEEL_DK), 255)
                else:
                    outer = int(round(3.0 + dy * 0.68))
                    inner = 2 if dy <= 4.5 else 3
                    if y in (17, 29):
                        inner = max(3, outer - 3)
                    for s in (-1, 1):
                        for adx in range(inner, outer + 1):
                            is_edge = adx == outer
                            is_bevel = adx == outer - 1
                            if is_edge:
                                col = STEEL_GL if (s < 0 or y < 23) else STEEL_HI
                            elif is_bevel:
                                col = STEEL_HI if y < 23 else STEEL
                            else:
                                col = STEEL_DK if s > 0 else STEEL
                            px[ox + ax + s * adx, y] = (*col, 255)
            # Short steel top spike finial
            for y in (15, 16):
                px[ox + ax, y] = (*(STEEL_GL if y == 15 else STEEL_HI), 255)
        elif weapon == "hammer" and not back:
            ax = cx + 17
            for y in range(19, 52):
                px[ox + ax, y] = (*(BRONZE_HI if y % 2 == 0 else BRONZE_DK), 255)
            for y in range(17, 25):
                for dx in range(-5, 6):
                    px[ox + ax + dx, y] = (*(STEEL_HI if y < 20 else STEEL_DK), 255)
            if glow_hammer:
                for yy in (20, 21):
                    for dx in (-3, 0, 3):
                        px[ox + ax + dx, yy] = (*(RUNE_CORE if dx == 0 else RUNE_CYAN), 255)
        elif weapon == "crossbow" and not back:
            bx = cx + 15
            for y in range(36, 48):
                px[ox + bx, y] = (*LEATHER_HI, 255)
            for dx in range(-5, 6):
                px[ox + bx + dx, 38] = (*(STEEL_GL if abs(dx) > 3 else STEEL), 255)

        if shield and not back:
            sx0, sy0 = cx - 17, 36
            for y in range(sy0, sy0 + 16):
                for x in range(sx0, sx0 + 12):
                    if ((x - (sx0 + 5.5)) / 5.8) ** 2 + ((y - (sy0 + 7.5)) / 7.8) ** 2 <= 1.0:
                        rim = ((x - (sx0 + 5.5)) / 4.4) ** 2 + ((y - (sy0 + 7.5)) / 6.0) ** 2 > 1.0
                        if rim:
                            px[ox + x, y] = (*(GOLD_HI if y < sy0 + 7 else GOLD_DK), 255)
                        else:
                            px[ox + x, y] = (*(STEEL_HI if x < sx0 + 5 else STEEL_DK), 255)
            px[ox + sx0 + 5, sy0 + 7] = (*GOLD_HI, 255)
            px[ox + sx0 + 6, sy0 + 7] = (*GOLD, 255)

    # Mirror NE(3), E(2), SE(1) into NW(5), W(6), SW(7)
    for dst_d, src_d in ((5, 3), (6, 2), (7, 1)):
        sox, dox = src_d * BODY_CELL, dst_d * BODY_CELL
        for y in range(BODY_CELL):
            for x in range(BODY_CELL):
                px[dox + (BODY_CELL - 1 - x), y] = px[sox + x, y]

    return _add_body_outline(sheet, cell_w=BODY_CELL)


def _measure_shoulder_width(sheet: Image.Image, dir_idx: int = 0, cell_w: int = BODY_CELL) -> int:
    """Measure opaque pixel span across the torso/shoulder band (y=32..42)."""
    ox = dir_idx * cell_w
    px = sheet.load()
    max_w = 0
    for y in range(32, 43):
        xs = [x for x in range(cell_w) if px[ox + x, y][3] >= 128]
        if xs:
            max_w = max(max_w, xs[-1] - xs[0] + 1)
    return max_w


# ------------------------------------------------------------------ 4. MCP Integration (detail.py + customization.py)

def _run_mcp_dwarf_polish(raw_m: Path, out_m_png: Path, out_m_ase: Path, raw_f: Path, out_f_png: Path, out_f_ase: Path, pack_dir: Path) -> dict:
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe unavailable"}
    probe = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import detail, customization

async def main():
    rm_png = json.loads(await detail.refine_pixel_craft({str(raw_m)!r}, {str(out_m_png)!r}, light_dir="top_left", outline_mode="selective", form_shading=0.32, cleanup_jaggies=True, preserve_eyes=True, overwrite=True))
    rm_ase = json.loads(await detail.refine_pixel_craft({str(raw_m)!r}, {str(out_m_ase)!r}, light_dir="top_left", outline_mode="selective", form_shading=0.32, cleanup_jaggies=True, preserve_eyes=True, overwrite=True))
    rf_png = json.loads(await detail.refine_pixel_craft({str(raw_f)!r}, {str(out_f_png)!r}, light_dir="top_left", outline_mode="selective", form_shading=0.32, cleanup_jaggies=True, preserve_eyes=True, overwrite=True))
    rf_ase = json.loads(await detail.refine_pixel_craft({str(raw_f)!r}, {str(out_f_ase)!r}, light_dir="top_left", outline_mode="selective", form_shading=0.32, cleanup_jaggies=True, preserve_eyes=True, overwrite=True))

    audits = []
    for sub in ("beards", "faces"):
        sdir = Path({str(pack_dir)!r}) / sub
        for png in sorted(sdir.glob("*.png")):
            is_gray = (sub == "beards")
            check_sym = "veterano" not in png.stem
            aud = json.loads(await customization.audit_head_strip(str(png), check_grayscale=is_gray, check_symmetry=check_sym))
            audits.append({{"file": png.name, "valid": aud["valid"], "issues": aud.get("issues", [])}})
            ase_out = png.with_suffix(".aseprite")
            await customization.pack_head_strip_to_aseprite(str(png), str(ase_out), overwrite=True)

    print(json.dumps({{
        "ok": rm_png["ok"] and rm_ase["ok"] and rf_png["ok"] and rf_ase["ok"] and all(a["valid"] for a in audits),
        "male": {{"before": rm_png["before_score"], "after": rm_png["after_score"], "delta": rm_png["delta_score"], "sel_out_ratio": rm_png["after_metrics"]["sel_out_ratio"]}},
        "female": {{"before": rf_png["before_score"], "after": rf_png["after_score"], "delta": rf_png["delta_score"], "sel_out_ratio": rf_png["after_metrics"]["sel_out_ratio"]}},
        "head_audits_total": len(audits),
        "head_audits_failed": [a for a in audits if not a["valid"]],
    }}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=180)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-400:]}
    return json.loads(proc.stdout.strip().splitlines()[-1])


# ------------------------------------------------------------------ 5. Visual Inspection Sheets (3 PNGs)

def _crop_cell(sheet: Image.Image, idx: int, cell_w: int = BODY_CELL, cell_h: int = BODY_CELL) -> Image.Image:
    return sheet.crop((idx * cell_w, 0, (idx + 1) * cell_w, cell_h))


def _load_old_human_baseline(root: Path) -> Image.Image:
    """Composite Alikhann's real human skin0 + iron_full/leather_chest at frame 0, scaled slightly shorter like old anao."""
    old_sheet = Image.new("RGBA", (BODY_CELL * 8, BODY_CELL), (0, 0, 0, 0))
    base_dir = root / "assets/characters/human"
    layers = [base_dir / "skin0.png", base_dir / "iron_full.png"]
    comp = Image.new("RGBA", (BODY_CELL, BODY_CELL * 8), (0, 0, 0, 0))
    loaded = False
    for lp in layers:
        if lp.is_file():
            with Image.open(lp) as raw:
                col0 = raw.convert("RGBA").crop((0, 0, BODY_CELL, BODY_CELL * 8))
                comp.alpha_composite(col0, (0, 0))
                loaded = True
    if not loaded:
        return old_sheet
    for di in range(8):
        c = comp.crop((0, di * BODY_CELL, BODY_CELL, (di + 1) * BODY_CELL))
        # Mimic old shrunken-human dwarf (-6 px height, unchanged narrow shoulders)
        sh_c = c.resize((BODY_CELL, int(BODY_CELL * 0.90)), Image.Resampling.NEAREST)
        old_sheet.alpha_composite(sh_c, (di * BODY_CELL, BODY_CELL - sh_c.height - 2))
    return old_sheet


def _render_before_after_sheet(
    root: Path,
    out_path: Path,
    dwarf_m: Image.Image,
    dwarf_f: Image.Image,
    old_sh_w: int,
    new_m_sh_w: int,
    new_f_sh_w: int,
    scores: dict,
) -> None:
    scale = 3
    tile = BODY_CELL * scale
    W = 4 * tile + 210
    H = 3 * (tile + 32) + 92
    canvas = Image.new("RGBA", (W, H), (20, 17, 26, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=False)
    f_bold = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    dr.text((16, 12), "OVERHAUL ANÃO (Warcraft / LOTR) — Comparativo Antes vs Depois (3x pixel-perfect)", fill=(242, 196, 98, 255), font=f_title)
    dr.text((16, 36), f"Largura de ombros em S: Antigo (humano rebaixado) {old_sh_w} px  →  Anão Heroico M {new_m_sh_w} px  |  Anã Heroica F {new_f_sh_w} px", fill=(208, 198, 180, 255), font=f_sub)

    old_sheet = _load_old_human_baseline(root)

    rows = [
        ("ANTIGO\n(humano rebaixado)", old_sheet, old_sh_w, "Baseline"),
        ("NOVO ANÃO M\n(Warcraft/LOTR + sel-out)", dwarf_m, new_m_sh_w, f"{scores.get('male', {}).get('before', 0)} → {scores.get('male', {}).get('after', 0)}"),
        ("NOVA ANÃ F\n(atlética + tranças)", dwarf_f, new_f_sh_w, f"{scores.get('female', {}).get('before', 0)} → {scores.get('female', {}).get('after', 0)}"),
    ]
    views = ((0, "S (Frente)"), (1, "SE (3/4)"), (2, "E (Lado)"), (4, "N (Costas)"))

    for ri, (label, sh, shw, sc_txt) in enumerate(rows):
        y0 = 74 + ri * (tile + 32)
        dr.text((16, y0 + 78), label, fill=(238, 224, 198, 255), font=f_bold)
        dr.text((16, y0 + 122), f"Ombros: {shw} px", fill=(168, 212, 162, 255), font=f_sm)
        dr.text((16, y0 + 142), f"Craft: {sc_txt}", fill=(142, 198, 236, 255), font=f_sm)
        for ci, (di, vlbl) in enumerate(views):
            x0 = 196 + ci * tile
            dr.rectangle([x0 + 4, y0, x0 + tile - 4, y0 + tile], fill=(38, 34, 48, 255), outline=(72, 62, 86, 255))
            gy = y0 + FEET_Y * scale
            dr.line([(x0 + 8, gy), (x0 + tile - 8, gy)], fill=(120, 96, 62, 255))
            cell = _crop_cell(sh, di).resize((tile, tile), Image.Resampling.NEAREST)
            canvas.alpha_composite(cell, (x0, y0))
            if ri == 0:
                dr.text((x0 + 10, y0 - 20), vlbl, fill=(228, 212, 184, 255), font=f_sub)

    canvas.save(out_path, "PNG")


def _render_beards_faces_sheet(
    out_path: Path,
    beards: dict[str, Image.Image],
    faces: dict[str, Image.Image],
    archetypes: list[tuple[str, Image.Image]],
) -> None:
    W, H = 1360, 996
    canvas = Image.new("RGBA", (W, H), (20, 17, 26, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    dr.text((18, 10), "ANÕES — 8 Rostos Carrancudos (4M+4F) + 8 Barbas Monumentais (4 tintas) + 4 Arquétipos Completos", fill=(242, 196, 98, 255), font=f_title)

    # Row 1: 8 sculpted faces (2x zoom S + SE)
    dr.text((18, 42), "Rostos Esculpidos (nariz 3 tons + sobrancelha em V, 2x S / SE):", fill=(214, 200, 178, 255), font=f_sub)
    fx = 18
    for key, fim in faces.items():
        dr.rectangle([fx, 64, fx + 158, 192], fill=(38, 34, 48, 255), outline=(74, 64, 88, 255))
        s_im = _crop_cell(fim, 0, HS, HS).resize((76, 76), Image.Resampling.NEAREST)
        se_im = _crop_cell(fim, 1, HS, HS).resize((76, 76), Image.Resampling.NEAREST)
        canvas.alpha_composite(s_im, (fx + 2, 76))
        canvas.alpha_composite(se_im, (fx + 80, 76))
        dr.text((fx + 8, 166), key, fill=(232, 220, 196, 255), font=f_sm)
        fx += 166

    # Section 2: 8 Monumental Beards (each shown in 4 dwarf color tints at 2x)
    dr.text((18, 208), "8 Barbas Monumentais (escala de cinza tintável → 4 paletas: Ruivo Forja / Ouro Bronze / Carvão / Branco Ancião):", fill=(214, 200, 178, 255), font=f_sub)
    b_list = list(beards.items())
    for bi, (bid, bim) in enumerate(b_list):
        col, row = bi % 4, bi // 4
        bx0 = 18 + col * 332
        by0 = 232 + row * 198
        dr.rectangle([bx0, by0, bx0 + 322, by0 + 188], fill=(34, 30, 44, 255), outline=(78, 66, 90, 255))
        dr.text((bx0 + 8, by0 + 6), bid.replace("anao_barba_", ""), fill=(242, 198, 108, 255), font=f_sub)
        for ti, (tname, trgb) in enumerate(DWARF_TINTS):
            tinted = _tint_gray(bim, trgb)
            s_c = _crop_cell(tinted, 0, HS, HS).resize((74, 74), Image.Resampling.NEAREST)
            canvas.alpha_composite(s_c, (bx0 + 6 + ti * 78, by0 + 28))
            dr.text((bx0 + 8 + ti * 78, by0 + 104), tname.split()[0], fill=(196, 188, 172, 255), font=f_sm)
        for vi, di in enumerate((1, 2, 4)):
            gc = _crop_cell(bim, di, HS, HS).resize((58, 58), Image.Resampling.NEAREST)
            canvas.alpha_composite(gc, (bx0 + 18 + vi * 98, by0 + 124))
            dr.text((bx0 + 18 + vi * 98 + 62, by0 + 148), DIRS_8[di], fill=(166, 158, 148, 255), font=f_sm)

    # Section 3: 4 Full Heroic Dwarf Archetypes (3x pixel-perfect S + SE)
    dr.text((18, 640), "4 Arquétipos Heroicos Completos (escala 2x–3x, S + SE):", fill=(214, 200, 178, 255), font=f_sub)
    ax = 18
    for name, aim in archetypes:
        dr.rectangle([ax, 666, ax + 322, 974], fill=(38, 34, 48, 255), outline=(112, 88, 56, 255))
        s_a = _crop_cell(aim, 0, BODY_CELL, BODY_CELL).resize((156, 156), Image.Resampling.NEAREST)
        se_a = _crop_cell(aim, 1, BODY_CELL, BODY_CELL).resize((156, 156), Image.Resampling.NEAREST)
        canvas.alpha_composite(s_a, (ax + 4, 704))
        canvas.alpha_composite(se_a, (ax + 162, 704))
        dr.text((ax + 10, 676), name, fill=(246, 208, 114, 255), font=f_sub)
        dr.text((ax + 46, 894), "S (Frente)", fill=(188, 180, 166, 255), font=f_sm)
        dr.text((ax + 206, 894), "SE (3/4)", fill=(188, 180, 166, 255), font=f_sm)
        ax += 332

    canvas.save(out_path, "PNG")


def _render_closeup_sheet(
    out_path: Path,
    raw_m: Image.Image,
    ref_m: Image.Image,
    raw_f: Image.Image,
    ref_f: Image.Image,
    scores: dict,
) -> None:
    W, H = 1360, 772
    canvas = Image.new("RGBA", (W, H), (18, 15, 24, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    dr.text((18, 10), "MACRO ZOOM 8x — Trabalho Fino Pixel-a-Pixel (RAW vs aseprite-mcp detail.refine_pixel_craft sel-out)", fill=(242, 196, 98, 255), font=f_title)

    m_sc = scores.get("male", {})
    f_sc = scores.get("female", {})
    dr.text(
        (18, 36),
        f"Anão M craft_score: {m_sc.get('before', 0)} → {m_sc.get('after', 0)} (+{m_sc.get('delta', 0)}) | sel_out_ratio: {m_sc.get('sel_out_ratio', 0):.2%}   •   "
        f"Anã F craft_score: {f_sc.get('before', 0)} → {f_sc.get('after', 0)} (+{f_sc.get('delta', 0)}) | sel_out_ratio: {f_sc.get('sel_out_ratio', 0):.2%}",
        fill=(158, 224, 178, 255),
        font=f_sub,
    )

    zoom = 8
    crops = [
        ("ANÃO M — RAW (contorno preto)", raw_m.crop((16, 15, 64, 65)), 18, 78),
        ("ANÃO M — MCP sel-out + volume", ref_m.crop((16, 15, 64, 65)), 424, 78),
        ("ANÃ F — MCP sel-out + tranças", ref_f.crop((16, 15, 64, 65)), 830, 78),
    ]
    for title, crop_im, ox, oy in crops:
        dr.text((ox, oy - 20), title, fill=(238, 224, 196, 255), font=f_sub)
        dr.rectangle([ox, oy, ox + crop_im.width * zoom + 2, oy + crop_im.height * zoom + 2], fill=(34, 30, 44, 255), outline=(94, 78, 106, 255))
        canvas.alpha_composite(crop_im.resize((crop_im.width * zoom, crop_im.height * zoom), Image.Resampling.NEAREST), (ox + 1, oy + 1))

    callouts = [
        ("Nariz 3 tons + V-brow (M)", ref_m.crop((30, 22, 50, 36))),
        ("Machado duplo Warcraft", ref_m.crop((48, 14, 68, 34))),
        ("Escamas + ombreira + alça", ref_m.crop((22, 30, 46, 48))),
        ("Botas rebitadas (feet_y=64)", ref_m.crop((26, 52, 54, 66))),
        ("Anã rosto + tranças", ref_f.crop((28, 22, 52, 38))),
        ("Anã ombreira + cinto", ref_f.crop((24, 32, 56, 50))),
    ]
    cx = 18
    by = 524
    dr.text((18, by - 22), "Detalhes Microscópicos (zoom pixel-perfect, alfa estritamente binário 0/255):", fill=(242, 196, 98, 255), font=f_sub)
    for lbl, cim in callouts:
        dr.rectangle([cx, by, cx + 210, by + 214], fill=(30, 26, 38, 255), outline=(88, 72, 104, 255))
        z = min(196 // cim.width, 186 // cim.height)
        zim = cim.resize((cim.width * z, cim.height * z), Image.Resampling.NEAREST)
        canvas.alpha_composite(zim, (cx + (210 - zim.width) // 2, by + (188 - zim.height) // 2))
        dr.text((cx + 8, by + 192), lbl, fill=(216, 206, 188, 255), font=f_sm)
        cx += 220

    canvas.save(out_path, "PNG")


# ------------------------------------------------------------------ 6. Public Orchestrator

def run_dwarf_overhaul(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    pack_dir = root / "art_src/aseprite/dwarf_overhaul"
    beards_dir = pack_dir / "beards"
    faces_dir = pack_dir / "faces"
    bodies_dir = pack_dir / "bodies"
    for d in (beards_dir, faces_dir, bodies_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Generate 8 monumental beards
    beards: dict[str, Image.Image] = {}
    for bid in DWARF_BEARDS:
        bim = generate_dwarf_beard(bid, include_clasps_preview=False)
        bim.save(beards_dir / f"{bid}.png")
        beards[bid] = bim

    # 2. Generate 8 sculpted faces (4M + 4F)
    faces: dict[str, Image.Image] = {}
    for g in ("m", "f"):
        for st in DWARF_FACE_STYLES:
            fid = f"anao_{g}_{st}"
            fim = generate_dwarf_face(g, st)
            fim.save(faces_dir / f"{fid}.png")
            faces[fid] = fim

    # 3. Build RAW full-body heroic Dwarf M & F sheets
    raw_m = build_dwarf_body_sheet("m", beard_rgb=(196, 86, 34), beard_style="trancas_duplas", weapon="axe", shield=False)
    raw_f = build_dwarf_body_sheet("f", beard_rgb=(184, 72, 34), beard_style="trancas_duplas", weapon=None, shield=False)
    raw_m_p = bodies_dir / "anao_heroico_m_raw.png"
    raw_f_p = bodies_dir / "anao_heroico_f_raw.png"
    ref_m_p = bodies_dir / "anao_heroico_m.png"
    ref_f_p = bodies_dir / "anao_heroico_f.png"
    ref_m_ase = bodies_dir / "anao_heroico_m.aseprite"
    ref_f_ase = bodies_dir / "anao_heroico_f.aseprite"
    raw_m.save(raw_m_p)
    raw_f.save(raw_f_p)

    # 4. Polish both bodies + audit/pack all 16 head strips via aseprite-mcp
    mcp_res: dict = {"ok": False, "skipped": True}
    if run_mcp:
        mcp_res = _run_mcp_dwarf_polish(raw_m_p, ref_m_p, ref_m_ase, raw_f_p, ref_f_p, ref_f_ase, pack_dir)
    if ref_m_p.is_file() and ref_f_p.is_file():
        ref_m = Image.open(ref_m_p).convert("RGBA")
        ref_f = Image.open(ref_f_p).convert("RGBA")
    else:
        ref_m, ref_f = raw_m, raw_f
        ref_m.save(ref_m_p)
        ref_f.save(ref_f_p)

    # 5. Build 4 complete heroic dwarf archetypes
    archetypes = [
        ("Thane da Montanha (M)", build_dwarf_body_sheet("m", beard_rgb=(214, 162, 64), beard_style="trancas_duplas", horned_helm=True, weapon="axe", cloak_rgb=RED_DK)),
        ("Caçador das Neves (M)", build_dwarf_body_sheet("m", beard_rgb=(196, 86, 34), beard_style="vento_selvagem", cloak_rgb=HOOD, weapon="crossbow")),
        ("Forjador Rúnico (M)", build_dwarf_body_sheet("m", beard_rgb=(224, 220, 214), beard_style="escudo_real", weapon="hammer", glow_hammer=True)),
        ("Escudeira das Cavernas (F)", build_dwarf_body_sheet("f", beard_rgb=(192, 76, 36), beard_style="trancas_duplas", weapon="axe", shield=True, cloak_rgb=STEEL_DK)),
    ]

    # Measure real shoulder width from the human baseline sheet (skin0 + iron_full)
    old_sh_w = 14
    old_baseline = _load_old_human_baseline(root)
    old_m_w = _measure_shoulder_width(old_baseline, dir_idx=0, cell_w=BODY_CELL)
    if old_m_w > 0:
        old_sh_w = old_m_w
    new_m_sh_w = _measure_shoulder_width(ref_m, dir_idx=0)
    new_f_sh_w = _measure_shoulder_width(ref_f, dir_idx=0)

    # 6. Render 3 inspection sheets
    ba_p = out / "dwarf_before_after_sheet.png"
    bf_p = out / "dwarf_beards_faces_sheet.png"
    cu_p = out / "dwarf_craft_closeup_sheet.png"
    _render_before_after_sheet(root, ba_p, ref_m, ref_f, old_sh_w, new_m_sh_w, new_f_sh_w, mcp_res)
    _render_beards_faces_sheet(bf_p, beards, faces, archetypes)
    _render_closeup_sheet(cu_p, raw_m, ref_m, raw_f, ref_f, mcp_res)

    rep = {
        "counts": {"beards": len(beards), "faces": len(faces), "bodies": 2, "archetypes": len(archetypes)},
        "mcp_ok": bool(mcp_res.get("ok", False)),
        "body_scores": {"male": mcp_res.get("male", {}), "female": mcp_res.get("female", {})},
        "head_audits_total": mcp_res.get("head_audits_total", 0),
        "head_audits_failed": mcp_res.get("head_audits_failed", []),
        "measured_shoulders_px": {"old_human_baseline": old_sh_w, "new_dwarf_m": new_m_sh_w, "new_dwarf_f": new_f_sh_w},
        "outputs": {
            "before_after_sheet": str(ba_p.relative_to(root)).replace("\\", "/"),
            "beards_faces_sheet": str(bf_p.relative_to(root)).replace("\\", "/"),
            "closeup_sheet": str(cu_p.relative_to(root)).replace("\\", "/"),
            "pack_dir": str(pack_dir.relative_to(root)).replace("\\", "/"),
        },
    }
    (out / "dwarf_overhaul_qa.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rep
