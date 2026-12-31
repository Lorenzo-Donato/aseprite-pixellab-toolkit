"""Cavalry, Mounts & Stables Engine for aseprite-mcp.

Engine-neutral pure-Pillow 3-layer occlusion renderer (112x96 RGBA cells, feet_y=84,
8 directions S/SE/E/NE/N/NW/W/SW) supporting:
  - 3 mount types: warhorse (destrier), mountain_pony (compact dwarf/halfling mount),
    and strider_avian (PROTOTYPE bipedal avian mount inspired by ratites / Chocobo / Peco-Peco).
  - 4 biomechanical gaits: idle, trot, gallop (4-beat Muybridge horse / 2-beat avian run), charge.
  - Multi-species pelvis-anchored rider composition (`mount_back`, `rider_mounted`, `mount_front`,
    `mounted_weapon`) so tall elves, broad dwarves, humans, halflings & kobolds fit seamlessly!
  - 5 medieval stable props (hitching_post, water_trough, hay_bale, saddle_rack, stall_gate).
  - Strictly binary alpha (0 or 255) and >= 2px transparent safety margin.
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .. import mcp
from ..core.storage import staged
from .anatomy import _create_layered_aseprite

DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
MIRROR_PAIRS_8 = ((1, 7, "SE_SW"), (2, 6, "E_W"), (3, 5, "NE_NW"))
INK = (22, 15, 22, 255)

MOUNT_TYPES = ("warhorse", "mountain_pony", "strider_avian")
GAITS = ("idle", "trot", "gallop", "charge")
STABLE_PROPS = ("hitching_post", "water_trough", "hay_bale", "saddle_rack", "stall_gate")

HORSE_COATS: dict[str, dict] = {
    "bay":         {"dk": (74, 40, 26), "mid": (122, 68, 42), "hi": (166, 98, 60), "mane": (34, 24, 24), "mane_hi": (66, 46, 42), "hoof": (38, 32, 34)},
    "black":       {"dk": (28, 28, 38), "mid": (46, 48, 62),  "hi": (78, 82, 102), "mane": (20, 18, 28), "mane_hi": (52, 50, 68), "hoof": (32, 30, 38)},
    "dapple_gray": {"dk": (102, 106, 118), "mid": (154, 158, 170), "hi": (208, 212, 222), "mane": (68, 70, 82), "mane_hi": (126, 130, 142), "hoof": (54, 52, 60)},
    "chestnut":    {"dk": (88, 38, 22), "mid": (146, 68, 36), "hi": (196, 108, 58), "mane": (98, 44, 22), "mane_hi": (158, 82, 42), "hoof": (46, 36, 32)},
}

AVIAN_PLUMAGE: dict[str, dict] = {
    "ochre_gold":    {"dk": (128, 82, 24), "mid": (198, 142, 44), "hi": (244, 206, 98), "mane": (168, 74, 30), "mane_hi": (236, 148, 56), "leg": (184, 122, 42), "beak": (214, 136, 44)},
    "ash_slate":     {"dk": (62, 68, 84),  "mid": (108, 116, 136),"hi": (168, 178, 198),"mane": (74, 48, 86),  "mane_hi": (142, 92, 156), "leg": (142, 116, 78), "beak": (188, 144, 72)},
    "forest_moss":   {"dk": (38, 66, 36),  "mid": (68, 118, 56),  "hi": (128, 178, 88), "mane": (168, 128, 42), "mane_hi": (228, 192, 86), "leg": (176, 128, 52), "beak": (208, 142, 48)},
    "crimson_crest": {"dk": (98, 28, 30),  "mid": (162, 48, 46),  "hi": (218, 96, 74),  "mane": (196, 154, 54), "mane_hi": (248, 212, 108),"leg": (162, 112, 52), "beak": (204, 136, 48)},
}

# Real species parameters matching Alikhann tools/rig/rig.py & proportions.py
SPECIES_RIDER: dict[str, dict] = {
    "humano":         {"H": 48, "leg": 0.49, "shw": 14, "skin": (214, 172, 138), "skin_hi": (238, 202, 170), "skin_dk": (162, 118, 88),  "tunic": (68, 84, 124),  "tunic_hi": (108, 130, 176), "tunic_dk": (42, 52, 80),  "hair": (96, 58, 38),   "ears": "human"},
    "elfo":           {"H": 51, "leg": 0.52, "shw": 13, "skin": (228, 198, 174), "skin_hi": (248, 226, 206), "skin_dk": (182, 146, 122), "tunic": (58, 104, 68),  "tunic_hi": (98, 154, 104),  "tunic_dk": (36, 66, 42),  "hair": (212, 176, 98), "ears": "elf"},
    "anao":           {"H": 40, "leg": 0.42, "shw": 20, "skin": (198, 148, 114), "skin_hi": (232, 186, 148), "skin_dk": (146, 98, 72),   "tunic": (118, 72, 48),  "tunic_hi": (168, 108, 66),  "tunic_dk": (72, 42, 30),  "hair": (196, 86, 34),  "ears": "dwarf"},
    "dwarf_heroic_m": {"H": 39, "leg": 0.41, "shw": 22, "skin": (196, 144, 110), "skin_hi": (232, 186, 148), "skin_dk": (144, 96, 70),   "tunic": (104, 114, 134),"tunic_hi": (164, 176, 198), "tunic_dk": (58, 66, 82),  "hair": (196, 86, 34),  "ears": "dwarf"},
    "halfling":       {"H": 40, "leg": 0.45, "shw": 12, "skin": (218, 178, 142), "skin_hi": (240, 206, 172), "skin_dk": (172, 128, 96),  "tunic": (122, 108, 62), "tunic_hi": (168, 152, 94),  "tunic_dk": (78, 68, 38),  "hair": (126, 78, 44),  "ears": "halfling"},
    "goblin":         {"H": 40, "leg": 0.45, "shw": 12, "skin": (111, 148, 70),  "skin_hi": (151, 184, 88),  "skin_dk": (70, 104, 58),   "tunic": (94, 62, 46),   "tunic_hi": (136, 94, 68),   "tunic_dk": (58, 36, 28),  "hair": (46, 52, 38),   "ears": "goblin"},
    "isok":           {"H": 48, "leg": 0.48, "shw": 14, "skin": (138, 126, 118), "skin_hi": (176, 164, 154), "skin_dk": (92, 82, 76),    "tunic": (84, 72, 68),   "tunic_hi": (126, 110, 102), "tunic_dk": (52, 44, 42),  "hair": (68, 56, 52),   "ears": "isok"},
    "amurrun":        {"H": 49, "leg": 0.51, "shw": 13, "skin": (213, 132, 63),  "skin_hi": (248, 212, 156), "skin_dk": (152, 84, 42),   "tunic": (138, 58, 48),  "tunic_hi": (188, 92, 74),   "tunic_dk": (88, 34, 30),  "hair": (184, 92, 44),  "ears": "cat"},
    "kobold":         {"H": 42, "leg": 0.45, "shw": 13, "skin": (189, 81, 54),   "skin_hi": (228, 152, 104), "skin_dk": (126, 44, 36),   "tunic": (58, 62, 78),   "tunic_hi": (96, 104, 128),  "tunic_dk": (34, 38, 48),  "hair": (146, 52, 38),  "ears": "kobold"},
}

LEATHER = (104, 64, 40)
LEATHER_HI = (152, 102, 64)
LEATHER_DK = (58, 36, 26)
IRON = (116, 126, 146)
IRON_HI = (182, 194, 214)
IRON_DK = (62, 68, 84)
GOLD = (206, 158, 58)
GOLD_HI = (248, 218, 122)
GOLD_DK = (122, 84, 28)
WOOD = (124, 84, 52)
WOOD_HI = (168, 122, 78)
WOOD_DK = (76, 48, 32)
HAY = (212, 174, 72)
HAY_HI = (244, 214, 114)
HAY_DK = (142, 108, 42)
WATER = (56, 112, 156)
WATER_HI = (124, 188, 224)


def _rgba(rgb: tuple[int, int, int]) -> tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], 255)


def _bin_alpha(im: Image.Image) -> Image.Image:
    im.putalpha(im.getchannel("A").point(lambda v: 255 if v >= 128 else 0))
    return im


def _safe_ell(d: ImageDraw.ImageDraw, cx: float, cy: float, rx: float, ry: float, col: tuple[int, int, int], w: int, h: int) -> None:
    x0 = max(3, int(round(cx - rx)))
    y0 = max(3, int(round(cy - ry)))
    x1 = min(w - 4, int(round(cx + rx)))
    y1 = min(h - 4, int(round(cy + ry)))
    if x1 >= x0 and y1 >= y0:
        d.ellipse([x0, y0, x1, y1], fill=_rgba(col))


def _safe_poly(d: ImageDraw.ImageDraw, pts: list[tuple[float, float]], col: tuple[int, int, int], w: int, h: int) -> None:
    clamped = [(max(3, min(w - 4, int(round(x)))), max(3, min(h - 4, int(round(y))))) for x, y in pts]
    if len(clamped) >= 3:
        d.polygon(clamped, fill=_rgba(col))


def _thick_line(d: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float, rad: float, col: tuple[int, int, int], w: int, h: int) -> None:
    steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 1.4))
    for i in range(steps + 1):
        u = i / steps
        _safe_ell(d, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, rad, rad, col, w, h)


def _outline_layer(layers: list[Image.Image], outline: tuple[int, int, int, int] = INK) -> Image.Image:
    w, h = layers[0].size
    masks = [ly.getchannel("A").load() for ly in layers]
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    op = out.load()

    def _on(xx: int, yy: int) -> bool:
        for m in masks:
            if m[xx, yy] >= 128:
                return True
        return False

    for y in range(2, h - 2):
        for x in range(2, w - 2):
            if _on(x, y):
                continue
            if _on(x - 1, y) or _on(x + 1, y) or _on(x, y - 1) or _on(x, y + 1):
                op[x, y] = outline
    return out


def _gait_phase(gait: str, fi: int, frames: int) -> dict:
    ph = (fi / max(1, frames)) * math.tau
    if gait == "idle":
        return {"bob": round(math.sin(ph) * 0.8), "fl": 0.0, "fr": 0.0, "bl": 0.0, "br": 0.0, "lift_fl": 0.0, "lift_fr": 0.0, "lift_bl": 0.0, "lift_br": 0.0, "neck": math.sin(ph) * 1.2, "tail": math.sin(ph) * 2.5, "lean": 0.0}
    if gait == "trot":
        s = math.sin(ph)
        return {"bob": -abs(round(s * 1.8)), "fl": s * 7.0, "br": s * 7.0, "fr": -s * 7.0, "bl": -s * 7.0,
                "lift_fl": max(0.0, s) * 4.0, "lift_br": max(0.0, s) * 4.0, "lift_fr": max(0.0, -s) * 4.0, "lift_bl": max(0.0, -s) * 4.0,
                "neck": s * 1.5, "tail": math.cos(ph) * 3.5, "lean": 1.0}
    if gait == "charge":
        s = math.sin(ph)
        c = math.cos(ph)
        return {"bob": round(math.sin(ph * 2.0) * 2.2) - 1, "fl": s * 11.5, "fr": math.sin(ph - 0.55) * 11.5,
                "bl": -s * 11.0, "br": -math.sin(ph - 0.55) * 11.0,
                "lift_fl": max(0.0, c) * 6.5, "lift_fr": max(0.0, math.cos(ph - 0.55)) * 6.5,
                "lift_bl": max(0.0, -c) * 6.0, "lift_br": max(0.0, -math.cos(ph - 0.55)) * 6.0,
                "neck": 5.0 + s * 2.0, "tail": 5.0 + c * 3.0, "lean": 4.0}
    # Default: Muybridge 4-beat gallop with brief suspension
    s = math.sin(ph)
    return {"bob": round(math.sin(ph - 0.4) * 2.5) - 1,
            "fl": math.sin(ph) * 10.0, "fr": math.sin(ph - 0.72) * 10.0,
            "bl": math.sin(ph + 2.55) * 10.0, "br": math.sin(ph + 1.85) * 10.0,
            "lift_fl": max(0.0, math.cos(ph)) * 5.8, "lift_fr": max(0.0, math.cos(ph - 0.72)) * 5.8,
            "lift_bl": max(0.0, math.cos(ph + 2.55)) * 5.4, "lift_br": max(0.0, math.cos(ph + 1.85)) * 5.4,
            "neck": 2.5 + s * 2.2, "tail": 3.5 + math.cos(ph) * 3.5, "lean": 2.5}


def _render_equine_cell(
    mount_type: str,
    d: int,
    fi: int,
    frames: int,
    gait: str,
    barding: str,
    coat: str,
    cw: int,
    ch: int,
    feet_y: int,
) -> tuple[Image.Image, Image.Image, dict]:
    """Render (mount_back, mount_front, socket_dict) for warhorse or mountain_pony."""
    pal = HORSE_COATS.get(coat, HORSE_COATS["bay"])
    gp = _gait_phase(gait, fi, frames)
    is_pony = mount_type == "mountain_pony"
    sc = 0.86 if is_pony else 1.0
    bob = int(gp["bob"])
    cx = cw * 0.5
    barrel_y = feet_y - int(29 * sc) + bob
    barrel_rx = int(22 * sc) if d in (2, 6) else (int(17 * sc) if d in (1, 3, 5, 7) else int(11 * sc))
    barrel_ry = int(10 * sc)
    # True 3/4 top-down diagonal depth shift: SE/SW push chest & head DOWN-forward; NE/NW push rump DOWN & head UP-back!
    back_view = d in (3, 4, 5)
    side_view = d in (2, 6)
    front_view = d in (0, 1, 7)
    is_se = d in (1, 7)
    is_ne = d in (3, 5)
    dir_s = 1 if d in (1, 2, 3) else (-1 if d in (5, 6, 7) else 0)

    back = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    front = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    bd = ImageDraw.Draw(back)
    fd = ImageDraw.Draw(front)

    # Barrel diagonal tilt: in SE head end drops +4px (closer to camera), in NE rump drops +4px & neck rises -4px!
    chest_dy = 4 * sc if is_se else (-4 * sc if is_ne else 0)
    rump_dy = -4 * sc if is_se else (4 * sc if is_ne else 0)

    def _horse_leg(draw: ImageDraw.ImageDraw, hx: float, hy: float, stride: float, lift: float, col: tuple[int, int, int], rear: bool, base_y: float = feet_y) -> None:
        knee_x = hx + stride * (0.45 if not rear else -0.35)
        knee_y = hy + (base_y - hy) * 0.50 - lift * 0.45
        hoof_x = hx + stride
        hoof_y = min(feet_y - 2, base_y - 2 - lift)
        _thick_line(draw, hx, hy, knee_x, knee_y, 2.8 * sc, col, cw, ch)
        _thick_line(draw, knee_x, knee_y, hoof_x, hoof_y - 2, 2.0 * sc, col, cw, ch)
        if is_pony:
            # Feathered draft fetlocks
            _safe_ell(draw, hoof_x, hoof_y - 3, 3.0, 2.5, pal["mane_hi"], cw, ch)
        _safe_ell(draw, hoof_x, hoof_y, 2.5 * sc, 2.0 * sc, pal["hoof"], cw, ch)

    # 1. Far legs (behind barrel)
    if side_view:
        _horse_leg(bd, cx - dir_s * 14 * sc, barrel_y + 4, -gp["bl"] * dir_s, gp["lift_bl"], pal["dk"], rear=True)
        _horse_leg(bd, cx + dir_s * 13 * sc, barrel_y + 4, gp["fl"] * dir_s, gp["lift_fl"], pal["dk"], rear=False)
    elif is_se or is_ne:
        _horse_leg(bd, cx - dir_s * 10 * sc, barrel_y + 4 + rump_dy, gp["bl"] * dir_s * 0.6, gp["lift_bl"], pal["dk"], rear=True, base_y=feet_y + rump_dy * 0.55)
        _horse_leg(bd, cx + dir_s * 9 * sc, barrel_y + 4 + chest_dy, gp["fl"] * dir_s * 0.6, gp["lift_fl"], pal["dk"], rear=False, base_y=feet_y + chest_dy * 0.55)
    else:
        _horse_leg(bd, cx - 7 * sc, barrel_y + 4, 0, gp["lift_bl"] * 0.5, pal["dk"], rear=True)
        _horse_leg(bd, cx + 7 * sc, barrel_y + 4, 0, gp["lift_br"] * 0.5, pal["dk"], rear=True)

    # 2. Flowing Tail (foreground over rump in N / NE / NW!)
    tail_x = cx - dir_s * (barrel_rx - 1) if dir_s != 0 else cx
    tail_y = barrel_y - 2 + rump_dy
    td = fd if back_view else bd
    tx_end = tail_x - dir_s * (11 + gp["tail"] * 0.8) if dir_s != 0 else tail_x + gp["tail"] * 0.5
    ty_end = tail_y + 19 * sc - (2 if gait in ("gallop", "charge") else 0) + (3 * sc if back_view else 0)
    _thick_line(td, tail_x, tail_y, (tail_x + tx_end) * 0.5, tail_y + 7 * sc, 2.8 * sc, pal["mane"], cw, ch)
    _thick_line(td, (tail_x + tx_end) * 0.5, tail_y + 7 * sc, tx_end, ty_end, 2.2 * sc, pal["mane_hi"], cw, ch)

    # 3. Muscular Barrel / Withers / Hindquarters (angled in 3/4 diagonals!)
    if is_se or is_ne:
        _thick_line(bd, cx - dir_s * 11 * sc, barrel_y + rump_dy, cx + dir_s * 11 * sc, barrel_y + chest_dy, barrel_ry * 0.92, pal["mid"], cw, ch)
        _safe_ell(bd, cx - dir_s * 10 * sc, barrel_y + rump_dy, 10.0 * sc, 9.2 * sc, pal["mid"], cw, ch)
        _safe_ell(bd, cx + dir_s * 10 * sc, barrel_y + chest_dy, 9.5 * sc, 9.0 * sc, pal["hi" if is_se else "dk"], cw, ch)
    else:
        _safe_ell(bd, cx, barrel_y, barrel_rx, barrel_ry, pal["mid"], cw, ch)
        _safe_ell(bd, cx - 2, barrel_y - 3 * sc, barrel_rx * 0.82, barrel_ry * 0.52, pal["hi"], cw, ch)
        _safe_ell(bd, cx + 1, barrel_y + 5 * sc, barrel_rx * 0.82, barrel_ry * 0.42, pal["dk"], cw, ch)
        if side_view:
            _safe_ell(bd, cx + dir_s * 14 * sc, barrel_y - 1, 9.5 * sc, 9.5 * sc, pal["hi" if dir_s < 0 else "mid"], cw, ch)
            _safe_ell(bd, cx - dir_s * 14 * sc, barrel_y - 1, 9.5 * sc, 9.5 * sc, pal["mid"], cw, ch)

    # 4. Barding / Saddle Blanket
    if barding in ("iron", "leather"):
        b_mid = IRON if barding == "iron" else LEATHER
        b_hi = IRON_HI if barding == "iron" else LEATHER_HI
        _safe_ell(bd, cx, barrel_y + 1, barrel_rx * 0.88, barrel_ry * 0.78, b_mid, cw, ch)
        _safe_ell(bd, cx - 2, barrel_y - 2, barrel_rx * 0.70, barrel_ry * 0.42, b_hi, cw, ch)
        _thick_line(bd, cx - barrel_rx * 0.78, barrel_y + barrel_ry * 0.58 + rump_dy * 0.4, cx + barrel_rx * 0.78, barrel_y + barrel_ry * 0.58 + chest_dy * 0.4, 1.0, GOLD, cw, ch)
    # Contoured Leather Saddle Base
    saddle_x = int(round(cx))
    saddle_y = int(round(barrel_y - 8 * sc))
    _safe_ell(bd, saddle_x, saddle_y + 2, 7.5 * sc, 3.6 * sc, LEATHER_DK, cw, ch)
    _safe_ell(bd, saddle_x, saddle_y + 1, 6.2 * sc, 2.4 * sc, LEATHER_HI, cw, ch)

    # 5. Near legs (always drawn on mount_back below saddle pad)
    if side_view:
        _horse_leg(bd, cx - dir_s * 12 * sc, barrel_y + 5, -gp["br"] * dir_s, gp["lift_br"], pal["mid"], rear=True)
        _horse_leg(bd, cx + dir_s * 14 * sc, barrel_y + 5, gp["fr"] * dir_s, gp["lift_fr"], pal["mid"], rear=False)
    elif is_se or is_ne:
        _horse_leg(bd, cx - dir_s * 7 * sc, barrel_y + 6 + rump_dy, gp["br"] * dir_s * 0.6, gp["lift_br"], pal["mid"], rear=True, base_y=feet_y + rump_dy * 0.55)
        _horse_leg(bd, cx + dir_s * 11 * sc, barrel_y + 6 + chest_dy, gp["fr"] * dir_s * 0.6, gp["lift_fr"], pal["mid"], rear=False, base_y=feet_y + chest_dy * 0.55)
    else:
        _horse_leg(bd, cx - 6 * sc, barrel_y + 6, 0, gp["lift_fl"] * 0.5, pal["mid"], rear=False)
        _horse_leg(bd, cx + 6 * sc, barrel_y + 6, 0, gp["lift_fr"] * 0.5, pal["mid"], rear=False)

    # 6. Arched Neck & Sculpted Equine Head (foreground on S/SE/SW/E/W; receding BEHIND rider on N/NE/NW!)
    hd = fd if (front_view or side_view) else bd
    nk_base_x = cx + dir_s * (15 * sc if side_view else (11 * sc if (is_se or is_ne) else 0))
    nk_base_y = barrel_y - 3 * sc + chest_dy
    nk_drop = gp["neck"]
    if back_view and d == 4:
        head_x, head_y = cx, barrel_y - 23 * sc + nk_drop
    elif front_view and d == 0:
        head_x, head_y = cx, barrel_y - 15 * sc + nk_drop
    elif is_ne:
        # Head recedes higher & tighter away from camera
        head_x = nk_base_x + dir_s * 7 * sc
        head_y = nk_base_y - 18 * sc + nk_drop
    elif is_se:
        # Head advances lower & bolder toward camera
        head_x = nk_base_x + dir_s * 10 * sc
        head_y = nk_base_y - 12 * sc + nk_drop
    else:
        head_x = nk_base_x + dir_s * (11 + (3 if gait == "charge" else 0)) * sc
        head_y = nk_base_y - (17 if gait != "charge" else 11) * sc + nk_drop

    _thick_line(hd, nk_base_x, nk_base_y, head_x - dir_s * 3, head_y + 3, 6.2 * sc, pal["mid"], cw, ch)
    _thick_line(hd, nk_base_x - dir_s * 2, nk_base_y - 2, head_x - dir_s * 5, head_y, 3.0 * sc, pal["hi"], cw, ch)
    # Flowing mane ridge along neck crest
    _thick_line(hd, nk_base_x - dir_s * 4, nk_base_y - 4, head_x - dir_s * 5, head_y - 4, 2.3 * sc, pal["mane"], cw, ch)
    _thick_line(hd, nk_base_x - dir_s * 5, nk_base_y - 3, head_x - dir_s * 6, head_y - 2, 1.3 * sc, pal["mane_hi"], cw, ch)

    # Equine head & muzzle
    if side_view or d in (1, 3, 5, 7):
        muzzle_x = head_x + dir_s * 9 * sc
        muzzle_y = head_y + 5 * sc
        _safe_ell(hd, head_x, head_y, 5.2 * sc, 4.4 * sc, pal["mid"], cw, ch)
        _thick_line(hd, head_x, head_y + 1, muzzle_x, muzzle_y, 3.0 * sc, pal["hi"], cw, ch)
        _safe_ell(hd, muzzle_x, muzzle_y, 2.4 * sc, 2.2 * sc, pal["dk"], cw, ch)
        # Pointed ears
        _safe_poly(hd, [(head_x - dir_s * 2, head_y - 3), (head_x - dir_s * 5, head_y - 9), (head_x + dir_s * 1, head_y - 5)], pal["mid"], cw, ch)
        if not back_view:
            hd.point((int(round(head_x + dir_s * 2)), int(round(head_y - 1))), fill=INK)
        if barding == "iron":
            # Steel chanfron face plate
            _thick_line(hd, head_x + dir_s * 1, head_y - 2, muzzle_x - dir_s * 2, muzzle_y - 1, 1.8 * sc, IRON_HI, cw, ch)
        rein_x, rein_y = int(round(muzzle_x - dir_s * 2)), int(round(muzzle_y + 1))
    else:
        _safe_ell(hd, head_x, head_y, 5.2 * sc, 6.2 * sc, pal["mid"], cw, ch)
        _safe_ell(hd, head_x, head_y + 4 * sc, 3.6 * sc, 3.0 * sc, pal["dk"], cw, ch)
        for s in (-1, 1):
            _safe_poly(hd, [(head_x + s * 3, head_y - 4), (head_x + s * 5, head_y - 10), (head_x + s * 1, head_y - 5)], pal["mid"], cw, ch)
            if d == 0:
                hd.point((int(round(head_x + s * 3)), int(round(head_y))), fill=INK)
        if barding == "iron" and d == 0:
            _thick_line(hd, head_x, head_y - 4, head_x, head_y + 3, 2.0, IRON_HI, cw, ch)
        rein_x, rein_y = int(round(head_x + 3)), int(round(head_y + 5))

    # Front saddle pommel & iron stirrup anchor
    if not back_view:
        _safe_ell(fd, saddle_x, saddle_y + 1, 4.5 * sc, 1.8 * sc, GOLD, cw, ch)
    stirrup_x = int(round(saddle_x + (dir_s * 2 if side_view else 6 * sc)))
    stirrup_y = int(round(barrel_y + 5 * sc))
    if side_view or front_view:
        _thick_line(fd, saddle_x + dir_s * 2, saddle_y + 2, stirrup_x, stirrup_y, 0.9, LEATHER_DK, cw, ch)
        _safe_ell(fd, stirrup_x, stirrup_y, 1.8, 1.4, IRON_HI, cw, ch)

    sockets = {
        "saddle_x": saddle_x,
        "saddle_y": saddle_y,
        "rein_x": rein_x,
        "rein_y": rein_y,
        "stirrup_x": stirrup_x,
        "stirrup_y": stirrup_y,
        "bob_dy": bob,
        "feet_y": feet_y,
    }
    return _bin_alpha(back), _bin_alpha(front), sockets


def _render_avian_cell(
    d: int,
    fi: int,
    frames: int,
    gait: str,
    barding: str,
    coat: str,
    cw: int,
    ch: int,
    feet_y: int,
) -> tuple[Image.Image, Image.Image, dict]:
    """Render PROTOTYPE bipedal avian mount (`strider_avian` — inspired by ratites / Chocobo / Peco-Peco)."""
    pal = AVIAN_PLUMAGE.get(coat, AVIAN_PLUMAGE["ochre_gold"])
    gp = _gait_phase(gait, fi, frames)
    bob = int(gp["bob"])
    cx = cw * 0.5
    body_y = feet_y - 31 + bob
    body_rx = 15 if d in (2, 6) else (13 if d in (1, 3, 5, 7) else 10)
    body_ry = 10
    back_view = d in (3, 4, 5)
    side_view = d in (2, 6)
    front_view = d in (0, 1, 7)
    is_se = d in (1, 7)
    is_ne = d in (3, 5)
    dir_s = 1 if d in (1, 2, 3) else (-1 if d in (5, 6, 7) else 0)
    head_dy = 4 if is_se else (-4 if is_ne else 0)
    tail_dy = -4 if is_se else (4 if is_ne else 0)

    back = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    front = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    bd = ImageDraw.Draw(back)
    fd = ImageDraw.Draw(front)

    def _bird_leg(draw: ImageDraw.ImageDraw, hx: float, hy: float, stride: float, lift: float, shade: tuple[int, int, int]) -> None:
        # Digitigrade reverse-knee hock!
        hock_x = hx - dir_s * 5.0 + stride * 0.35
        hock_y = hy + (feet_y - hy) * 0.46 - lift * 0.55
        foot_x = hx + stride
        foot_y = min(feet_y - 2, feet_y - 2 - lift)
        _thick_line(draw, hx, hy, hock_x, hock_y, 2.8, shade, cw, ch)
        _thick_line(draw, hock_x, hock_y, foot_x, foot_y - 1, 2.0, shade, cw, ch)
        # 3-toed clawed avian foot
        for td in (-4, 0, 4):
            _thick_line(draw, foot_x, foot_y - 1, foot_x + td + (dir_s * 2), foot_y + 1, 1.1, shade, cw, ch)

    # 1. Far avian leg
    _bird_leg(bd, cx - (2 if side_view else 6), body_y + 6, gp["fr"] * dir_s if dir_s else 0, gp["lift_fr"], pal["dk"])

    # 2. Fanned Layered Tail Feathers (foreground over rump in N/NE/NW!)
    tail_x = cx - dir_s * (body_rx - 2) if dir_s else cx
    tail_y = body_y - 2 + tail_dy
    td = fd if back_view else bd
    for k in (-1, 0, 1):
        ang_off = k * 4.5
        tx1 = tail_x - dir_s * (15 + gp["tail"] * 0.5) if dir_s else tail_x + k * 6
        ty1 = tail_y - (4 if back_view else 8) + ang_off
        _thick_line(td, tail_x, tail_y, tx1, ty1, 3.0 - abs(k) * 0.5, pal["mane"] if k != 0 else pal["mane_hi"], cw, ch)

    # 3. Plump Feathered Torso + Folded Wing Tuft
    _safe_ell(bd, cx, body_y, body_rx, body_ry, pal["mid"], cw, ch)
    _safe_ell(bd, cx - 2, body_y - 3, body_rx * 0.80, body_ry * 0.55, pal["hi"], cw, ch)
    _safe_ell(bd, cx + 1, body_y + 5, body_rx * 0.78, body_ry * 0.42, pal["dk"], cw, ch)
    if side_view or is_se or is_ne:
        _safe_ell(bd, cx - dir_s * 3, body_y - 1 + tail_dy * 0.4, 7.5, 4.8, pal["mane"], cw, ch)
        _safe_ell(bd, cx - dir_s * 5, body_y - 2 + tail_dy * 0.4, 5.0, 2.8, pal["hi"], cw, ch)

    # Harness & Leather Saddle
    saddle_x = int(round(cx))
    saddle_y = int(round(body_y - 9))
    _safe_ell(bd, saddle_x, saddle_y + 2, 6.8, 3.4, LEATHER_DK, cw, ch)
    _safe_ell(bd, saddle_x, saddle_y + 1, 5.6, 2.2, LEATHER_HI, cw, ch)
    if barding == "iron":
        _safe_ell(bd, cx + dir_s * (body_rx - 3), body_y + head_dy * 0.4, 4.0, 6.0, IRON, cw, ch)
        _safe_ell(bd, cx + dir_s * (body_rx - 3), body_y - 1 + head_dy * 0.4, 2.5, 3.5, IRON_HI, cw, ch)

    # 4. Near avian leg
    _bird_leg(bd, cx + (2 if side_view else 6), body_y + 6, gp["fl"] * dir_s if dir_s else 0, gp["lift_fl"], pal["leg"])

    # 5. Swept S-Neck, Crest Feathers & Sculpted Hooked Beak (recedes behind rider in N/NE/NW!)
    hd = fd if (front_view or side_view) else bd
    nk_x = cx + dir_s * (body_rx - 4) if dir_s else cx
    nk_y = body_y - 5 + head_dy
    if back_view and d == 4:
        hx, hy = cx, nk_y - 20 + gp["neck"]
    elif is_ne:
        hx = nk_x + dir_s * 6
        hy = nk_y - 18 + gp["neck"]
    elif is_se:
        hx = nk_x + dir_s * 9
        hy = nk_y - 12 + gp["neck"]
    else:
        hx = nk_x + dir_s * (9 + (3 if gait == "charge" else 0)) if dir_s else cx
        hy = nk_y - (18 if gait != "charge" else 11) + gp["neck"]
    _thick_line(hd, nk_x, nk_y, (nk_x + hx) * 0.5 + dir_s * 2, (nk_y + hy) * 0.5, 4.4, pal["mid"], cw, ch)
    _thick_line(hd, (nk_x + hx) * 0.5 + dir_s * 2, (nk_y + hy) * 0.5, hx, hy, 3.8, pal["hi"], cw, ch)
    _safe_ell(hd, hx, hy, 5.0, 4.6, pal["mid"], cw, ch)
    _safe_ell(hd, hx - 1, hy - 1.5, 3.4, 2.8, pal["hi"], cw, ch)
    # Feather crest sweeping backward
    for c_i in range(3):
        cx1 = hx - dir_s * (6 + c_i * 2) if dir_s else hx + (c_i - 1) * 3
        cy1 = hy - 7 - c_i
        _thick_line(hd, hx, hy - 3, cx1, cy1, 1.8, pal["mane_hi"] if c_i == 0 else pal["mane"], cw, ch)
    # Fierce hooked beak + eye
    if side_view or d in (1, 3, 5, 7):
        bx = hx + dir_s * 9
        _safe_poly(hd, [(hx + dir_s * 3, hy - 2), (bx, hy + 1), (hx + dir_s * 4, hy + 4)], pal["beak"], cw, ch)
        if not back_view:
            hd.point((int(round(hx + dir_s * 2)), int(round(hy - 1))), fill=INK)
        rein_x, rein_y = int(round(hx + dir_s * 4)), int(round(hy + 2))
    else:
        _safe_poly(hd, [(hx - 3, hy), (hx, hy + 7), (hx + 3, hy)], pal["beak"], cw, ch)
        if d == 0:
            for s in (-1, 1):
                hd.point((int(round(hx + s * 3)), int(round(hy - 1))), fill=INK)
        rein_x, rein_y = int(round(hx + 3)), int(round(hy + 3))

    stirrup_x = int(round(saddle_x + (dir_s * 2 if side_view else 5)))
    stirrup_y = int(round(body_y + 4))
    if side_view or front_view:
        _thick_line(fd, saddle_x, saddle_y + 2, stirrup_x, stirrup_y, 0.9, LEATHER_DK, cw, ch)
        _safe_ell(fd, stirrup_x, stirrup_y, 1.6, 1.2, GOLD_HI, cw, ch)

    return _bin_alpha(back), _bin_alpha(front), {
        "saddle_x": saddle_x,
        "saddle_y": saddle_y,
        "rein_x": rein_x,
        "rein_y": rein_y,
        "stirrup_x": stirrup_x,
        "stirrup_y": stirrup_y,
        "bob_dy": bob,
        "feet_y": feet_y,
    }


def _render_rider_cell(
    species: str,
    d: int,
    sockets: dict,
    weapon: str,
    cw: int,
    ch: int,
) -> tuple[Image.Image, Image.Image, dict]:
    """Compose pelvis-anchored rider + mounted weapon scaled parametrically to species H & leg length."""
    sp = SPECIES_RIDER.get(species, SPECIES_RIDER["humano"])
    rider = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    wep = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rider)
    wd = ImageDraw.Draw(wep)

    sx, sy = sockets["saddle_x"], sockets["saddle_y"]
    H = sp["H"]
    torso_h = max(10, int(round(H * 0.28)))
    head_r = max(4.2, round(H * 0.115, 1))
    sh_hw = max(5, int(round(sp["shw"] * 0.48)))
    leg_drop = max(7, int(round(H * sp["leg"] * 0.44)))

    back_view = d in (3, 4, 5)
    side_view = d in (2, 6)
    dir_s = 1 if d in (1, 2, 3) else (-1 if d in (5, 6, 7) else 0)

    # 1. Bent Mounted Legs (pelvis locked to saddle -> knee forward -> boot in stirrup!)
    boot_y = min(sockets["feet_y"] - 8, sy + leg_drop)
    if side_view:
        knee_x = sx + dir_s * 6
        knee_y = sy + max(4, leg_drop // 2)
        _thick_line(rd, sx, sy, knee_x, knee_y, 3.0, sp["tunic_dk"], cw, ch)
        _thick_line(rd, knee_x, knee_y, sockets["stirrup_x"], boot_y, 2.4, LEATHER_DK, cw, ch)
        _safe_ell(rd, sockets["stirrup_x"] + dir_s, boot_y, 2.8, 1.8, LEATHER_HI, cw, ch)
    else:
        for s in (-1, 1):
            _thick_line(rd, sx + s * 4, sy, sx + s * 7, sy + max(4, leg_drop // 2), 2.8, sp["tunic_dk"], cw, ch)
            _thick_line(rd, sx + s * 7, sy + max(4, leg_drop // 2), sx + s * 7, boot_y, 2.3, LEATHER_DK, cw, ch)
            _safe_ell(rd, sx + s * 7, boot_y, 2.4, 1.8, LEATHER_HI, cw, ch)

    # 2. Torso anchored on pelvis + shoulder armor / tunic
    ty0 = sy - torso_h
    _safe_ell(rd, sx, sy - torso_h * 0.45, sh_hw if not side_view else max(5, sh_hw * 0.72), torso_h * 0.56, sp["tunic"], cw, ch)
    _safe_ell(rd, sx - 1, sy - torso_h * 0.62, max(3, sh_hw * 0.65), torso_h * 0.34, sp["tunic_hi"], cw, ch)
    # Waist leather belt + gold buckle
    _thick_line(rd, sx - sh_hw + 1, sy - 2, sx + sh_hw - 1, sy - 2, 1.6, LEATHER_DK, cw, ch)
    rd.point((int(sx), int(sy - 2)), fill=_rgba(GOLD_HI))

    # 3. Rein arm reaching naturally to mount's reins
    rein_hand_x = sx + (dir_s * 6 if side_view else -4)
    rein_hand_y = ty0 + torso_h * 0.58
    _thick_line(rd, sx + (-sh_hw if not side_view else 0), ty0 + 3, rein_hand_x, rein_hand_y, 2.2, sp["tunic"], cw, ch)
    _safe_ell(rd, rein_hand_x, rein_hand_y, 1.8, 1.8, sp["skin"], cw, ch)
    # Reins cord linking hand -> bit/bridle!
    if not back_view:
        _thick_line(rd, rein_hand_x, rein_hand_y, sockets["rein_x"], sockets["rein_y"], 0.8, LEATHER_HI, cw, ch)

    # 4. Head + Species Ears / Dwarf Beard / Hair
    hx, hy = sx, int(round(ty0 - head_r * 0.62))
    _safe_ell(rd, hx, hy, head_r, head_r * 1.05, sp["skin"], cw, ch)
    _safe_ell(rd, hx - 1, hy - 1.5, head_r * 0.65, head_r * 0.60, sp["skin_hi"], cw, ch)
    # Hair cap
    _safe_ell(rd, hx, hy - 1.8, head_r + 0.6, head_r * 0.72, sp["hair"], cw, ch)
    if back_view:
        _safe_ell(rd, hx, hy, head_r + 0.5, head_r * 0.95, sp["hair"], cw, ch)
    elif sp["ears"] == "elf":
        for s in (-1, 1):
            _thick_line(rd, hx + s * 4, hy, hx + s * 8, hy - 2, 1.0, sp["skin_hi"], cw, ch)
    elif sp["ears"] == "goblin":
        for s in (-1, 1):
            _thick_line(rd, hx + s * 4, hy, hx + s * 9, hy - 1, 1.2, sp["skin"], cw, ch)
    elif sp["ears"] == "dwarf" and not back_view:
        # Monumental dwarf beard resting over the chest/pommel!
        _safe_ell(rd, hx, hy + 6, 4.8, 5.2, sp["hair"], cw, ch)
        _safe_ell(rd, hx - 1, hy + 5, 2.8, 3.2, sp["tunic_hi"] if False else (238, 128, 56), cw, ch)
    elif sp["ears"] == "kobold" and not back_view:
        for s in (-1, 1):
            _thick_line(rd, hx + s * 3, hy - 3, hx + s * 6, hy - 8, 1.2, (164, 154, 144), cw, ch)
    if not back_view:
        ex_list = [hx + dir_s * 2] if side_view else [hx - 2, hx + 2]
        for ex in ex_list:
            rd.point((int(ex), int(hy)), fill=INK)

    # 5. Mounted Weapon
    whx = sx + (sh_hw + 1 if not side_view else dir_s * 2)
    why = ty0 + torso_h * 0.55
    _safe_ell(rd, whx, why, 1.8, 1.8, sp["skin"], cw, ch)
    if weapon == "lance":
        lx1 = whx + (dir_s * 34 if dir_s else 10)
        ly1 = why - (12 if d in (0, 1, 7) else 18)
        _thick_line(wd, whx - (dir_s * 8 if dir_s else 0), why + 3, lx1, ly1, 1.4, WOOD_HI, cw, ch)
        _safe_ell(wd, whx, why, 3.0, 2.6, GOLD_HI, cw, ch)  # vamplate guard
        _safe_ell(wd, lx1, ly1, 2.2, 1.6, IRON_HI, cw, ch)
    elif weapon == "axe":
        ax = whx + (dir_s * 4 if dir_s else 4)
        _thick_line(wd, whx, why + 6, ax, why - 16, 1.2, WOOD, cw, ch)
        _safe_ell(wd, ax + 3, why - 14, 4.0, 3.4, IRON_HI, cw, ch)
        _safe_ell(wd, ax - 2, why - 14, 2.6, 2.6, IRON, cw, ch)
    elif weapon == "bow":
        bx = whx + (dir_s * 5 if dir_s else 5)
        _thick_line(wd, bx, why - 10, bx + 2, why, 1.2, WOOD_HI, cw, ch)
        _thick_line(wd, bx + 2, why, bx, why + 10, 1.2, WOOD_HI, cw, ch)
        _thick_line(wd, bx, why - 10, bx, why + 10, 0.5, (232, 224, 208), cw, ch)
    elif weapon == "saber":
        _thick_line(wd, whx, why, whx + (dir_s * 18 if dir_s else 12), why - 16, 1.3, IRON_HI, cw, ch)
        _safe_ell(wd, whx, why, 2.2, 1.8, GOLD_HI, cw, ch)

    fit = {
        "species": species,
        "height_px": H,
        "stirrup_drop_px": leg_drop,
        "boot_y": boot_y,
        "pelvis_anchor": [sx, sy],
    }
    return _bin_alpha(rider), _bin_alpha(wep), fit


def _render_stable_prop(prop_type: str, w: int, h: int) -> Image.Image:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if prop_type == "hitching_post":
        d.rectangle([10, 12, 15, 42], fill=_rgba(WOOD))
        d.rectangle([10, 12, 12, 42], fill=_rgba(WOOD_HI))
        d.rectangle([33, 12, 38, 42], fill=_rgba(WOOD))
        d.rectangle([33, 12, 35, 42], fill=_rgba(WOOD_HI))
        d.rectangle([8, 16, 40, 21], fill=_rgba(WOOD_HI))
        d.rectangle([8, 19, 40, 21], fill=_rgba(WOOD_DK))
        # Iron tie rings & hanging lead rope
        for rx in (18, 30):
            d.ellipse([rx - 2, 21, rx + 2, 25], outline=_rgba(IRON_HI))
        _thick_line(d, 18, 25, 22, 36, 0.8, HAY, w, h)
    elif prop_type == "water_trough":
        d.rectangle([6, 20, 41, 38], fill=_rgba(WOOD))
        d.rectangle([6, 20, 41, 24], fill=_rgba(WOOD_HI))
        d.rectangle([8, 23, 39, 31], fill=_rgba(WATER))
        d.line([(10, 26), (24, 26)], fill=_rgba(WATER_HI))
        d.line([(20, 29), (35, 29)], fill=_rgba(WATER_HI))
        # Iron bands
        for bx in (12, 35):
            d.rectangle([bx, 20, bx + 2, 38], fill=_rgba(IRON_DK))
            d.point((bx + 1, 24), fill=_rgba(IRON_HI))
    elif prop_type == "hay_bale":
        d.rounded_rectangle([8, 18, 39, 38], radius=4, fill=_rgba(HAY))
        d.rectangle([10, 18, 36, 24], fill=_rgba(HAY_HI))
        d.rectangle([10, 32, 38, 38], fill=_rgba(HAY_DK))
        for gx in range(12, 38, 4):
            d.line([(gx, 20), (gx + 2, 35)], fill=_rgba(HAY_DK))
        # Twine tie bands
        for tx in (16, 31):
            d.rectangle([tx, 18, tx + 1, 38], fill=_rgba(LEATHER_DK))
    elif prop_type == "saddle_rack":
        d.line([(12, 41), (24, 18)], fill=_rgba(WOOD_DK), width=3)
        d.line([(36, 41), (24, 18)], fill=_rgba(WOOD_DK), width=3)
        d.rectangle([10, 18, 38, 22], fill=_rgba(WOOD_HI))
        # Draped contoured leather saddle
        _safe_ell(d, 24, 20, 10, 6, LEATHER, w, h)
        _safe_ell(d, 23, 18, 8, 3, LEATHER_HI, w, h)
        _thick_line(d, 19, 24, 19, 32, 0.9, LEATHER_DK, w, h)
        d.ellipse([17, 31, 21, 35], outline=_rgba(IRON_HI))
    elif prop_type == "stall_gate":
        d.rectangle([8, 10, 40, 40], fill=_rgba(WOOD))
        for yy in (14, 22, 30):
            d.line([(8, yy), (40, yy)], fill=_rgba(WOOD_DK), width=2)
        d.rectangle([8, 10, 12, 40], fill=_rgba(WOOD_HI))
        # Iron strap hinges + latch
        d.rectangle([8, 16, 22, 19], fill=_rgba(IRON))
        d.rectangle([8, 32, 22, 35], fill=_rgba(IRON))
        d.rectangle([33, 24, 38, 28], fill=_rgba(GOLD_HI))
    else:
        raise ValueError(f"Unknown prop_type '{prop_type}'. Choices: {STABLE_PROPS}")
    out = _outline_layer([im])
    comp = Image.alpha_composite(out, im)
    return _bin_alpha(comp)


def _audit_sheet(sheet: Image.Image, cw: int, ch: int, directions: int, frames: int, feet_y: int, max_colors: int) -> dict:
    half_alpha = 0
    edge_bleed = 0
    empty_cells = 0
    colors: set[tuple[int, int, int]] = set()
    feet_ys: list[int] = []

    for d in range(directions):
        for f in range(frames):
            cell = sheet.crop((f * cw, d * ch, (f + 1) * cw, (d + 1) * ch))
            px = cell.load()
            has_any = False
            max_y = -1
            for y in range(ch):
                for x in range(cw):
                    r, g, b, a = px[x, y]
                    if 0 < a < 255:
                        half_alpha += 1
                    if a >= 128:
                        has_any = True
                        colors.add((r, g, b))
                        if y > max_y:
                            max_y = y
                        if x < 2 or y < 2 or x >= cw - 2 or y >= ch - 2:
                            edge_bleed += 1
            if not has_any:
                empty_cells += 1
            else:
                feet_ys.append(max_y)

    drift = (max(feet_ys) - min(feet_ys)) if feet_ys else 0
    sym_scores: dict[str, float] = {}
    diag_se_ne_delta = 0.0
    if directions == 8:
        for ia, ib, lbl in MIRROR_PAIRS_8:
            ca = sheet.crop((0, ia * ch, cw, (ia + 1) * ch)).getchannel("A").tobytes()
            cb = ImageOps.mirror(sheet.crop((0, ib * ch, cw, (ib + 1) * ch))).getchannel("A").tobytes()
            inter = sum(1 for a, b in zip(ca, cb) if a >= 128 and b >= 128)
            union = sum(1 for a, b in zip(ca, cb) if a >= 128 or b >= 128)
            sym_scores[lbl] = round(inter / union, 4) if union else 1.0
        # Enforce real 3D distinction between SE (3/4 front) and NE (3/4 rear)
        c_se = sheet.crop((0, 1 * ch, cw, 2 * ch)).getchannel("A").tobytes()
        c_ne = sheet.crop((0, 3 * ch, cw, 4 * ch)).getchannel("A").tobytes()
        inter_sn = sum(1 for a, b in zip(c_se, c_ne) if a >= 128 and b >= 128)
        union_sn = sum(1 for a, b in zip(c_se, c_ne) if a >= 128 or b >= 128)
        diag_se_ne_delta = round(1.0 - (inter_sn / union_sn if union_sn else 1.0), 4)

    issues: list[str] = []
    if half_alpha > 0:
        issues.append(f"half_alpha:{half_alpha}")
    if edge_bleed > 0:
        issues.append(f"edge_bleed:{edge_bleed}")
    if empty_cells > 0:
        issues.append(f"empty_cells:{empty_cells}")
    if len(colors) > max_colors:
        issues.append(f"palette_bloat:{len(colors)}>{max_colors}")
    if drift > 14:
        issues.append(f"feet_drift:{drift}>14")
    if directions == 8:
        if diag_se_ne_delta < 0.10:
            issues.append(f"flat_diagonals_se_ne:{diag_se_ne_delta}<0.10")
        for lbl, sc in sym_scores.items():
            if sc < 0.72:
                issues.append(f"asymmetric_{lbl}:{sc}<0.72")

    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "metrics": {
            "unique_colors": len(colors),
            "half_alpha_total": half_alpha,
            "edge_bleed_pixels": edge_bleed,
            "empty_cells": empty_cells,
            "feet_drift_px": drift,
            "diag_se_ne_delta": diag_se_ne_delta,
            "mirror_iou": sym_scores,
        },
    }


def _build_mount(mount_type: str, gait: str, barding: str, coat: str, cw: int, ch: int, directions: int, frames: int, feet_y: int = 84):
    back_sheet = Image.new("RGBA", (cw * frames, ch * directions), (0, 0, 0, 0))
    front_sheet = Image.new("RGBA", (cw * frames, ch * directions), (0, 0, 0, 0))
    comp_sheet = Image.new("RGBA", (cw * frames, ch * directions), (0, 0, 0, 0))
    sockets_grid: list[list[dict]] = []
    for d in range(min(5, directions)):
        row = []
        for f in range(frames):
            if mount_type == "strider_avian":
                bm, fm, sk = _render_avian_cell(d, f, frames, gait, barding, coat, cw, ch, feet_y)
            else:
                bm, fm, sk = _render_equine_cell(mount_type, d, f, frames, gait, barding, coat, cw, ch, feet_y)
            out_l = _outline_layer([bm, fm])
            bm_c = Image.alpha_composite(out_l, bm)
            back_sheet.alpha_composite(bm_c, (f * cw, d * ch))
            front_sheet.alpha_composite(fm, (f * cw, d * ch))
            comp = Image.alpha_composite(bm_c, fm)
            comp_sheet.alpha_composite(_bin_alpha(comp), (f * cw, d * ch))
            row.append(sk)
        sockets_grid.append(row)
    # Mirror NE(3), E(2), SE(1) into NW(5), W(6), SW(7) identically with exact socket coordinates!
    for dst_d, src_d in ((5, 3), (6, 2), (7, 1)):
        if dst_d >= directions:
            break
        row = []
        for f in range(frames):
            mb = ImageOps.mirror(back_sheet.crop((f * cw, src_d * ch, (f + 1) * cw, (src_d + 1) * ch)))
            mf = ImageOps.mirror(front_sheet.crop((f * cw, src_d * ch, (f + 1) * cw, (src_d + 1) * ch)))
            mc = ImageOps.mirror(comp_sheet.crop((f * cw, src_d * ch, (f + 1) * cw, (src_d + 1) * ch)))
            back_sheet.alpha_composite(mb, (f * cw, dst_d * ch))
            front_sheet.alpha_composite(mf, (f * cw, dst_d * ch))
            comp_sheet.alpha_composite(mc, (f * cw, dst_d * ch))
            sk = dict(sockets_grid[src_d][f])
            for k in ("saddle_x", "rein_x", "stirrup_x"):
                sk[k] = (cw - 1) - int(sk[k])
            row.append(sk)
        sockets_grid.append(row)
    return back_sheet, front_sheet, comp_sheet, sockets_grid


@mcp.tool()
async def generate_mount_rig_sheet(
    filename: str,
    mount_type: str = "warhorse",
    gait: str = "gallop",
    barding: str = "iron",
    coat: str = "bay",
    cell_width: int = 112,
    cell_height: int = 96,
    directions: int = 8,
    frames: int = 6,
    overwrite: bool = False,
) -> str:
    """Generate an 8-direction multi-frame mount sheet (.png or 3-layer .aseprite) + saddle/rein/stirrup sockets."""
    if mount_type not in MOUNT_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown mount_type '{mount_type}'. Choices: {MOUNT_TYPES}"})
    if gait not in GAITS:
        return json.dumps({"ok": False, "error": f"Unknown gait '{gait}'. Choices: {GAITS}"})

    bm, fm, comp, sockets = _build_mount(mount_type, gait, barding, coat, cell_width, cell_height, directions, frames)
    out = Path(filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            pb, pf = [], []
            for f in range(frames):
                p1, p2 = tdir / f"b_{f}.png", tdir / f"f_{f}.png"
                bm.crop((f * cell_width, 0, (f + 1) * cell_width, cell_height)).save(p1)
                fm.crop((f * cell_width, 0, (f + 1) * cell_width, cell_height)).save(p2)
                pb.append(p1); pf.append(p2)
            _create_layered_aseprite(str(out), [("mount_back", pb, 255), ("mount_front", pf, 255)], cell_width, cell_height, frames, [(gait, 1, frames)], None, overwrite)
    else:
        with staged(out, overwrite) as tmp_out:
            comp.save(tmp_out, "PNG")

    aud = _audit_sheet(comp, cell_width, cell_height, directions, frames, 84, max_colors=48)
    return json.dumps({
        "ok": True,
        "output": str(out),
        "mount_type": mount_type,
        "gait": gait,
        "barding": barding,
        "coat": coat,
        "cell_size": [cell_width, cell_height],
        "directions": directions,
        "frames": frames,
        "sockets": sockets,
        "audit": aud,
    })


@mcp.tool()
async def compose_mounted_rider(
    output_filename: str,
    mount_type: str = "warhorse",
    species: str = "humano",
    gait: str = "gallop",
    barding: str = "iron",
    coat: str = "bay",
    weapon: str = "lance",
    cell_width: int = 112,
    cell_height: int = 96,
    directions: int = 8,
    frames: int = 6,
    overwrite: bool = False,
) -> str:
    """Compose any species pelvis-anchored onto any mount with 3-layer occlusion & mounted weapon."""
    if mount_type not in MOUNT_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown mount_type '{mount_type}'"})
    bm_sheet, fm_sheet, _c, sockets = _build_mount(mount_type, gait, barding, coat, cell_width, cell_height, directions, frames)
    comp_sheet = Image.new("RGBA", (cell_width * frames, cell_height * directions), (0, 0, 0, 0))
    rd_sheet = Image.new("RGBA", (cell_width * frames, cell_height * directions), (0, 0, 0, 0))
    wp_sheet = Image.new("RGBA", (cell_width * frames, cell_height * directions), (0, 0, 0, 0))
    fit_sample = {}

    for d in range(directions):
        for f in range(frames):
            sk = sockets[d][f]
            rd_c, wp_c, fit = _render_rider_cell(species, d, sk, weapon, cell_width, cell_height)
            if d == 2 and f == 0:
                fit_sample = fit
            bm_c = bm_sheet.crop((f * cell_width, d * cell_height, (f + 1) * cell_width, (d + 1) * cell_height))
            fm_c = fm_sheet.crop((f * cell_width, d * cell_height, (f + 1) * cell_width, (d + 1) * cell_height))
            out_l = _outline_layer([bm_c, rd_c, fm_c, wp_c])
            merged = Image.alpha_composite(out_l, bm_c)
            merged = Image.alpha_composite(merged, rd_c)
            merged = Image.alpha_composite(merged, fm_c)
            merged = Image.alpha_composite(merged, wp_c)
            merged = _bin_alpha(merged)
            rd_sheet.alpha_composite(rd_c, (f * cell_width, d * cell_height))
            wp_sheet.alpha_composite(wp_c, (f * cell_width, d * cell_height))
            comp_sheet.alpha_composite(merged, (f * cell_width, d * cell_height))

    out = Path(output_filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            pb, pr, pf, pw = [], [], [], []
            for f in range(frames):
                p1, p2, p3, p4 = tdir / f"b_{f}.png", tdir / f"r_{f}.png", tdir / f"f_{f}.png", tdir / f"w_{f}.png"
                bm_sheet.crop((f * cell_width, 0, (f + 1) * cell_width, cell_height)).save(p1)
                rd_sheet.crop((f * cell_width, 0, (f + 1) * cell_width, cell_height)).save(p2)
                fm_sheet.crop((f * cell_width, 0, (f + 1) * cell_width, cell_height)).save(p3)
                wp_sheet.crop((f * cell_width, 0, (f + 1) * cell_width, cell_height)).save(p4)
                pb.append(p1); pr.append(p2); pf.append(p3); pw.append(p4)
            _create_layered_aseprite(
                str(out),
                [("mount_back", pb, 255), ("rider_mounted", pr, 255), ("mount_front", pf, 255), ("mounted_weapon", pw, 255)],
                cell_width, cell_height, frames, [(gait, 1, frames)], None, overwrite,
            )
    else:
        with staged(out, overwrite) as tmp_out:
            comp_sheet.save(tmp_out, "PNG")

    aud = _audit_sheet(comp_sheet, cell_width, cell_height, directions, frames, 84, max_colors=64)
    return json.dumps({
        "ok": True,
        "output": str(out),
        "mount_type": mount_type,
        "species": species,
        "gait": gait,
        "weapon": weapon,
        "fit_report": fit_sample,
        "audit": aud,
    })


@mcp.tool()
async def audit_mounted_sprite(
    filename: str,
    cell_width: int = 112,
    cell_height: int = 96,
    directions: int = 8,
    frames: int = 1,
    feet_y: int = 84,
    max_colors: int = 48,
) -> str:
    """Audit a mounted sprite sheet for binary alpha, safe border margin, feet drift, symmetry, and color budget."""
    p = Path(filename)
    if not p.is_file():
        return json.dumps({"valid": False, "issues": [f"File not found: {filename}"], "metrics": {}})
    with Image.open(p) as raw:
        im = raw.convert("RGBA")
    exp_w, exp_h = cell_width * frames, cell_height * directions
    if im.size != (exp_w, exp_h):
        return json.dumps({"valid": False, "issues": [f"size_mismatch:{im.width}x{im.height}!={exp_w}x{exp_h}"], "metrics": {}})
    return json.dumps(_audit_sheet(im, cell_width, cell_height, directions, frames, feet_y, max_colors))


@mcp.tool()
async def generate_stable_prop(
    filename: str,
    prop_type: str = "hitching_post",
    width: int = 48,
    height: int = 48,
    overwrite: bool = False,
) -> str:
    """Generate a medieval stable prop (hitching_post, water_trough, hay_bale, saddle_rack, stall_gate)."""
    if prop_type not in STABLE_PROPS:
        return json.dumps({"ok": False, "error": f"Unknown prop_type '{prop_type}'. Choices: {STABLE_PROPS}"})
    im = _render_stable_prop(prop_type, max(32, int(width)), max(32, int(height)))
    out = Path(filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "prop.png"
            im.save(p)
            _create_layered_aseprite(str(out), [(prop_type, [p], 255)], im.width, im.height, 1, [(prop_type, 1, 1)], None, overwrite)
    else:
        with staged(out, overwrite) as tmp_out:
            im.save(tmp_out, "PNG")
    colors = {(r, g, b) for r, g, b, a in (im.tobytes()[i:i+4] for i in range(0, len(im.tobytes()), 4)) if a >= 128}
    return json.dumps({
        "ok": True,
        "output": str(out),
        "prop_type": prop_type,
        "size": [im.width, im.height],
        "unique_colors": len(colors),
    })
