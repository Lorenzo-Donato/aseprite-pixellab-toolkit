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
    max_colors: int = 0,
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
    if int(max_colors) > 0:
        refined, _ = _clean_silhouette_orphans(refined)
        refined = _quantize_palette_budget(refined, max_colors=int(max_colors))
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


def _silhouette_orphans(img: Image.Image) -> int:
    """Count opaque pixels with 0 opaque neighbors in their 8-neighborhood (matches arte_confere.py)."""
    w, h = img.size
    px = img.load()
    count = 0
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
                count += 1
    return count


def _clean_silhouette_orphans(img: Image.Image) -> tuple[Image.Image, int]:
    w, h = img.size
    out = img.copy()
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
    return out, len(kill)


def _count_stray_cyan(img: Image.Image) -> int:
    """Exact mirror of tools/arte_confere.py stray-cyan detector."""
    w, h = img.size
    px = img.load()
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


def _neutralize_stray_cyan(img: Image.Image) -> tuple[Image.Image, int]:
    w, h = img.size
    out = img.copy()
    px = out.load()
    fixed = 0
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            mx, mn = max(r, g, b), min(r, g, b)
            if mx > 90 and (mx - mn) > mx * 0.3 and g > r * 1.3 and b > r * 1.3 and abs(g - b) < mx * 0.22:
                px[x, y] = (min(255, int(r * 1.15) + 10), int(g * 0.84), min(255, b + 8), 255)
                fixed += 1
    return out, fixed


def _quantize_palette_budget(img: Image.Image, max_colors: int, preserve_coords: set[tuple[int, int]] | None = None) -> Image.Image:
    """Deterministically clamp opaque RGB colors to <= max_colors while preserving frequent & key detail tones."""
    w, h = img.size
    px = img.load()
    counts: dict[tuple[int, int, int], int] = {}
    forced: set[tuple[int, int, int]] = set()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 128:
                k = (r, g, b)
                counts[k] = counts.get(k, 0) + 1
                if preserve_coords and (x, y) in preserve_coords:
                    forced.add(k)
    if len(counts) <= max_colors:
        return img
    # Sort forced colors by frequency (at most half the budget) then fill with top global tones.
    keep_list: list[tuple[int, int, int]] = []
    for k in sorted(forced, key=lambda c: -counts[c])[: max(1, max_colors // 2)]:
        keep_list.append(k)
    for k, _ in sorted(counts.items(), key=lambda kv: -kv[1]):
        if len(keep_list) >= max_colors:
            break
        if k not in keep_list:
            keep_list.append(k)
    keep_set = set(keep_list)
    out = img.copy()
    op = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = op[x, y]
            if a < 128:
                op[x, y] = (0, 0, 0, 0)
            elif (r, g, b) not in keep_set:
                best = min(keep_list, key=lambda c: (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2)
                op[x, y] = (*best, 255)
    return out


def _quantized_sel_out(
    src: Image.Image,
    light_dir: str = "top_left",
    max_sel_buckets: int = 6,
    preserve_eyes: bool = True,
) -> tuple[Image.Image, Image.Image, int]:
    """Apply selective hue-shifted outlining snapped into <= max_sel_buckets shared tones to prevent color bloat."""
    w, h = src.size
    px = src.load()
    lx, ly = _LIGHT_VECS.get(light_dir, _LIGHT_VECS["top_left"])
    outline_mask: set[tuple[int, int]] = set()
    for y in range(h):
        for x in range(w):
            if _is_outline_px(px, x, y, w, h):
                outline_mask.add((x, y))
    preserved = _find_preserved_details(px, w, h, outline_mask) if preserve_eyes else set()

    raw_tones: dict[tuple[int, int], tuple[int, int, int]] = {}
    freq: dict[tuple[int, int, int], int] = {}
    for x, y in outline_mask:
        if (x, y) in preserved:
            continue
        adj_cols: list[tuple[int, int, int]] = []
        nx_sum = 0.0
        ny_sum = 0.0
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + ox, y + oy
            if nx < 0 or ny < 0 or nx >= w or ny >= h or px[nx, ny][3] < 128:
                nx_sum += ox
                ny_sum += oy
            elif (nx, ny) not in outline_mask:
                adj_cols.append(px[nx, ny][:3])
        if not adj_cols:
            for ox, oy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = x + ox, y + oy
                if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] >= 128 and (nx, ny) not in outline_mask:
                    adj_cols.append(px[nx, ny][:3])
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
        # Ensure bucket stays noticeably tinted relative to flat #161016 / #000000 ink
        if _color_dist(sc, (22, 16, 22)) <= 18 or _color_dist(sc, (0, 0, 0)) <= 28:
            sc = (_clamp_u8(sc[0] * 1.15 + 14), _clamp_u8(sc[1] * 1.1 + 10), _clamp_u8(sc[2] * 1.25 + 24))
        # Snap to coarse 8-step RGB grid to encourage sharing
        snapped = (
            min(255, ((sc[0] + 4) // 8) * 8),
            min(255, ((sc[1] + 4) // 8) * 8),
            min(255, ((sc[2] + 4) // 8) * 8),
        )
        raw_tones[(x, y)] = snapped
        freq[snapped] = freq.get(snapped, 0) + 1

    if not raw_tones:
        return src.copy(), Image.new("RGBA", (w, h), (0, 0, 0, 0)), 0
    buckets = [c for c, _ in sorted(freq.items(), key=lambda kv: -kv[1])[: max(1, max_sel_buckets)]]
    out = src.copy()
    op = out.load()
    sel_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    slp = sel_layer.load()
    changed = 0
    for (x, y), tc in raw_tones.items():
        bc = tc if tc in buckets else min(buckets, key=lambda c: _color_dist(tc, c))
        op[x, y] = (*bc, 255)
        slp[x, y] = (*bc, 255)
        changed += 1
    return out, sel_layer, changed


def _nitpick_cell(
    cell: Image.Image,
    max_colors: int,
    light_dir: str,
    allow_cyan: bool,
    target_score: float,
    max_passes: int,
) -> tuple[Image.Image, Image.Image, Image.Image, dict]:
    cur = cell.convert("RGBA")
    cur.putalpha(cur.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
    before = _analyze_image(cur)
    best_img = cur
    best_sel = Image.new("RGBA", cur.size, (0, 0, 0, 0))
    best_hl = Image.new("RGBA", cur.size, (0, 0, 0, 0))
    best_score = before["craft_score"]
    sins_fixed: list[str] = []
    passes_applied = 0

    for _p in range(max(1, max_passes)):
        cand = best_img.copy()
        cand.putalpha(cand.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
        had_half = before["metrics"]["half_alpha_total"] > 0
        cand, orph_n = _clean_silhouette_orphans(cand)
        if orph_n > 0:
            sins_fixed.append(f"removed_{orph_n}_orphans")
        cyan_n = 0
        if not allow_cyan:
            cand, cyan_n = _neutralize_stray_cyan(cand)
            if cyan_n > 0:
                sins_fixed.append(f"neutralized_{cyan_n}_cyan")
        # Mild directional form relief ONLY when value range is flat
        cur_val = _analyze_image(cand)["metrics"]["value_contrast_range"]
        if cur_val < 75.0:
            cand, _sl0, hl_layer, _st = _refine_image(
                cand, light_dir=light_dir, outline_mode="none", form_shading=0.22, cleanup_jaggies=True, preserve_eyes=True,
            )
            sins_fixed.append("form_relief_pass")
        else:
            hl_layer = Image.new("RGBA", cand.size, (0, 0, 0, 0))
            cand, _sl0, _hl0, st = _refine_image(
                cand, light_dir=light_dir, outline_mode="none", form_shading=0.0, cleanup_jaggies=True, preserve_eyes=True,
            )
            if st["jaggies_cleaned"] > 0:
                sins_fixed.append(f"cleaned_{st['jaggies_cleaned']}_jaggies")

        cand_colors = len({cand.load()[x, y][:3] for y in range(cand.height) for x in range(cand.width) if cand.load()[x, y][3] >= 128})
        sel_budget = max(2, min(6, max_colors - max(4, min(cand_colors, max_colors - 3))))
        if sel_budget >= 2:
            cand, sel_layer, sel_n = _quantized_sel_out(cand, light_dir=light_dir, max_sel_buckets=sel_budget, preserve_eyes=True)
            if sel_n > 0:
                sins_fixed.append(f"quantized_sel_out_{sel_budget}b")
        else:
            sel_layer = Image.new("RGBA", cand.size, (0, 0, 0, 0))

        # Re-clean any orphan created by jaggie deletion & enforce strict palette clamp
        cand, orph2 = _clean_silhouette_orphans(cand)
        if orph2 > 0:
            sins_fixed.append(f"post_cleaned_{orph2}_orphans")
        if max_colors > 0:
            cand = _quantize_palette_budget(cand, max_colors=max_colors)

        # Ensure hard invariants & rollback guard
        cand_rep = _analyze_image(cand)
        cand_score = cand_rep["craft_score"]
        best_colors = _analyze_image(best_img)["metrics"]["unique_colors"]
        fixed_hard = (
            had_half
            or orph_n > 0
            or cyan_n > 0
            or (max_colors > 0 and best_colors > max_colors and cand_rep["metrics"]["unique_colors"] <= max_colors)
        )
        if cand_score >= best_score or fixed_hard:
            best_img = cand
            best_sel = sel_layer
            best_hl = hl_layer
            best_score = cand_score
            passes_applied += 1
        if best_score >= target_score and _silhouette_orphans(best_img) == 0 and (allow_cyan or _count_stray_cyan(best_img) == 0):
            break

    # Final hard safety clamp on palette budget
    if max_colors > 0:
        best_img = _quantize_palette_budget(best_img, max_colors=max_colors)
    best_img, _ = _clean_silhouette_orphans(best_img)
    return best_img, best_sel, best_hl, {"passes_applied": passes_applied, "sins_fixed": sorted(set(sins_fixed))}


@mcp.tool()
async def nitpick_refine_loop(
    input_png: str,
    output_filename: str,
    max_colors: int = 32,
    target_score: float = 88.0,
    light_dir: str = "top_left",
    allow_cyan: bool = False,
    cell_width: int = 0,
    cell_height: int = 0,
    max_passes: int = 2,
    overwrite: bool = False,
) -> str:
    """Guarded multi-pass Nitpick refinement loop enforcing palette budget, sel-out, 0 orphans, 0 stray cyan, and binary alpha."""
    src_p = Path(input_png)
    if not src_p.is_file():
        return json.dumps({"ok": False, "error": f"Input file not found: {input_png}"})
    with Image.open(src_p) as raw:
        src = raw.convert("RGBA")

    before = _analyze_image(src, cell_width=cell_width, cell_height=cell_height)
    before_orphans = _silhouette_orphans(src)
    before_cyan = _count_stray_cyan(src)

    w, h = src.size
    cw = int(cell_width) if cell_width and cell_width > 0 else w
    ch = int(cell_height) if cell_height and cell_height > 0 else h

    out_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sel_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hl_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    all_sins: set[str] = set()
    total_passes = 0

    for cy0 in range(0, h, ch):
        for cx0 in range(0, w, cw):
            cell = src.crop((cx0, cy0, min(w, cx0 + cw), min(h, cy0 + ch)))
            if cell.getchannel("A").getbbox() is None:
                continue
            r_cell, r_sel, r_hl, info = _nitpick_cell(
                cell,
                max_colors=int(max_colors),
                light_dir=light_dir,
                allow_cyan=bool(allow_cyan),
                target_score=float(target_score),
                max_passes=int(max_passes),
            )
            out_img.alpha_composite(r_cell, (cx0, cy0))
            sel_img.alpha_composite(r_sel, (cx0, cy0))
            hl_img.alpha_composite(r_hl, (cx0, cy0))
            all_sins.update(info["sins_fixed"])
            total_passes = max(total_passes, info["passes_applied"])

    # Sheet-level hard clamp so multi-cell spritesheets never exceed max_colors globally
    if max_colors > 0:
        out_img = _quantize_palette_budget(out_img, max_colors=int(max_colors))
    out_img, _ = _clean_silhouette_orphans(out_img)

    after = _analyze_image(out_img, cell_width=cell_width, cell_height=cell_height)
    after_orphans = _silhouette_orphans(out_img)
    after_cyan = _count_stray_cyan(out_img)

    out = Path(output_filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            pb, ps, ph = tdir / "b.png", tdir / "s.png", tdir / "h.png"
            out_img.save(pb)
            sel_img.save(ps)
            hl_img.save(ph)
            _create_layered_aseprite(
                str(out),
                [("nitpick_refined", [pb], 255), ("sel_out_edges", [ps], 255), ("highlight_pass", [ph], 255)],
                w, h, 1, [("nitpick", 1, 1)], None, overwrite,
            )
    else:
        with staged(out, overwrite) as tmp_out:
            out_img.save(tmp_out, "PNG")

    valid = (
        after["metrics"]["half_alpha_total"] == 0
        and after_orphans == 0
        and (bool(allow_cyan) or after_cyan == 0)
        and (max_colors <= 0 or after["metrics"]["unique_colors"] <= int(max_colors))
    )
    return json.dumps({
        "ok": True,
        "valid": valid,
        "output": str(out),
        "before_score": before["craft_score"],
        "after_score": after["craft_score"],
        "delta_score": round(after["craft_score"] - before["craft_score"], 2),
        "before_colors": before["metrics"]["unique_colors"],
        "after_colors": after["metrics"]["unique_colors"],
        "before_silhouette_orphans": before_orphans,
        "silhouette_orphans": after_orphans,
        "before_cyan_pixels": before_cyan,
        "cyan_pixels": after_cyan,
        "passes_applied": total_passes,
        "sins_fixed": sorted(all_sins),
        "before_metrics": before["metrics"],
        "after_metrics": after["metrics"],
    })
