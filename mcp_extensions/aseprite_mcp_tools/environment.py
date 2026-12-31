"""Alikhann Environment, Flora, Crops, Produce Icons & Enterable Mountains for aseprite-mcp.

Authors crisp top-down 3/4 dark-fantasy pixel art using Alikhann's official 6-step
palettes from `art_src/aseprite/lib.lua`:
  - 7 tree types (apple_tree, pear_tree, fig_tree, ancient_oak, willow, snow_pine, autumn_oak)
    with full/harvested orchard variants.
  - 8 crop & harvest prop types (wheat_plot, pumpkin_patch, cabbage_patch, carrot_patch,
    vineyard_trellis, corn_field, fruit_basket, veg_crate) across growth stages.
  - 15 produce icons (28x28) matching `icones.lua` visual weight and ink outline.
  - 5 mountain & cliff structures (cavern_mountain, mine_mountain, taltaria_cavern,
    granite_peak, cliff_outcrop) including multi-box walkable cave-mouth entrances.
  - Strictly binary alpha (0 or 255), zero 8-neighbor orphan pixels, #131019 ink
    outline, <= 36 colors on objects (<= 16 on icons), and zero stray mana cyan.
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .. import mcp
from ..core.storage import staged
from .anatomy import _create_layered_aseprite
from .reference import rgb

INK_HEX = "#131019"

PAL: dict[str, list[str]] = {
    "madeira": ["#1f171c", "#3a2829", "#563a30", "#74513a", "#94704c", "#b89164"],
    "tabua": ["#221a20", "#3a2c2f", "#4f3c3a", "#665046", "#7f6755", "#9c8468"],
    "pedra": ["#1b1c27", "#323642", "#4c5160", "#6c7282", "#9095a4", "#b9bdc8"],
    "basalt": ["#14131c", "#232330", "#363849", "#4e5166", "#6c718a", "#9297b0"],
    "ferro": ["#15171f", "#272b36", "#3c4350", "#59626f", "#828c99", "#b7c0c8"],
    "barro": ["#2a1716", "#4c2822", "#71402f", "#975a3e", "#b97a54", "#d8a276"],
    "folha": ["#101a1b", "#1a2c28", "#274133", "#3a5a3d", "#587649", "#80965a"],
    "pinho": ["#0e161c", "#152528", "#1f3835", "#2f5043", "#4a6c52", "#6f8c66"],
    "palha": ["#3a2a1e", "#614629", "#8a6a36", "#b18f4a", "#d0b264", "#e9d38c"],
    "sangue": ["#240d16", "#47141f", "#6d1f2a", "#923036", "#b54c47", "#d57862"],
    "linho": ["#3d3a45", "#605b64", "#867f82", "#aaa29c", "#cac2b5", "#e6dfce"],
    "fogo": ["#7a2314", "#b8401c", "#e56a24", "#f79a3a", "#ffcb63", "#fff0b0"],
    "terra": ["#1c1619", "#2b2222", "#3a2e2a", "#4a3b33", "#5d4b3e", "#74604d"],
    "osso": ["#3c343a", "#665a58", "#8f8272", "#b5a88f", "#d3c8ab", "#ece4cb"],
    # Warm orchard & produce ramps (zero mana cyan)
    "apple_red": ["#3b0e18", "#6d1924", "#a8292c", "#d64538", "#f07a5c", "#ffd0b0"],
    "pear_gold": ["#3c3018", "#685622", "#9a8230", "#c8b246", "#e4d26a", "#f8efb2"],
    "grape_purple": ["#1c1028", "#341e4a", "#563478", "#7a4ca2", "#a272cc", "#d4b0f0"],
    "carrot_orange": ["#4a1e12", "#843618", "#c2581e", "#e87c2a", "#f8a84e", "#ffda9e"],
    "autumn": ["#321818", "#5a261e", "#8c3c22", "#ba5c2a", "#dc8838", "#f2ba62"],
    # Cool mountain snow kept strictly blue-biased (never triggers cyan check)
    "snow_ice": ["#647494", "#8fa2c2", "#b6c6de", "#d4e0f0", "#e6eef8", "#f6f9fd"],
}

TREE_TYPES = ("apple_tree", "pear_tree", "fig_tree", "ancient_oak", "willow", "snow_pine", "autumn_oak")
CROP_TYPES = ("wheat_plot", "pumpkin_patch", "cabbage_patch", "carrot_patch", "vineyard_trellis", "corn_field", "fruit_basket", "veg_crate")
CROP_STAGES = ("sprout", "growing", "ripe", "harvested")
PRODUCE_ITEMS = (
    "apple", "pear", "grapes", "wild_berries", "fig",
    "pumpkin", "carrot", "cabbage", "turnip", "leek",
    "onion", "porcini", "wheat_sheaf", "corn_cob", "harvest_basket",
)
MOUNTAIN_TYPES = ("cavern_mountain", "mine_mountain", "taltaria_cavern", "granite_peak", "cliff_outcrop")
LANDMARK_TYPES = ("zarvia_blossom_tree", "dwarf_forge", "harvest_market_stall", "ruin_mountain_portal")


def _rgba(hx: str) -> tuple[int, int, int, int]:
    r, g, b = rgb(hx)
    return (r, g, b, 255)


INK = _rgba(INK_HEX)


def _ramp(name: str) -> list[tuple[int, int, int, int]]:
    return [_rgba(c) for c in PAL[name]]


def _tone(rmp: list[tuple[int, int, int, int]], v: float) -> tuple[int, int, int, int]:
    idx = max(0, min(len(rmp) - 1, int(round(v)) - 1))
    return rmp[idx]


def _hash(x: int, y: int, s: int = 0) -> float:
    n = (int(x) * 374761393 + int(y) * 668265263 + int(s) * 974634777) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65536.0


def _noise(x: float, y: float, s: int = 0) -> float:
    ix, iy = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - ix, y - iy
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash(ix, iy, s) + (_hash(ix + 1, iy, s) - _hash(ix, iy, s)) * fx
    b = _hash(ix, iy + 1, s) + (_hash(ix + 1, iy + 1, s) - _hash(ix, iy + 1, s)) * fx
    return a + (b - a) * fy


def _binarize_alpha(im: Image.Image) -> Image.Image:
    a = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    im.putalpha(a)
    return im


def _apply_ink(im: Image.Image, col: tuple[int, int, int, int] = INK) -> Image.Image:
    w, h = im.size
    out = im.copy()
    src = im.load()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] >= 128:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] >= 128:
                    dst[x, y] = col
                    break
    return out


def _remove_orphan_pixels(im: Image.Image) -> Image.Image:
    """Remove any opaque pixel with 0 opaque neighbors in its 8-neighborhood (matches arte_confere.py)."""
    w, h = im.size
    out = im.copy()
    px = out.load()
    kill: list[tuple[int, int]] = []
    for y in range(h):
        for x in range(w):
            if px[x, y][3] < 128:
                continue
            has_nb = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] >= 128:
                        has_nb = True
                        break
                if has_nb:
                    break
            if not has_nb:
                kill.append((x, y))
    for x, y in kill:
        px[x, y] = (0, 0, 0, 0)
    return out


def _count_cyan_pixels(im: Image.Image) -> int:
    """Exact mirror of tools/arte_confere.py stray-cyan detector."""
    w, h = im.size
    px = im.load()
    cnt = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            mx, mn = max(r, g, b), min(r, g, b)
            if mx > 90 and (mx - mn) > mx * 0.3 and g > r * 1.3 and b > r * 1.3 and abs(g - b) < mx * 0.22:
                cnt += 1
    return cnt


def _count_orphans(im: Image.Image) -> int:
    w, h = im.size
    px = im.load()
    orphans = 0
    for y in range(h):
        for x in range(w):
            if px[x, y][3] < 128:
                continue
            nb = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] >= 128:
                        nb += 1
            if nb == 0:
                orphans += 1
    return orphans


def _quantize_to_budget(im: Image.Image, max_colors: int) -> Image.Image:
    """Reduce unique opaque RGB colors deterministically if needed (never introduces half-alpha)."""
    w, h = im.size
    px = im.load()
    cols: dict[tuple[int, int, int], int] = {}
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 128:
                rgb_k = (r, g, b)
                cols[rgb_k] = cols.get(rgb_k, 0) + 1
    if len(cols) <= max_colors:
        return im
    keep = [c for c, _ in sorted(cols.items(), key=lambda kv: -kv[1])[:max_colors]]
    out = im.copy()
    op = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = op[x, y]
            if a < 128:
                op[x, y] = (0, 0, 0, 0)
            elif (r, g, b) not in keep:
                best = min(keep, key=lambda c: (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2)
                op[x, y] = (*best, 255)
    return out


def _draw_ell_shaded(px, w: int, h: int, cx: float, cy: float, rx: float, ry: float, rmp: list[tuple[int, int, int, int]], s: int, bias: float = 0.0, jag: float = 0.25) -> None:
    for y in range(max(1, int(math.floor(cy - ry))), min(h - 1, int(math.ceil(cy + ry)) + 1)):
        for x in range(max(1, int(math.floor(cx - rx))), min(w - 1, int(math.ceil(cx + rx)) + 1)):
            u = (x - cx) / max(0.5, rx)
            v = (y - cy) / max(0.5, ry)
            d = u * u + v * v
            if d > 0.78 + _hash(x // 2, y // 2, s) * jag:
                continue
            z = math.sqrt(max(0.0, 1.0 - min(1.0, d)))
            t = 2.6 + (-u * 0.55 - v * 0.75 + z * 0.42) * 1.7 + bias
            g = _hash((x + ((y // 2) % 2) * 2) // 3, y // 2, s + 3)
            px[x, y] = _tone(rmp, t + (0.85 if g > 0.72 else (-0.85 if g < 0.28 else 0.0)))


def _draw_trunk(px, w: int, h: int, cx: float, y0: int, y1: int, r0: float, r1: float, s: int, rmp: list[tuple[int, int, int, int]]) -> None:
    span = max(1, y1 - y0)
    for y in range(max(1, y0), min(h - 1, y1 + 1)):
        k = (y - y0) / span
        flare = (k - 0.76) * 24.0 if k > 0.76 else 0.0
        r = r0 + (r1 - r0) * k + flare
        for x in range(max(1, int(math.ceil(cx - r))), min(w - 1, int(math.floor(cx + r)) + 1)):
            u = (x - cx) / max(0.5, r)
            bark = -1.0 if _hash(x + (y // 6), y // 4, s) > 0.66 else (0.7 if _hash(x, y // 3, s + 2) > 0.88 else 0.0)
            px[x, y] = _tone(rmp, 3.2 - u * 1.55 + bark)


def _save_env_output(
    out: Path,
    layer_specs: list[tuple[str, Image.Image, int]],
    merged: Image.Image,
    w: int,
    h: int,
    tag_name: str,
    overwrite: bool,
) -> None:
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            ase_layers: list[tuple[str, list[Path], int]] = []
            for lname, lim, opac in layer_specs:
                fp = tdir / f"{lname}.png"
                lim.save(fp)
                ase_layers.append((lname, [fp], opac))
            _create_layered_aseprite(str(out), ase_layers, w, h, 1, [(tag_name, 1, 1)], None, overwrite)
    else:
        with staged(out, overwrite) as tmp_out:
            merged.save(tmp_out, "PNG")


def _render_tree(tree_type: str, w: int, h: int, variant: str, seed: int) -> tuple[list[tuple[str, Image.Image, int]], Image.Image, list[int]]:
    trunk = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    back = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    front = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    det = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tp, bp, fp, dp = trunk.load(), back.load(), front.load(), det.load()
    td, bd, fd, dd = ImageDraw.Draw(trunk), ImageDraw.Draw(back), ImageDraw.Draw(front), ImageDraw.Draw(det)

    wood = _ramp("tabua")
    fol = _ramp("folha")
    pin = _ramp("pinho")
    aut = _ramp("autumn")
    snow = _ramp("snow_ice")
    cx = w * 0.5

    if tree_type == "snow_pine":
        _draw_trunk(tp, w, h, cx, h - 28, h - 3, max(3.5, w * 0.06), max(6.0, w * 0.09), seed, wood)
        tiers = max(5, h // 16)
        for i in range(tiers, -1, -1):
            k = i / tiers
            y0 = int(6 + k * (h - 44))
            half = 6.0 + (w * 0.44 - 6.0) * (k ** 0.85)
            th = int(13 + 9 * k)
            tgt = bp if i % 2 == 0 else fp
            for y in range(th + 1):
                r = half * ((y / max(1, th)) ** 0.82)
                for x in range(-int(r), int(r) + 1):
                    px_x, px_y = int(round(cx + x)), int(round(y0 + y + abs(x / max(1.0, r)) * 3.0))
                    if 1 <= px_x < w - 1 and 1 <= px_y < h - 1:
                        jag = _hash(x // 2, i, seed) * 4.5
                        if y <= th - jag * (abs(x) / (r + 0.1)):
                            u = x / (r + 0.1)
                            v = 3.4 - u * 1.1 - (y / max(1, th)) * 1.6 + (_hash(x, (y + i * 7) // 2, seed + 2) - 0.5) * 1.3
                            tgt[px_x, px_y] = _tone(pin, v)
                            # Snow cap along top slopes of each tier (strictly non-cyan snow_ice ramp)
                            if y < max(3, int(th * 0.34)) and (_hash(px_x // 2, i, seed + 9) > 0.25 or y <= 2):
                                sv = 5.4 - u * 0.9 - (y / max(1, th)) * 1.6
                                dp[px_x, px_y] = _tone(snow, sv)
        box = [14, 10]
    elif tree_type == "willow":
        _draw_trunk(tp, w, h, cx, int(h * 0.44), h - 3, 6.0, 10.5, seed, wood)
        td.line([(cx, h * 0.58), (cx - 18, h * 0.38)], fill=wood[2], width=4)
        td.line([(cx, h * 0.56), (cx + 18, h * 0.36)], fill=wood[1], width=4)
        back_lobes = [(cx, h * 0.34, w * 0.38, h * 0.18, -1.0), (cx - 22, h * 0.38, w * 0.22, h * 0.15, -0.7), (cx + 22, h * 0.38, w * 0.22, h * 0.15, -0.9)]
        front_lobes = [(cx - 14, h * 0.25, w * 0.24, h * 0.15, 0.2), (cx + 15, h * 0.26, w * 0.23, h * 0.14, 0.0), (cx, h * 0.17, w * 0.24, h * 0.14, 0.7)]
        for n, q in enumerate(back_lobes):
            _draw_ell_shaded(bp, w, h, q[0], q[1], q[2], q[3], pin, seed + n, q[4])
        for n, q in enumerate(front_lobes):
            _draw_ell_shaded(fp, w, h, q[0], q[1], q[2], q[3], fol, seed + 10 + n, q[4])
        # Sweeping weeping frond curtains
        for i in range(18):
            fx = int(cx - w * 0.36 + i * (w * 0.72 / 17.0))
            fy0 = int(h * (0.28 + 0.12 * abs((fx - cx) / (w * 0.4))))
            flen = int(h * (0.34 + 0.22 * _hash(i, 3, seed)))
            for j in range(flen):
                sx = fx + int(round(math.sin(j * 0.18 + i) * 1.4))
                sy = fy0 + j
                if 2 <= sx < w - 2 and 2 <= sy < h - 5:
                    col = _tone(fol if i % 2 == 0 else pin, 4.6 - (j / max(1, flen)) * 1.9)
                    dp[sx, sy] = col
                    if j < flen * 0.7:
                        dp[sx + 1, sy] = _tone(pin, 2.8 - (j / max(1, flen)) * 1.2)
        box = [26, 12]
    else:
        is_oak = tree_type == "ancient_oak"
        is_aut = tree_type == "autumn_oak"
        rmp = aut if is_aut else (pin if tree_type == "fig_tree" else fol)
        r0 = 9.0 if is_oak else 6.0
        r1 = 15.0 if is_oak else 9.5
        _draw_trunk(tp, w, h, cx, int(h * 0.45), h - 3, r0, r1, seed, wood)
        td.line([(cx, h * 0.62), (cx - w * 0.20, h * 0.42)], fill=wood[2], width=5 if is_oak else 4)
        td.line([(cx, h * 0.60), (cx + w * 0.20, h * 0.40)], fill=wood[1], width=5 if is_oak else 4)
        if is_oak:
            # Buttress roots moss streaks
            for rx in (-10, -4, 4, 10):
                for k in range(8):
                    if 1 <= int(cx + rx) < w - 1 and 1 <= h - 10 + k < h - 2:
                        dp[int(cx + rx), h - 12 + k] = _tone(fol, 4.2 - k * 0.25)
        b_lobes = [
            (cx, h * 0.40, w * 0.38, h * 0.21, -1.1),
            (cx - w * 0.25, h * 0.42, w * 0.21, h * 0.16, -0.8),
            (cx + w * 0.25, h * 0.42, w * 0.21, h * 0.16, -1.0),
        ]
        f_lobes = [
            (cx - w * 0.16, h * 0.29, w * 0.25, h * 0.17, 0.0),
            (cx + w * 0.16, h * 0.29, w * 0.25, h * 0.17, -0.3),
            (cx, h * 0.18, w * 0.26, h * 0.16, 0.6),
            (cx - w * 0.18, h * 0.21, w * 0.14, h * 0.10, 0.8),
            (cx + w * 0.12, h * 0.14, w * 0.14, h * 0.09, 0.9),
        ]
        for n, q in enumerate(b_lobes):
            _draw_ell_shaded(bp, w, h, q[0], q[1], q[2], q[3], rmp, seed + n, q[4])
        for n, q in enumerate(f_lobes):
            _draw_ell_shaded(fp, w, h, q[0], q[1], q[2], q[3], rmp, seed + 20 + n, q[4])

        # Orchard fruits when variant == "full"
        fruit_map = {
            "apple_tree": _ramp("apple_red"),
            "pear_tree": _ramp("pear_gold"),
            "fig_tree": _ramp("grape_purple"),
        }
        if variant == "full" and tree_type in fruit_map:
            frmp = fruit_map[tree_type]
            for i in range(13):
                fx = int(cx - w * 0.30 + _hash(i, 1, seed + 55) * w * 0.60)
                fy = int(h * 0.14 + _hash(i, 2, seed + 55) * h * 0.30)
                if 2 <= fx < w - 4 and 2 <= fy < h - 4 and (fp[fx, fy][3] >= 128 or bp[fx, fy][3] >= 128):
                    dd.rectangle([fx, fy, fx + 2, fy + 2], fill=frmp[3])
                    dp[fx, fy] = frmp[5]
                    dp[fx + 2, fy + 2] = frmp[1]
                    if tree_type == "pear_tree":
                        dp[fx + 1, fy - 1] = frmp[4]
                    elif tree_type == "fig_tree":
                        dp[fx + 1, fy + 3] = frmp[2]

        box = [32, 14] if is_oak else ([26, 12] if tree_type == "fig_tree" else ([22, 12] if tree_type == "pear_tree" else [24, 12]))

    trunk_ink = _apply_ink(trunk)
    canopy_b_ink = _apply_ink(back)
    canopy_f_ink = _apply_ink(front)
    merged = Image.alpha_composite(trunk_ink, canopy_b_ink)
    merged = Image.alpha_composite(merged, canopy_f_ink)
    merged = Image.alpha_composite(merged, det)
    merged = _quantize_to_budget(_remove_orphan_pixels(_binarize_alpha(merged)), 34)
    return [
        ("trunk_bark", trunk_ink, 255),
        ("canopy_back", canopy_b_ink, 255),
        ("canopy_front", canopy_f_ink, 255),
        ("fruits_details", det, 255),
    ], merged, box


def _render_crop(crop_type: str, w: int, h: int, stage: str, seed: int) -> tuple[list[tuple[str, Image.Image, int]], Image.Image, dict]:
    soil = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fol_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    prod = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sp, fp, pp = soil.load(), fol_im.load(), prod.load()
    sd, fd, pd = ImageDraw.Draw(soil), ImageDraw.Draw(fol_im), ImageDraw.Draw(prod)

    terra = _ramp("terra")
    wood = _ramp("madeira")
    tabua = _ramp("tabua")
    fol = _ramp("folha")
    pin = _ramp("pinho")
    palha = _ramp("palha")
    car = _ramp("carrot_orange")
    app = _ramp("apple_red")
    pear = _ramp("pear_gold")
    grp = _ramp("grape_purple")
    meta: dict = {"flat": False, "cover": 0}

    def _furrows(rows: int = 3) -> None:
        meta["flat"] = True
        step = max(10, (h - 10) // max(1, rows))
        for r in range(rows):
            ry = 8 + r * step + step // 2
            for y in range(max(2, ry - 5), min(h - 2, ry + 5)):
                for x in range(4, w - 4):
                    nx = (x - w * 0.5) / (w * 0.46)
                    ny = (y - ry) / 5.5
                    if nx * nx + ny * ny <= 1.0:
                        sp[x, y] = _tone(terra, 3.6 - ny * 1.4 + (_hash(x // 2, y // 2, seed + r) - 0.5) * 1.2)

    if crop_type == "wheat_plot":
        _furrows(2)
        meta["flat"] = False
        meta["cover"] = 2
        if stage == "harvested":
            for i in range(20):
                x = 6 + int(_hash(i, 1, seed) * (w - 12))
                by = 12 + (i % 3) * 11
                fd.line([(x, by), (x + (i % 3 - 1), by - 5)], fill=palha[1], width=2)
        else:
            tall = 10 if stage == "sprout" else (18 if stage == "growing" else 28)
            for i in range(30):
                x = 6 + _hash(i, 1, seed) * (w - 12)
                by = h - 6 - (i % 3) * 9
                sh = tall * (0.65 + _hash(i, 2, seed) * 0.35)
                lean = (_hash(i, 3, seed) - 0.3) * 7.0
                for j in range(int(sh)):
                    u = j / max(1.0, sh)
                    sx, sy = int(round(x + lean * u * u)), int(round(by - j))
                    if 2 <= sx < w - 2 and 2 <= sy < h - 2:
                        col = _tone(fol if stage == "sprout" else palha, 2.0 + 2.6 * u)
                        fp[sx, sy] = col
                if stage == "ripe":
                    tx, ty = int(round(x + lean)), int(round(by - sh))
                    for k in range(6):
                        if 2 <= tx - 1 and tx + 1 < w - 2 and 2 <= ty + k < h - 2:
                            pp[tx, ty + k] = _tone(palha, 5.8 - k * 0.3)
                            if k % 2 == 0:
                                pp[tx - 1, ty + k] = palha[3]

    elif crop_type == "pumpkin_patch":
        _furrows(3)
        if stage != "harvested":
            # Curling vines
            for r in range(3):
                ry = 12 + r * 12
                fd.line([(8, ry), (w - 9, ry + (2 if r % 2 else -2))], fill=fol[3], width=2)
                if stage in ("growing", "ripe"):
                    for i in range(4):
                        lx = 12 + i * ((w - 24) // 3)
                        _draw_ell_shaded(fp, w, h, lx, ry - 2, 4.5, 3.0, fol, seed + i + r * 7, 0.2)
            if stage == "ripe":
                spots = [(16, 16), (40, 18), (58, 22), (24, 34), (48, 36)]
                for idx, (px_c, py_c) in enumerate(spots):
                    if px_c < w - 8 and py_c < h - 6:
                        _draw_ell_shaded(pp, w, h, px_c, py_c, 6.2, 4.8, car, seed + idx * 11, 0.4)
                        pd.line([(px_c, py_c - 4), (px_c + 1, py_c - 6)], fill=fol[4], width=2)
                        pp[px_c - 2, py_c - 2] = car[5]

    elif crop_type == "cabbage_patch":
        _furrows(3)
        if stage != "harvested":
            rad = 2.6 if stage == "sprout" else (4.2 if stage == "growing" else 5.8)
            for r in range(3):
                ry = 11 + r * 12
                for i in range(5):
                    cx_p = 11 + i * ((w - 22) // 4) + (r % 2) * 2
                    _draw_ell_shaded(fp, w, h, cx_p, ry, rad, rad * 0.80, fol if r != 1 else pin, seed + i + r * 5, 0.3)
                    if stage == "ripe":
                        _draw_ell_shaded(pp, w, h, cx_p, ry - 1, rad * 0.56, rad * 0.44, _ramp("folha"), seed + 99 + i, 1.4)
                        pp[cx_p - 1, ry - 2] = fol[5]

    elif crop_type == "carrot_patch":
        _furrows(3)
        if stage != "harvested":
            for r in range(3):
                ry = 12 + r * 12
                for i in range(6):
                    cx_p = 10 + i * ((w - 20) // 5)
                    if stage in ("growing", "ripe"):
                        pd.rectangle([cx_p - 1, ry - 1, cx_p + 1, ry + 1], fill=car[3 if stage == "ripe" else 2])
                        pp[cx_p, ry - 1] = car[5]
                    th = 4 if stage == "sprout" else (6 if stage == "growing" else 8)
                    fd.line([(cx_p, ry - 2), (cx_p - 2, ry - th)], fill=fol[4], width=1)
                    fd.line([(cx_p, ry - 2), (cx_p + 2, ry - th)], fill=fol[3], width=1)
                    fd.line([(cx_p, ry - 2), (cx_p, ry - th - 1)], fill=fol[5], width=1)

    elif crop_type == "vineyard_trellis":
        meta["box"] = [68, 12]
        # Wooden timber posts & crossbars
        for px_c in (8, w // 2, w - 9):
            sd.rectangle([px_c - 2, 10, px_c + 2, h - 5], fill=wood[3])
            sd.line([(px_c - 2, 10), (px_c - 2, h - 5)], fill=wood[4], width=1)
        sd.rectangle([6, 14, w - 7, 17], fill=wood[3])
        sd.rectangle([6, 28, w - 7, 30], fill=wood[2])
        if stage != "harvested":
            for i in range(9):
                lx = 12 + i * ((w - 24) // 8)
                ly = 16 + (i % 3) * 5
                _draw_ell_shaded(fp, w, h, lx, ly, 6.2, 5.0, fol, seed + i * 3, 0.2)
            if stage == "ripe":
                for gx in (15, 27, 43, 55, 63):
                    if gx < w - 6:
                        pd.rectangle([gx - 1, 25, gx + 1, 30], fill=grp[3])
                        pp[gx, 31] = grp[2]
                        pp[gx - 1, 25] = grp[5]
                        pp[gx + 1, 27] = grp[4]

    elif crop_type == "corn_field":
        _furrows(2)
        meta["flat"] = False
        meta["cover"] = 3
        tall = 12 if stage == "sprout" else (24 if stage == "growing" else 36)
        if stage == "harvested":
            for i in range(10):
                cx_p = 10 + i * ((w - 20) // 9)
                fd.line([(cx_p, h - 8), (cx_p, h - 18)], fill=palha[2], width=2)
        else:
            for r in range(2):
                by = h - 7 - r * 10
                for i in range(6):
                    cx_p = 10 + i * ((w - 20) // 5) + r * 3 + ((i % 2) * 2 - 1)
                    sh = tall - int(_hash(i, r, seed + 13) * 8)
                    lean = int((_hash(i, r, seed + 14) - 0.5) * 4)
                    fd.line([(cx_p, by), (cx_p + lean, by - sh)], fill=fol[3 if r else 4], width=2)
                    fd.line([(cx_p + lean // 2 - 5, by - sh // 2 + 2), (cx_p + lean // 2, by - sh // 2)], fill=fol[4], width=2)
                    fd.line([(cx_p + lean // 2, by - sh // 2 - 2), (cx_p + lean // 2 + 6, by - sh // 2 - 6)], fill=fol[4], width=2)
                    if stage == "ripe":
                        pd.rectangle([cx_p + lean + 1, by - int(sh * 0.66), cx_p + lean + 3, by - int(sh * 0.44)], fill=palha[4])
                        pp[cx_p + lean + 1, by - int(sh * 0.66)] = palha[5]
                        fd.line([(cx_p + lean - 2, by - sh - 2), (cx_p + lean + 2, by - sh - 1)], fill=palha[3], width=1)

    elif crop_type == "fruit_basket":
        meta["box"] = [24, 12]
        cx, cy = w * 0.5, h * 0.62
        _draw_ell_shaded(sp, w, h, cx, cy, w * 0.36, h * 0.28, palha, seed, -0.4, jag=0.04)
        for y in range(int(cy - 2), int(cy + h * 0.26), 3):
            sd.line([(int(cx - w * 0.32), y), (int(cx + w * 0.32), y)], fill=wood[2], width=1)
        for i, (ox, oy, rm) in enumerate([(-6, -5, app), (0, -6, pear), (6, -5, app), (-3, -2, pear), (4, -2, app), (0, -3, grp)]):
            _draw_ell_shaded(pp, w, h, cx + ox, cy + oy, 3.8, 3.4, rm, seed + i, 0.5, jag=0.05)

    elif crop_type == "veg_crate":
        meta["box"] = [32, 14]
        x0, y0, x1, y1 = 5, 11, w - 6, h - 4
        sd.rectangle([x0, y0, x1, y1], fill=tabua[2])
        sd.rectangle([x0, y0, x1, y0 + 3], fill=tabua[4])
        sd.rectangle([x0, y1 - 3, x1, y1], fill=tabua[1])
        for px_c in (x0 + 2, x1 - 4):
            sd.rectangle([px_c, y0, px_c + 2, y1], fill=tabua[3])
        _draw_ell_shaded(pp, w, h, w * 0.32, y0 + 1, 5.5, 4.5, fol, seed, 0.6, jag=0.06)
        _draw_ell_shaded(pp, w, h, w * 0.68, y0 + 1, 5.0, 4.2, car, seed + 5, 0.5, jag=0.06)
        pd.line([(int(w * 0.50), y0 + 2), (int(w * 0.50), y0 - 5)], fill=fol[4], width=3)
        pd.rectangle([int(w * 0.48), y0 - 1, int(w * 0.53), y0 + 2], fill=_ramp("linho")[5])

    soil_ink = _apply_ink(soil)
    fol_ink = _apply_ink(fol_im) if crop_type not in ("carrot_patch", "wheat_plot") else fol_im
    prod_ink = _apply_ink(prod)
    merged = Image.alpha_composite(soil_ink, fol_ink)
    merged = Image.alpha_composite(merged, prod_ink)
    merged = _quantize_to_budget(_remove_orphan_pixels(_binarize_alpha(merged)), 32)
    return [("soil_base", soil_ink, 255), ("foliage_frame", fol_ink, 255), ("produce_tops", prod_ink, 255)], merged, meta


def _render_produce_icon(item_type: str, size: int, seed: int) -> tuple[list[tuple[str, Image.Image, int]], Image.Image]:
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    det = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    hi = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bp, dp, hp = base.load(), det.load(), hi.load()
    bd, dd, hd = ImageDraw.Draw(base), ImageDraw.Draw(det), ImageDraw.Draw(hi)

    cx, cy = size * 0.5, size * 0.54
    app = _ramp("apple_red")
    pear = _ramp("pear_gold")
    grp = _ramp("grape_purple")
    car = _ramp("carrot_orange")
    fol = _ramp("folha")
    palha = _ramp("palha")
    wood = _ramp("madeira")
    linho = _ramp("linho")
    osso = _ramp("osso")

    if item_type == "apple":
        _draw_ell_shaded(bp, size, size, cx - 2.2, cy + 0.5, 6.2, 6.6, app, seed, 0.3, jag=0.02)
        _draw_ell_shaded(bp, size, size, cx + 2.2, cy + 0.5, 6.2, 6.6, app, seed + 1, 0.1, jag=0.02)
        dd.line([(cx, cy - 5), (cx + 1, cy - 9)], fill=wood[3], width=2)
        dd.polygon([(cx + 1, cy - 7), (cx + 6, cy - 9), (cx + 5, cy - 5)], fill=fol[4])
        hd.rectangle([int(cx - 5), int(cy - 3), int(cx - 4), int(cy - 1)], fill=app[5])
    elif item_type == "pear":
        _draw_ell_shaded(bp, size, size, cx, cy + 2.5, 6.5, 6.0, pear, seed, 0.2, jag=0.02)
        _draw_ell_shaded(bp, size, size, cx, cy - 3.0, 4.2, 4.4, pear, seed + 2, 0.5, jag=0.02)
        dd.line([(cx, cy - 7), (cx + 1, cy - 10)], fill=wood[3], width=2)
        hd.rectangle([int(cx - 3), int(cy - 3), int(cx - 2), int(cy - 1)], fill=pear[5])
    elif item_type == "grapes":
        dd.line([(cx, 4), (cx, 8)], fill=wood[3], width=2)
        dd.polygon([(cx, 6), (cx + 6, 4), (cx + 5, 9)], fill=fol[4])
        for gx, gy in [(-4, -3), (0, -3), (4, -3), (-5, 1), (-1, 1), (3, 1), (-3, 5), (1, 5), (-1, 8)]:
            _draw_ell_shaded(bp, size, size, cx + gx, cy + gy, 2.8, 2.8, grp, seed + gx + gy, 0.4, jag=0.01)
            hp[int(cx + gx - 1), int(cy + gy - 1)] = grp[5]
    elif item_type == "wild_berries":
        for lx, ly in [(-4, -4), (4, -4), (0, -6)]:
            _draw_ell_shaded(dp, size, size, cx + lx, cy + ly, 4.2, 2.8, fol, seed + lx, 0.3, jag=0.02)
        for bx, by in [(-4, 1), (4, 1), (0, -1), (-2, 5), (2, 5)]:
            _draw_ell_shaded(bp, size, size, cx + bx, cy + by, 3.0, 3.0, _ramp("sangue"), seed + bx, 0.5, jag=0.01)
            hp[int(cx + bx - 1), int(cy + by - 1)] = app[5]
    elif item_type == "fig":
        _draw_ell_shaded(bp, size, size, cx, cy + 1.5, 6.8, 6.2, grp, seed, -0.1, jag=0.02)
        _draw_ell_shaded(bp, size, size, cx, cy - 3.5, 3.4, 3.8, grp, seed + 1, 0.4, jag=0.02)
        dd.polygon([(cx, cy - 8), (cx - 1, cy - 5), (cx + 1, cy - 5)], fill=wood[3])
        hd.rectangle([int(cx - 4), int(cy), int(cx - 3), int(cy + 2)], fill=grp[5])
    elif item_type == "pumpkin":
        _draw_ell_shaded(bp, size, size, cx - 4.2, cy + 1, 5.2, 6.4, car, seed, 0.0, jag=0.02)
        _draw_ell_shaded(bp, size, size, cx + 4.2, cy + 1, 5.2, 6.4, car, seed + 1, -0.2, jag=0.02)
        _draw_ell_shaded(bp, size, size, cx, cy + 1, 5.6, 7.0, car, seed + 2, 0.4, jag=0.02)
        dd.line([(cx, cy - 6), (cx + 2, cy - 10)], fill=fol[4], width=2)
        hd.rectangle([int(cx - 2), int(cy - 3), int(cx - 1), int(cy - 1)], fill=car[5])
    elif item_type == "carrot":
        bd.polygon([(8, 19), (16, 7), (21, 11)], fill=car[3])
        dd.polygon([(9, 18), (16, 8), (18, 10)], fill=car[4])
        dd.line([(16, 8), (21, 4)], fill=fol[4], width=2)
        dd.line([(18, 9), (23, 8)], fill=fol[5], width=2)
        dd.line([(19, 11), (22, 13)], fill=fol[3], width=1)
        hd.line([(11, 15), (14, 11)], fill=car[5], width=1)
    elif item_type == "cabbage":
        _draw_ell_shaded(bp, size, size, cx, cy, 8.2, 7.4, fol, seed, 0.2, jag=0.08)
        _draw_ell_shaded(dp, size, size, cx - 1, cy - 1, 5.4, 4.8, fol, seed + 4, 1.1, jag=0.06)
        _draw_ell_shaded(hp, size, size, cx - 1, cy - 2, 2.8, 2.2, fol, seed + 8, 1.8, jag=0.04)
    elif item_type == "turnip":
        _draw_ell_shaded(bp, size, size, cx, cy + 2.0, 6.4, 5.8, linho, seed, 0.5, jag=0.02)
        _draw_ell_shaded(dp, size, size, cx, cy - 1.5, 5.4, 3.0, grp, seed + 3, 0.5, jag=0.02)
        dd.line([(cx, cy - 4), (cx - 3, cy - 9)], fill=fol[4], width=2)
        dd.line([(cx, cy - 4), (cx + 3, cy - 9)], fill=fol[5], width=2)
        hd.rectangle([int(cx - 3), int(cy + 1), int(cx - 2), int(cy + 2)], fill=linho[5])
    elif item_type == "leek":
        bd.line([(8, 21), (15, 13)], fill=linho[4], width=5)
        dd.line([(7, 22), (10, 19)], fill=linho[5], width=4)
        dd.line([(14, 14), (21, 5)], fill=fol[4], width=4)
        dd.line([(16, 13), (23, 9)], fill=fol[5], width=2)
        hd.line([(10, 18), (13, 15)], fill=linho[5], width=1)
    elif item_type == "onion":
        _draw_ell_shaded(bp, size, size, cx, cy + 2.0, 6.8, 6.2, _ramp("barro"), seed, 0.5, jag=0.02)
        dd.polygon([(cx - 3, cy - 3), (cx, cy - 9), (cx + 3, cy - 3)], fill=palha[4])
        hd.rectangle([int(cx - 3), int(cy), int(cx - 2), int(cy + 2)], fill=palha[5])
    elif item_type == "porcini":
        bd.rectangle([int(cx - 3), int(cy), int(cx + 3), int(cy + 8)], fill=osso[4])
        _draw_ell_shaded(bp, size, size, cx, cy - 2, 7.8, 5.2, _ramp("barro"), seed, 0.4, jag=0.04)
        hd.rectangle([int(cx - 4), int(cy - 5), int(cx - 2), int(cy - 4)], fill=osso[5])
    elif item_type == "wheat_sheaf":
        for i in range(-3, 4):
            bd.line([(cx + i * 1.0, 23), (cx + i * 2.2, 6)], fill=palha[3 + (i % 2)], width=2)
            dd.rectangle([int(cx + i * 2.2 - 1), 5, int(cx + i * 2.2 + 1), 9], fill=palha[5])
        dd.rectangle([int(cx - 4), 15, int(cx + 4), 17], fill=wood[3])
    elif item_type == "corn_cob":
        bd.line([(10, 21), (18, 7)], fill=palha[4], width=7)
        for k in range(5):
            hx_p, hy_p = 11 + k * 1.5, 19 - k * 2.4
            hp[int(hx_p), int(hy_p)] = palha[5]
            dp[int(hx_p + 2), int(hy_p + 1)] = palha[2]
        dd.polygon([(8, 22), (10, 14), (14, 19)], fill=fol[4])
        dd.polygon([(11, 22), (19, 17), (15, 22)], fill=fol[3])
    elif item_type == "harvest_basket":
        _draw_ell_shaded(bp, size, size, cx, cy + 3.0, 8.8, 5.6, palha, seed, -0.3, jag=0.02)
        for y in range(int(cy + 2), int(cy + 7), 2):
            dd.line([(int(cx - 7), y), (int(cx + 7), y)], fill=wood[2], width=1)
        _draw_ell_shaded(dp, size, size, cx - 3.5, cy - 1.5, 3.6, 3.4, app, seed + 1, 0.5, jag=0.01)
        _draw_ell_shaded(dp, size, size, cx + 3.2, cy - 1.5, 3.6, 3.4, pear, seed + 2, 0.5, jag=0.01)
        _draw_ell_shaded(dp, size, size, cx, cy - 3.5, 3.2, 3.0, car, seed + 3, 0.6, jag=0.01)
        hp[int(cx - 4), int(cy - 3)] = app[5]

    merged = Image.alpha_composite(base, det)
    merged = Image.alpha_composite(merged, hi)
    merged = _apply_ink(merged)
    merged = _quantize_to_budget(_remove_orphan_pixels(_binarize_alpha(merged)), 16)
    return [("icon_base", base, 255), ("icon_detail", det, 255), ("icon_highlight", hi, 255)], merged


def _render_mountain(mountain_type: str, w: int, h: int, seed: int) -> tuple[list[tuple[str, Image.Image, int]], Image.Image, dict]:
    rock = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cave = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    props = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    moss = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rp, cp, pp, mp = rock.load(), cave.load(), props.load(), moss.load()
    pd = ImageDraw.Draw(props)

    is_taltaria = mountain_type == "taltaria_cavern"
    is_enterable = mountain_type in ("cavern_mountain", "mine_mountain", "taltaria_cavern")
    rmp = _ramp("basalt") if is_taltaria else _ramp("pedra")
    wood = _ramp("madeira")
    ferro = _ramp("ferro")
    fol = _ramp("folha")
    snow = _ramp("snow_ice")
    fogo = _ramp("fogo")

    cx = w * 0.5
    # Sculpt monumental stratified mountain silhouette
    for y in range(4, h - 2):
        ky = y / float(h)
        # Stepped crag profile widening cleanly to a solid 3/4 base
        if mountain_type == "cliff_outcrop":
            half = w * (0.36 + 0.12 * min(1.0, ky * 1.4)) + (_noise(y * 0.08, 1.0, seed) - 0.5) * 10.0
            ridge_y = int(10 + abs(ky - 0.2) * 4)
        else:
            shoulder = min(1.0, (ky ** 0.72) * 1.25)
            half = w * (0.14 + 0.34 * shoulder) + (_noise(y * 0.06, 2.0, seed) - 0.5) * 16.0
            ridge_y = 6
        if y < ridge_y:
            continue
        x0 = max(3, int(round(cx - half)))
        x1 = min(w - 4, int(round(cx + half)))
        for x in range(x0, x1 + 1):
            u = (x - cx) / max(1.0, half)
            n_big = _noise(x / 18.0, y / 14.0, seed)
            n_str = _noise(x / 6.0, y / 5.0, seed + 5)
            # Horizontal strata crack lines & stepped rock facets
            strata = -1.15 if abs(math.sin(y * 0.16 + n_big * 3.2)) > 0.92 else 0.0
            facet = 1.4 if (u < -0.15 and ky < 0.65) else (-0.85 if u > 0.25 else 0.15)
            peak_lit = 0.85 if ky < 0.26 else (-0.35 if ky > 0.80 else 0.0)
            t = 2.6 + facet + peak_lit + (n_big - 0.5) * 1.9 + (n_str - 0.5) * 1.1 + strata
            rp[x, y] = _tone(rmp, t)

    # Jagged summit crest on all mountains & cliff outcrops (avoid flat mesa tops)
    if mountain_type in ("granite_peak", "cavern_mountain", "taltaria_cavern"):
        for x in range(3, w - 4):
            dip = abs(x - cx) / (w * 0.5)
            top_cut = int(4 + dip * dip * (h * 0.42) + (_noise(x / 12.0, 0.5, seed + 9) - 0.5) * 18.0)
            for y in range(0, min(h - 2, max(0, top_cut))):
                rp[x, y] = (0, 0, 0, 0)
    else:
        for x in range(3, w - 4):
            dip = abs(x - cx) / (w * 0.5)
            base_top = 18.0 if mountain_type == "mine_mountain" else 14.0
            top_cut = int(base_top + dip * dip * (h * 0.22) + (_noise(x / 9.0, 1.3, seed + 19) - 0.5) * 14.0)
            for y in range(0, min(h - 2, max(0, top_cut))):
                rp[x, y] = (0, 0, 0, 0)

    # Snow crest on granite_peak & cavern_mountain (strictly non-cyan snow_ice!)
    if mountain_type in ("granite_peak", "cavern_mountain"):
        snow_lim = int(h * (0.38 if mountain_type == "granite_peak" else 0.25))
        for y in range(4, snow_lim):
            for x in range(4, w - 4):
                if rp[x, y][3] >= 128 and _noise(x / 9.0, y / 7.0, seed + 22) > (y / float(snow_lim)) * 0.72:
                    u = (x - cx) / (w * 0.5)
                    mp[x, y] = _tone(snow, 5.2 - u * 1.4 - (y / snow_lim) * 1.4)

    # Moss streaks draping down sunlit ledges
    for i in range(max(12, w // 7)):
        mx = int(8 + _hash(i, 4, seed + 17) * (w - 16))
        for y in range(4, h - 10):
            if rp[mx, y][3] >= 128:
                ln = int(4 + _hash(i, 5, seed + 17) * 14)
                for k in range(ln):
                    if y + k < h - 4 and rp[mx, y + k][3] >= 128:
                        mp[mx, y + k] = _tone(fol, 4.6 - k * 0.22)
                        if mx + 1 < w - 4 and k < ln - 2:
                            mp[mx + 1, y + k] = _tone(fol, 3.6 - k * 0.20)
                break

    meta: dict = {"enterable": is_enterable}
    if is_enterable:
        open_w = 52 if mountain_type == "mine_mountain" else 56
        open_h = 56 if mountain_type == "mine_mountain" else 60
        rx = open_w * 0.5
        ry = open_h * 0.92
        dark_core = (10, 9, 16, 255)
        dark_step = (20, 18, 30, 255)
        arch_rim_col = rmp[1]

        # Carve arched/fissured dark walkable cave throat at bottom center
        for y in range(max(10, h - open_h - 4), h - 2):
            for x in range(max(6, int(cx - rx - 10)), min(w - 6, int(cx + rx + 11))):
                nx = (x - cx) / rx
                ny = (y - (h - 3)) / ry
                if is_taltaria:
                    # Narrow jagged dramatic fissure widening at base
                    w_lim = max(0.32, 1.0 - abs(ny) * 0.65) + (_noise(y / 6.0, 2.0, seed + 33) - 0.5) * 0.16
                    inside = abs(nx) <= w_lim and abs(ny) <= 0.98
                    rim = abs(nx) <= w_lim + 0.24 and abs(ny) <= 1.08
                else:
                    dist = math.sqrt(nx * nx + ny * ny)
                    inside = dist <= 0.98
                    rim = dist <= 1.18
                if inside:
                    d_inner = math.sqrt(nx * nx + (ny * 1.12) ** 2)
                    cp[x, y] = dark_core if d_inner < 0.78 else dark_step
                    # Clear snow/moss inside cave throat
                    mp[x, y] = (0, 0, 0, 0)
                elif rim and rp[x, y][3] >= 128:
                    cp[x, y] = arch_rim_col

        if mountain_type == "mine_mountain":
            lx0, rx0 = int(cx - rx - 3), int(cx + rx - 2)
            top_y = h - open_h
            # Timber posts & crossbeam frame
            pd.rectangle([lx0, top_y, lx0 + 6, h - 3], fill=wood[3])
            pd.rectangle([rx0, top_y, rx0 + 6, h - 3], fill=wood[2])
            pd.rectangle([lx0 - 5, top_y - 4, rx0 + 11, top_y + 4], fill=wood[3])
            pd.line([(lx0 - 5, top_y - 4), (rx0 + 11, top_y - 4)], fill=wood[5], width=1)
            # Wooden ties + iron minecart rail tracks emerging from tunnel
            for ty in range(h - 24, h - 3, 5):
                pd.rectangle([int(cx - 12), ty, int(cx + 12), ty + 2], fill=wood[2])
            pd.line([(int(cx - 8), h - 24), (int(cx - 8), h - 3)], fill=ferro[4], width=2)
            pd.line([(int(cx + 8), h - 24), (int(cx + 8), h - 3)], fill=ferro[4], width=2)
            # Warm iron wall lantern on left post
            pd.rectangle([lx0 + 7, top_y + 10, lx0 + 12, top_y + 17], fill=fogo[3])
            pd.rectangle([lx0 + 8, top_y + 12, lx0 + 11, top_y + 15], fill=fogo[5])
        else:
            # Flanking fallen boulders & overhanging moss vines on natural cave/fissure mouth
            for bx, by, br in ((cx - rx - 14, h - 10, 9), (cx + rx + 14, h - 9, 8)):
                _draw_ell_shaded(pp, w, h, bx, by, br, br * 0.65, rmp, seed + int(bx), 0.1, jag=0.18)
            for vi in range(5):
                vx = int(cx - rx + 8 + vi * ((open_w - 16) / 4.0))
                vlen = 6 + int(_hash(vi, 9, seed) * 10)
                for k in range(vlen):
                    vy = h - open_h + 2 + k
                    if 2 <= vy < h - 4:
                        mp[vx, vy] = _tone(fol, 4.4 - k * 0.2)

        # Exact multi-box collision leaving open central walkable recess
        d = 52 if mountain_type == "mine_mountain" else 56
        back_d = 26 if mountain_type == "mine_mountain" else (30 if is_taltaria else 28)
        full_w = w - 12
        left_x = -(full_w // 2)
        side_w = (full_w - open_w) // 2
        right_x = open_w // 2
        meta["boxes"] = [
            [left_x, -d, side_w, d],
            [right_x, -d, side_w, d],
            [left_x, -(d + back_d), full_w, back_d],
        ]
        meta["portal_rect"] = [-(open_w // 2), -d, open_w, d]
        meta["opening_size"] = [open_w, open_h]
    else:
        meta["box"] = [int(w * 0.88), int(h * 0.35)]

    rock_ink = _apply_ink(rock)
    props_ink = _apply_ink(props)
    merged = Image.alpha_composite(rock_ink, cave)
    merged = Image.alpha_composite(merged, moss)
    merged = Image.alpha_composite(merged, props_ink)
    merged = _quantize_to_budget(_remove_orphan_pixels(_binarize_alpha(merged)), 36)
    return [
        ("rock_massif", rock_ink, 255),
        ("cave_interior", cave, 255),
        ("moss_snow", moss, 255),
        ("arch_props", props_ink, 255),
    ], merged, meta


@mcp.tool()
async def generate_tree_sprite(
    output_path: str,
    tree_type: str = "apple_tree",
    width: int = 104,
    height: int = 118,
    variant: str = "full",
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a top-down 3/4 Alikhann tree sprite (.png) or layered .aseprite."""
    if tree_type not in TREE_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown tree_type '{tree_type}'. Choices: {TREE_TYPES}"})
    w, h = max(48, int(width)), max(64, int(height))
    layers, merged, box = _render_tree(tree_type, w, h, variant, int(seed))
    out = Path(output_path)
    _save_env_output(out, layers, merged, w, h, f"{tree_type}_{variant}", overwrite)
    return json.dumps({
        "ok": True,
        "output": str(out),
        "tree_type": tree_type,
        "variant": variant,
        "size": [w, h],
        "recommended_box": box,
        "fade_height": h - 14,
    })


@mcp.tool()
async def generate_crop_sprite(
    output_path: str,
    crop_type: str = "wheat_plot",
    width: int = 72,
    height: int = 48,
    stage: str = "ripe",
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a top-down 3/4 Alikhann crop patch, trellis, fruit basket, or vegetable crate."""
    if crop_type not in CROP_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown crop_type '{crop_type}'. Choices: {CROP_TYPES}"})
    if stage not in CROP_STAGES:
        return json.dumps({"ok": False, "error": f"Unknown stage '{stage}'. Choices: {CROP_STAGES}"})
    w, h = max(24, int(width)), max(24, int(height))
    layers, merged, meta = _render_crop(crop_type, w, h, stage, int(seed))
    out = Path(output_path)
    _save_env_output(out, layers, merged, w, h, f"{crop_type}_{stage}", overwrite)
    return json.dumps({"ok": True, "output": str(out), "crop_type": crop_type, "stage": stage, "size": [w, h], **meta})


@mcp.tool()
async def generate_produce_icon(
    output_path: str,
    item_type: str = "apple",
    size: int = 28,
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a crisp 28x28 fruit, vegetable, or harvest produce inventory icon matching icones.lua."""
    if item_type not in PRODUCE_ITEMS:
        return json.dumps({"ok": False, "error": f"Unknown item_type '{item_type}'. Choices: {PRODUCE_ITEMS}"})
    sz = max(20, int(size))
    layers, merged = _render_produce_icon(item_type, sz, int(seed))
    out = Path(output_path)
    _save_env_output(out, layers, merged, sz, sz, item_type, overwrite)
    return json.dumps({"ok": True, "output": str(out), "item_type": item_type, "size": [sz, sz]})


@mcp.tool()
async def generate_mountain_structure(
    output_path: str,
    mountain_type: str = "cavern_mountain",
    width: int = 240,
    height: int = 196,
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a top-down 3/4 monumental mountain/cliff with optional walkable cave/mine/fissure entrance."""
    if mountain_type not in MOUNTAIN_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown mountain_type '{mountain_type}'. Choices: {MOUNTAIN_TYPES}"})
    w, h = max(96, int(width)), max(72, int(height))
    layers, merged, meta = _render_mountain(mountain_type, w, h, int(seed))
    out = Path(output_path)
    _save_env_output(out, layers, merged, w, h, mountain_type, overwrite)
    return json.dumps({"ok": True, "output": str(out), "mountain_type": mountain_type, "size": [w, h], **meta})


@mcp.tool()
async def audit_environment_asset(
    path: str,
    category: str = "object",
    max_colors: int = 36,
    check_portal_opening: bool = False,
    collision_boxes: list[list[int]] | None = None,
) -> str:
    """Audit flora, crop, produce icon, or enterable mountain for alpha, orphans, palette, cyan, and cave corridor."""
    p = Path(path)
    if not p.is_file():
        return json.dumps({"valid": False, "issues": [f"File not found: {path}"]})
    with Image.open(p) as raw:
        im = raw.convert("RGBA")
    w, h = im.size
    px = im.load()

    half_alpha = 0
    opaque = 0
    unique_rgb: set[tuple[int, int, int]] = set()
    edge_hit = False
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if 0 < a < 255:
                half_alpha += 1
            if a >= 128:
                opaque += 1
                unique_rgb.add((r, g, b))
                if x == 0 or y == 0 or x == w - 1 or y == h - 1:
                    edge_hit = True

    orphans = _count_orphans(im)
    cyan = _count_cyan_pixels(im)
    issues: list[str] = []
    if opaque == 0:
        issues.append("Empty sprite")
    if half_alpha > 0:
        issues.append(f"Found {half_alpha} semi-transparent pixels")
    if orphans > 0:
        issues.append(f"Found {orphans} isolated orphan pixels")
    if len(unique_rgb) > max_colors:
        issues.append(f"Color budget exceeded: {len(unique_rgb)} > {max_colors}")
    if cyan > 0:
        issues.append(f"Stray mana-cyan pixels detected: {cyan}")
    if category == "icon":
        if (w, h) != (28, 28):
            issues.append(f"Expected 28x28 icon, got {w}x{h}")
        if edge_hit:
            issues.append("Icon touches canvas border (margin >= 1px required)")

    portal_ratio = None
    corridor_clear = None
    if check_portal_opening:
        cx = w // 2
        x0, x1 = max(0, cx - 18), min(w, cx + 18)
        y0, y1 = max(0, h - 42), max(1, h - 4)
        total_p = 0
        dark_p = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                r, g, b, a = px[x, y]
                total_p += 1
                if a >= 128 and max(r, g, b) <= 32:
                    dark_p += 1
        portal_ratio = round(dark_p / max(1, total_p), 3)
        if portal_ratio < 0.50:
            issues.append(f"Cave mouth opening dark ratio too low: {portal_ratio:.2f} < 0.50")

        corridor_clear = True
        if collision_boxes:
            # Central walkable corridor relative to bottom-center origin: x in [-18, 18], y in [-36, -4]
            cx0, cy0, cx1, cy1 = -18, -36, 18, -4
            for bx, by, bw, bh in collision_boxes:
                bx1, by1 = bx + bw, by + bh
                if bx < cx1 and bx1 > cx0 and by < cy1 and by1 > cy0:
                    corridor_clear = False
                    issues.append(f"Collision box [{bx},{by},{bw},{bh}] blocks cave entrance corridor")
                    break

    return json.dumps({
        "valid": len(issues) == 0,
        "size": [w, h],
        "unique_colors": len(unique_rgb),
        "half_alpha_pixels": half_alpha,
        "orphan_pixels": orphans,
        "cyan_pixels": cyan,
        "portal_dark_ratio": portal_ratio,
        "corridor_clear": corridor_clear,
        "issues": issues,
    })


def _render_landmark(landmark_type: str, w: int, h: int, seed: int) -> tuple[list[tuple[str, Image.Image, int]], Image.Image, dict]:
    from .detail import _quantized_sel_out

    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    top = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bp, mp, tp = base.load(), mid.load(), top.load()
    bd, md, td = ImageDraw.Draw(base), ImageDraw.Draw(mid), ImageDraw.Draw(top)

    wood = _ramp("madeira")
    tabua = _ramp("tabua")
    pedra = _ramp("pedra")
    ferro = _ramp("ferro")
    fogo = _ramp("fogo")
    fol = _ramp("folha")
    linho = _ramp("linho")
    palha = _ramp("palha")
    app = _ramp("apple_red")
    pear = _ramp("pear_gold")
    car = _ramp("carrot_orange")
    sangue = _ramp("sangue")
    blossom = [_rgba(c) for c in ("#3e1424", "#74223a", "#b03a52", "#dc6476", "#f29ca8", "#ffd4da")]
    meta: dict = {}

    if landmark_type == "zarvia_blossom_tree":
        cx = w * 0.5
        _draw_trunk(bp, w, h, cx, int(h * 0.44), h - 3, 6.5, 11.5, seed, wood)
        bd.line([(cx, h * 0.60), (cx - 22, h * 0.36)], fill=wood[2], width=4)
        bd.line([(cx, h * 0.58), (cx + 22, h * 0.34)], fill=wood[1], width=4)
        for n, q in enumerate([(cx, h * 0.38, w * 0.38, h * 0.19, -1.0), (cx - 24, h * 0.40, w * 0.22, h * 0.15, -0.7), (cx + 24, h * 0.40, w * 0.22, h * 0.15, -0.9)]):
            _draw_ell_shaded(mp, w, h, q[0], q[1], q[2], q[3], blossom, seed + n, q[4])
        for n, q in enumerate([(cx - 16, h * 0.27, w * 0.24, h * 0.16, 0.1), (cx + 16, h * 0.27, w * 0.24, h * 0.15, -0.2), (cx, h * 0.16, w * 0.25, h * 0.14, 0.7), (cx - 22, h * 0.19, w * 0.14, h * 0.10, 0.9)]):
            _draw_ell_shaded(tp, w, h, q[0], q[1], q[2], q[3], blossom, seed + 20 + n, q[4])
        # Fallen petals clustered around roots (always >= 2px connected)
        for px_c, py_c in [(cx - 22, h - 10), (cx - 12, h - 7), (cx + 14, h - 8), (cx + 24, h - 12)]:
            td.rectangle([int(px_c), int(py_c), int(px_c + 2), int(py_c + 1)], fill=blossom[4])
            tp[int(px_c), int(py_c)] = blossom[5]
        meta["recommended_box"] = [26, 12]
        meta["sway"] = True

    elif landmark_type == "dwarf_forge":
        # Stone forge hearth with chimney & roaring amber fire
        bd.rectangle([14, 34, 66, h - 6], fill=pedra[2])
        for row_y in range(34, h - 6, 8):
            off = 6 if (row_y // 8) % 2 else 0
            for sx in range(14 + off, 66, 14):
                bd.rectangle([sx, row_y, min(65, sx + 12), min(h - 7, row_y + 6)], fill=pedra[3 if (sx + row_y) % 2 == 0 else 2])
                bd.line([(sx, row_y), (min(65, sx + 12), row_y)], fill=pedra[4], width=1)
        # Chimney stack
        bd.rectangle([28, 8, 52, 36], fill=pedra[2])
        bd.rectangle([24, 6, 56, 12], fill=pedra[4])
        bd.rectangle([32, 8, 48, 10], fill=(16, 14, 22, 255))
        # Arched forge mouth with roaring amber-gold embers
        md.ellipse([24, 46, 56, 76], fill=(14, 12, 18, 255))
        md.rectangle([24, 60, 56, h - 10], fill=(14, 12, 18, 255))
        md.ellipse([28, 56, 52, h - 11], fill=fogo[1])
        md.ellipse([31, 59, 49, h - 13], fill=fogo[3])
        md.ellipse([35, 62, 45, h - 16], fill=fogo[5])
        # Glowing hearth lip
        bd.rectangle([20, h - 12, 60, h - 6], fill=pedra[3])
        # Anvil on oak stump (right foreground)
        bd.rectangle([74, 58, 92, h - 6], fill=wood[3])
        bd.rectangle([74, 58, 77, h - 6], fill=wood[4])
        td.rectangle([70, 50, 96, 58], fill=ferro[3])
        td.polygon([(66, 48), (74, 44), (92, 44), (102, 48), (94, 52), (72, 52)], fill=ferro[4])
        td.line([(72, 44), (92, 44)], fill=ferro[5], width=1)
        # Quench barrel (wooden staves + dark slate water, NO mana cyan)
        bd.ellipse([82, 24, 104, 44], fill=wood[2])
        bd.ellipse([82, 24, 104, 34], fill=wood[4])
        bd.ellipse([85, 26, 101, 32], fill=_rgba("#263856"))
        md.line([(82, 37), (104, 37)], fill=ferro[2], width=2)
        meta["recommended_box"] = [84, 28]
        meta["light"] = ["#ff8e3c", 145, 1.15, -34]

    elif landmark_type == "harvest_market_stall":
        # Timber booth legs & wooden plank counter
        for px_c in (12, w - 18):
            bd.rectangle([px_c, 22, px_c + 6, h - 5], fill=wood[3])
            bd.line([(px_c, 22), (px_c, h - 5)], fill=wood[4], width=1)
        bd.rectangle([10, 56, w - 11, h - 6], fill=tabua[2])
        for sy in range(56, h - 6, 7):
            bd.line([(10, sy), (w - 11, sy)], fill=tabua[3 if sy == 56 else 1], width=1)
        bd.rectangle([8, 52, w - 9, 57], fill=tabua[4])
        # Produce overflowing on counter: apples, pears, pumpkins, cabbages, carrots, wheat
        for idx, (ox, rmp) in enumerate([(22, app), (42, pear), (62, car), (82, fol), (102, app)]):
            _draw_ell_shaded(mp, w, h, ox, 49, 8.0, 5.5, rmp, seed + idx, 0.4, jag=0.04)
            _draw_ell_shaded(mp, w, h, ox - 3, 46, 3.6, 3.2, rmp, seed + 10 + idx, 0.8, jag=0.02)
        # Striped crimson & linen pitched awning
        for x in range(6, w - 6):
            stripe = ((x - 6) // 10) % 2 == 0
            rmp_s = sangue if stripe else linho
            for y in range(10, 34):
                shade = 4.6 - (y - 10) * 0.08 - (0.6 if x > w * 0.65 else 0.0)
                tp[x, y] = _tone(rmp_s, shade)
            # Scalloped bottom valance
            drop = 4 if ((x - 6) % 10) in (2, 3, 4, 5, 6, 7) else 1
            for y in range(34, 34 + drop):
                tp[x, y] = rmp_s[2 if stripe else 3]
        # Warm hanging market lantern
        md.line([(w // 2, 34), (w // 2, 41)], fill=ferro[3], width=1)
        td.rectangle([w // 2 - 4, 41, w // 2 + 4, 50], fill=fogo[3])
        td.rectangle([w // 2 - 2, 43, w // 2 + 2, 48], fill=fogo[5])
        meta["recommended_box"] = [116, 26]
        meta["light"] = ["#ffc06a", 120, 0.85, -56]

    elif landmark_type == "ruin_mountain_portal":
        # Start from enterable cavern massif, then carve monumental ancient stone arch & runes
        m_layers, _m_merged, meta = _render_mountain("cavern_mountain", w, h, seed)
        base = m_layers[0][1].copy()
        mid = m_layers[1][1].copy()
        top = m_layers[2][1].copy()
        md = ImageDraw.Draw(mid)
        td = ImageDraw.Draw(top)
        cx = w // 2
        # Carved ancient stone pillars flanking the 56x56 walkable dark throat
        for px0 in (cx - 44, cx + 28):
            td.rectangle([px0, h - 72, px0 + 16, h - 3], fill=pedra[3])
            td.line([(px0, h - 72), (px0, h - 3)], fill=pedra[5], width=2)
            td.line([(px0 + 15, h - 72), (px0 + 15, h - 3)], fill=pedra[1], width=2)
            for ry in range(h - 66, h - 10, 12):
                td.line([(px0 + 2, ry), (px0 + 14, ry)], fill=pedra[1], width=1)
                td.rectangle([px0 + 6, ry + 3, px0 + 9, ry + 7], fill=pedra[4])
        # Stepped keystone lintel spanning over the dark mouth (kept clear below h-60!)
        td.rectangle([cx - 50, h - 84, cx + 50, h - 62], fill=pedra[3])
        td.line([(cx - 50, h - 84), (cx + 50, h - 84)], fill=pedra[5], width=2)
        td.rectangle([cx - 10, h - 90, cx + 10, h - 60], fill=pedra[4])
        # Carve weathered pale amber/bone rune glyph on keystone (zero cyan)
        td.line([(cx, h - 84), (cx, h - 68)], fill=_rgba("#c9b078"), width=2)
        td.line([(cx - 4, h - 78), (cx + 4, h - 78)], fill=_rgba("#c9b078"), width=2)
        # Re-enforce deep dark cavern throat strictly inside the carved arch
        md.rectangle([cx - 26, h - 59, cx + 26, h - 4], fill=(10, 9, 16, 255))
        meta["enterable"] = True

    if landmark_type != "ruin_mountain_portal":
        base = _apply_ink(base)
        mid = _apply_ink(mid)
        top = _apply_ink(top)
    merged = Image.alpha_composite(base, mid)
    merged = Image.alpha_composite(merged, top)
    merged = _remove_orphan_pixels(_binarize_alpha(merged))
    merged, _sel_l, _ = _quantized_sel_out(merged, light_dir="top_left", max_sel_buckets=5, preserve_eyes=True)
    merged = _quantize_to_budget(_remove_orphan_pixels(merged), 34)
    return [("landmark_base", base, 255), ("landmark_mid", mid, 255), ("landmark_top", top, 255)], merged, meta


@mcp.tool()
async def generate_landmark_structure(
    output_path: str,
    landmark_type: str = "dwarf_forge",
    width: int = 0,
    height: int = 0,
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a hero landmark structure (zarvia_blossom_tree, dwarf_forge, harvest_market_stall, ruin_mountain_portal)."""
    if landmark_type not in LANDMARK_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown landmark_type '{landmark_type}'. Choices: {LANDMARK_TYPES}"})
    defaults = {
        "zarvia_blossom_tree": (112, 122),
        "dwarf_forge": (112, 92),
        "harvest_market_stall": (128, 96),
        "ruin_mountain_portal": (240, 198),
    }
    dw, dh = defaults[landmark_type]
    w = int(width) if int(width) > 0 else dw
    h = int(height) if int(height) > 0 else dh
    layers, merged, meta = _render_landmark(landmark_type, w, h, int(seed))
    out = Path(output_path)
    _save_env_output(out, layers, merged, w, h, landmark_type, overwrite)
    return json.dumps({"ok": True, "output": str(out), "landmark_type": landmark_type, "size": [w, h], **meta})
