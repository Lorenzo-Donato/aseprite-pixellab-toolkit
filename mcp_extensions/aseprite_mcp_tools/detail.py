"""Fine Pixel Craft Engine — selective hue-shifted outlining (sel-out), directional form relief, jaggie cleanup, and quality scoring.

Pure-Pillow module enforcing strictly binary alpha (0 or 255) on pixel-art sprites.
"""
from __future__ import annotations

import json
import math
import tempfile
from collections import deque
from pathlib import Path

from PIL import Image

from .. import mcp
from ..core.storage import staged
from .anatomy import _create_layered_aseprite

_LIGHT_VECS: dict[str, tuple[float, float]] = {
    "top_left": (-0.7071, -0.7071),
    "top_right": (0.7071, -0.7071),
    "top": (0.0, -1.0),
    "front": (0.0, -0.25),
}


def _clamp_u8(v: float) -> int:
    if v <= 0.0:
        return 0
    if v >= 255.0:
        return 255
    return int(v + 0.5)


def _luma(r: int, g: int, b: int) -> float:
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _hue_shift(rgb: tuple[int, int, int], factor: float, warm: bool) -> tuple[int, int, int]:
    """Scale brightness with subtle warm (lit) or cool (shadow) hue-shift."""
    r, g, b = rgb
    if warm:
        nr = r * factor + (factor - 1.0) * 28.0
        ng = g * factor + (factor - 1.0) * 14.0
        nb = b * factor - (factor - 1.0) * 8.0
    else:
        nr = r * factor - (1.0 - factor) * 10.0
        ng = g * factor - (1.0 - factor) * 4.0
        nb = b * factor + (1.0 - factor) * 18.0
    return (_clamp_u8(nr), _clamp_u8(ng), _clamp_u8(nb))


def _sel_out_color(interior: tuple[int, int, int], lit_dot: float) -> tuple[int, int, int]:
    """Derive a hue-shifted selective outline color from its adjacent interior pixel."""
    # Lit side: lighter hue-shifted (~48% luma). Shadow side: deeper cool (~24% luma).
    if lit_dot > 0.25:
        factor = 0.50
    elif lit_dot > -0.15:
        factor = 0.36
    else:
        factor = 0.24
    r, g, b = interior
    # Cool-purple/blue bias on dark outlines prevents muddy grays/pure black.
    nr = r * factor + (1.0 - factor) * 12.0
    ng = g * factor + (1.0 - factor) * 8.0
    nb = b * factor + (1.0 - factor) * 22.0
    # Keep outline noticeably darker than the fill it borders.
    int_l = _luma(r, g, b)
    out_l = _luma(_clamp_u8(nr), _clamp_u8(ng), _clamp_u8(nb))
    if int_l > 24.0 and out_l > int_l * 0.62:
        s = (int_l * 0.55) / max(1.0, out_l)
        nr, ng, nb = nr * s, ng * s, nb * s
    return (_clamp_u8(nr), _clamp_u8(ng), _clamp_u8(nb))


def _is_outline_px(px, x: int, y: int, w: int, h: int) -> bool:
    if px[x, y][3] < 128:
        return False
    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + ox, y + oy
        if nx < 0 or ny < 0 or nx >= w or ny >= h or px[nx, ny][3] < 128:
            return True
    return False


def _color_dist(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def _analyze_image(img: Image.Image, cell_width: int = 0, cell_height: int = 0) -> dict:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    half_alpha = 0
    opaque_pixels = 0
    unique_rgb: set[tuple[int, int, int]] = set()
    orphan_pixels = 0
    jaggie_doubles = 0
    outline_total = 0
    sel_out_count = 0
    interior_lumas: list[float] = []
    interior_total = 0
    coherent_interior = 0

    cw = cell_width if cell_width > 0 else w
    ch = cell_height if cell_height > 0 else h

    for cy0 in range(0, h, ch):
        cy1 = min(h, cy0 + ch)
        for cx0 in range(0, w, cw):
            cx1 = min(w, cx0 + cw)
            for y in range(cy0, cy1):
                for x in range(cx0, cx1):
                    r, g, b, a = px[x, y]
                    if 0 < a < 255:
                        half_alpha += 1
                    if a < 128:
                        continue
                    opaque_pixels += 1
                    rgb = (r, g, b)
                    unique_rgb.add(rgb)

                    # Neighbor checks clipped to cell bounds
                    same_card = 0
                    same_diag = 0
                    has_trans_card = False
                    adj_interior: list[tuple[int, int, int]] = []
                    card_coords = ((1, 0), (-1, 0), (0, 1), (0, -1))
                    for ox, oy in card_coords:
                        nx, ny = x + ox, y + oy
                        if nx < cx0 or ny < cy0 or nx >= cx1 or ny >= cy1 or px[nx, ny][3] < 128:
                            has_trans_card = True
                        else:
                            nrgb = px[nx, ny][:3]
                            if nrgb == rgb:
                                same_card += 1
                            if not _is_outline_px(px, nx, ny, w, h):
                                adj_interior.append(nrgb)
                    for ox, oy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                        nx, ny = x + ox, y + oy
                        if cx0 <= nx < cx1 and cy0 <= ny < cy1 and px[nx, ny][3] >= 128:
                            if px[nx, ny][:3] == rgb:
                                same_diag += 1

                    if same_card == 0 and same_diag == 0 and opaque_pixels > 4:
                        orphan_pixels += 1

                    if has_trans_card:
                        outline_total += 1
                        # Check if outline pixel is tinted/hue-shifted from adjacent interior (not pure black/monochrome flat ink)
                        if adj_interior:
                            ref = adj_interior[0]
                            l_out = _luma(r, g, b)
                            l_int = _luma(*ref)
                            chroma_out = max(r, g, b) - min(r, g, b)
                            # Selective outline if noticeably tinted relative to fill OR darker-tinted derivative of fill
                            if l_out < l_int * 0.85 and (chroma_out >= 14 or _color_dist(rgb, (0, 0, 0)) > 26):
                                if _color_dist(rgb, (22, 16, 22)) > 16 and _color_dist(rgb, (0, 0, 0)) > 16:
                                    sel_out_count += 1
                        # Check L-double jaggie corner
                        up_o = (y - 1 >= cy0 and px[x, y - 1][3] >= 128 and _is_outline_px(px, x, y - 1, w, h))
                        dn_o = (y + 1 < cy1 and px[x, y + 1][3] >= 128 and _is_outline_px(px, x, y + 1, w, h))
                        lt_o = (x - 1 >= cx0 and px[x - 1, y][3] >= 128 and _is_outline_px(px, x - 1, y, w, h))
                        rt_o = (x + 1 < cx1 and px[x + 1, y][3] >= 128 and _is_outline_px(px, x + 1, y, w, h))
                        if (up_o and lt_o and x + 1 < cx1 and y + 1 < cy1 and px[x + 1, y + 1][3] < 128) or \
                           (up_o and rt_o and x - 1 >= cx0 and y + 1 < cy1 and px[x - 1, y + 1][3] < 128) or \
                           (dn_o and lt_o and x + 1 < cx1 and y - 1 >= cy0 and px[x + 1, y - 1][3] < 128) or \
                           (dn_o and rt_o and x - 1 >= cx0 and y - 1 >= cy0 and px[x - 1, y - 1][3] < 128):
                            jaggie_doubles += 1
                    else:
                        interior_total += 1
                        interior_lumas.append(_luma(r, g, b))
                        if same_card >= 2:
                            coherent_interior += 1

    if interior_lumas:
        sl = sorted(interior_lumas)
        p5 = sl[max(0, int(len(sl) * 0.05))]
        p95 = sl[min(len(sl) - 1, int(len(sl) * 0.95))]
        val_range = p95 - p5
    else:
        val_range = 0.0

    sel_out_ratio = (sel_out_count / outline_total) if outline_total > 0 else 0.0
    cluster_cohesion = (coherent_interior / interior_total) if interior_total > 0 else 1.0
    orphan_ratio = (orphan_pixels / opaque_pixels) if opaque_pixels > 0 else 0.0
    jaggie_ratio = (jaggie_doubles / outline_total) if outline_total > 0 else 0.0

    # Composite craft_score (0..100)
    score = 0.0
    # 1. Binary alpha health (20 pts)
    score += 20.0 if half_alpha == 0 else max(0.0, 20.0 - min(20.0, half_alpha * 2.0))
    # 2. Cluster cohesion (20 pts)
    score += 20.0 * min(1.0, cluster_cohesion / 0.72)
    # 3. Value contrast range (25 pts) — ideal 55..190
    if val_range >= 55.0:
        score += 25.0
    else:
        score += 25.0 * max(0.0, val_range / 55.0)
    # 4. Selective outlining (20 pts)
    score += 20.0 * min(1.0, sel_out_ratio / 0.55)
    # 5. Low orphan noise & low jaggies (15 pts)
    noise_pen = min(10.0, orphan_ratio * 120.0)
    jag_pen = min(5.0, jaggie_ratio * 18.0)
    score += max(0.0, 15.0 - noise_pen - jag_pen)
    score = round(max(0.0, min(100.0, score)), 2)

    suggestions: list[str] = []
    if half_alpha > 0:
        suggestions.append(f"Enforce binary alpha (0/255): {half_alpha} semi-transparent pixels found.")
    if val_range < 45.0:
        suggestions.append("Increase internal form shading/value range (currently flat fill).")
    if sel_out_ratio < 0.35:
        suggestions.append("Apply selective hue-shifted outlining (sel-out) on lit edges.")
    if orphan_ratio > 0.04:
        suggestions.append(f"Reduce isolated orphan noise pixels ({orphan_pixels}).")
    if jaggie_doubles > 6:
        suggestions.append(f"Clean L-double stair-step outline jaggies ({jaggie_doubles}).")

    valid = (half_alpha == 0) and (score >= 45.0) and (opaque_pixels > 0)
    return {
        "valid": valid,
        "craft_score": score,
        "metrics": {
            "opaque_pixels": opaque_pixels,
            "unique_colors": len(unique_rgb),
            "half_alpha_total": half_alpha,
            "orphan_pixels": orphan_pixels,
            "jaggie_doubles": jaggie_doubles,
            "outline_pixels": outline_total,
            "sel_out_ratio": round(sel_out_ratio, 4),
            "value_contrast_range": round(val_range, 2),
            "cluster_cohesion": round(cluster_cohesion, 4),
        },
        "suggestions": suggestions,
    }


def _find_preserved_details(px, w: int, h: int, outline_mask: set[tuple[int, int]]) -> set[tuple[int, int]]:
    """Detect small high-contrast eye/clasp/specular clusters so form shading never blurs them."""
    keep: set[tuple[int, int]] = set()
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if px[x, y][3] < 128 or (x, y) in outline_mask:
                continue
            r, g, b, _ = px[x, y]
            l_cur = _luma(r, g, b)
            neigh_l = []
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if px[x + ox, y + oy][3] >= 128:
                    neigh_l.append(_luma(*px[x + ox, y + oy][:3]))
            if not neigh_l:
                continue
            avg_l = sum(neigh_l) / len(neigh_l)
            # Tiny dark eye/pupil or tiny bright sparkle/clasp rivet
            if (l_cur < 55 and avg_l > 110) or (l_cur > 215 and avg_l < 155):
                keep.add((x, y))
    return keep


def _refine_image(
    src: Image.Image,
    light_dir: str = "top_left",
    outline_mode: str = "selective",
    form_shading: float = 0.35,
    cleanup_jaggies: bool = True,
    preserve_eyes: bool = True,
) -> tuple[Image.Image, Image.Image, Image.Image, dict]:
    """Return (refined_rgba, sel_out_layer, highlight_layer, stats)."""
    rgba = src.convert("RGBA")
    w, h = rgba.size
    # Strictly binarize alpha first.
    bin_a = rgba.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    rgba.putalpha(bin_a)

    px = rgba.load()
    lx, ly = _LIGHT_VECS.get(light_dir, _LIGHT_VECS["top_left"])

    outline_mask: set[tuple[int, int]] = set()
    for y in range(h):
        for x in range(w):
            if _is_outline_px(px, x, y, w, h):
                outline_mask.add((x, y))

    preserved = _find_preserved_details(px, w, h, outline_mask) if preserve_eyes else set()

    out = rgba.copy()
    opx = out.load()
    sel_out_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hl_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    slp = sel_out_layer.load()
    hlp = hl_layer.load()

    shaded_count = 0
    sel_out_changed = 0
    jaggies_cleaned = 0

    # Pass 1: Directional 3-tone internal form relief on flat-filled connected interior regions.
    if form_shading > 0.0:
        strength = max(0.0, min(0.85, float(form_shading)))
        visited: set[tuple[int, int]] = set()
        for y in range(h):
            for x in range(w):
                if (x, y) in visited or (x, y) in outline_mask or (x, y) in preserved:
                    continue
                if px[x, y][3] < 128:
                    continue
                base_col = px[x, y][:3]
                # BFS connected component of identical interior color
                comp: list[tuple[int, int]] = []
                q = deque([(x, y)])
                visited.add((x, y))
                while q:
                    cx, cy = q.popleft()
                    comp.append((cx, cy))
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + ox, cy + oy
                        if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                            if (nx, ny) not in outline_mask and (nx, ny) not in preserved:
                                if px[nx, ny][3] >= 128 and px[nx, ny][:3] == base_col:
                                    visited.add((nx, ny))
                                    q.append((nx, ny))
                # Apply directional 3-tone volume only on sufficiently broad flat fills.
                if len(comp) >= 6:
                    xs = [p[0] for p in comp]
                    ys = [p[1] for p in comp]
                    cx0 = sum(xs) / len(xs)
                    cy0 = sum(ys) / len(ys)
                    span = max(2.0, math.hypot(max(xs) - min(xs), max(ys) - min(ys)) * 0.5)
                    for px_x, px_y in comp:
                        proj = ((px_x - cx0) * lx + (px_y - cy0) * ly) / span
                        if proj >= 0.28:
                            new_col = _hue_shift(base_col, 1.0 + 0.34 * strength, warm=True)
                            opx[px_x, px_y] = (*new_col, 255)
                            hlp[px_x, px_y] = (*new_col, 255)
                            shaded_count += 1
                        elif proj <= -0.28:
                            new_col = _hue_shift(base_col, 1.0 - 0.32 * strength, warm=False)
                            opx[px_x, px_y] = (*new_col, 255)
                            shaded_count += 1

    # Pass 2: Selective hue-shifted outlining (sel-out).
    if outline_mode == "selective":
        for x, y in outline_mask:
            if (x, y) in preserved:
                continue
            adj_cols: list[tuple[int, int, int]] = []
            nx_sum = 0.0
            ny_sum = 0.0
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + ox, y + oy
                if nx < 0 or ny < 0 or nx >= w or ny >= h or opx[nx, ny][3] < 128:
                    nx_sum += ox
                    ny_sum += oy
                elif (nx, ny) not in outline_mask:
                    adj_cols.append(opx[nx, ny][:3])
            if not adj_cols:
                # Try diagonals if pixel only touches interior diagonally
                for ox, oy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                    nx, ny = x + ox, y + oy
                    if 0 <= nx < w and 0 <= ny < h and opx[nx, ny][3] >= 128 and (nx, ny) not in outline_mask:
                        adj_cols.append(opx[nx, ny][:3])
            if not adj_cols:
                continue
            avg_int = (
                int(round(sum(c[0] for c in adj_cols) / len(adj_cols))),
                int(round(sum(c[1] for c in adj_cols) / len(adj_cols))),
                int(round(sum(c[2] for c in adj_cols) / len(adj_cols))),
            )
            mag = max(1e-5, math.hypot(nx_sum, ny_sum))
            lit_dot = (nx_sum / mag) * lx + (ny_sum / mag) * ly
            sc = _sel_out_color(avg_int, lit_dot)
            opx[x, y] = (*sc, 255)
            slp[x, y] = (*sc, 255)
            sel_out_changed += 1

    # Pass 3: Safe L-double jaggie cleanup (only remove outer redundant corner when interior remains enclosed).
    if cleanup_jaggies:
        candidates: list[tuple[int, int]] = []
        for x, y in outline_mask:
            if x <= 0 or y <= 0 or x >= w - 1 or y >= h - 1:
                continue
            # A removable outer L-double pixel touches NO non-outline interior pixels on cardinal sides,
            # and touches exactly 2 orthogonal outline neighbors forming a 90° bend around an interior diagonal.
            card_int = any(
                (x + ox, y + oy) not in outline_mask and opx[x + ox, y + oy][3] >= 128
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            )
            if card_int:
                continue
            up = (x, y - 1) in outline_mask
            dn = (x, y + 1) in outline_mask
            lt = (x - 1, y) in outline_mask
            rt = (x + 1, y) in outline_mask
            if (up + dn + lt + rt) == 2 and not (up and dn) and not (lt and rt):
                candidates.append((x, y))
        for cx, cy in candidates:
            opx[cx, cy] = (0, 0, 0, 0)
            slp[cx, cy] = (0, 0, 0, 0)
            jaggies_cleaned += 1

    stats = {
        "shaded_pixels": shaded_count,
        "sel_out_pixels": sel_out_changed,
        "jaggies_cleaned": jaggies_cleaned,
        "preserved_detail_pixels": len(preserved),
    }
    return out, sel_out_layer, hl_layer, stats


@mcp.tool()
async def analyze_pixel_craft_quality(
    filename: str,
    cell_width: int = 0,
    cell_height: int = 0,
) -> str:
    """Analyze fine pixel-art craft quality: sel-out ratio, cluster cohesion, value contrast, jaggies, orphans, and binary alpha."""
    p = Path(filename)
    if not p.is_file():
        return json.dumps({"valid": False, "error": f"File not found: {filename}"})
    with Image.open(p) as im:
        rep = _analyze_image(im, cell_width=cell_width, cell_height=cell_height)
    rep["file"] = str(p)
    return json.dumps(rep)


@mcp.tool()
async def refine_pixel_craft(
    input_png: str,
    output_filename: str,
    light_dir: str = "top_left",
    outline_mode: str = "selective",
    form_shading: float = 0.35,
    cleanup_jaggies: bool = True,
    preserve_eyes: bool = True,
    overwrite: bool = False,
) -> str:
    """Refine a pixel-art sprite with selective hue-shifted outlining (sel-out), directional 3-tone form relief, and safe jaggie cleanup.

    Preserves strictly binary alpha (0 or 255) and exports either PNG or a 3-layer editable .aseprite file.
    """
    src_p = Path(input_png)
    if not src_p.is_file():
        return json.dumps({"ok": False, "error": f"Input file not found: {input_png}"})
    with Image.open(src_p) as im:
        src = im.convert("RGBA")

    before = _analyze_image(src)
    refined, sel_out_layer, hl_layer, stats = _refine_image(
        src,
        light_dir=light_dir,
        outline_mode=outline_mode,
        form_shading=form_shading,
        cleanup_jaggies=cleanup_jaggies,
        preserve_eyes=preserve_eyes,
    )
    after = _analyze_image(refined)

    out = Path(output_filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p_base, p_sel, p_hl = tdir / "base.png", tdir / "sel.png", tdir / "hl.png"
            refined.save(p_base)
            sel_out_layer.save(p_sel)
            hl_layer.save(p_hl)
            _create_layered_aseprite(
                str(out),
                [
                    ("craft_refined", [p_base], 255),
                    ("sel_out_edges", [p_sel], 255),
                    ("highlight_pass", [p_hl], 255),
                ],
                refined.width,
                refined.height,
                1,
                [("craft", 1, 1)],
                None,
                overwrite,
            )
    else:
        with staged(out, overwrite) as tmp_out:
            refined.save(tmp_out, "PNG")

    return json.dumps({
        "ok": True,
        "output": str(out),
        "before_score": before["craft_score"],
        "after_score": after["craft_score"],
        "delta_score": round(after["craft_score"] - before["craft_score"], 2),
        "stats": stats,
        "before_metrics": before["metrics"],
        "after_metrics": after["metrics"],
    })
