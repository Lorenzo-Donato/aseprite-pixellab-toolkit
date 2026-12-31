"""Hair QA, Multi-Strand Enhancer & 3D Volumetric Complex Hairstyle Generator for aseprite-mcp.

Engine-neutral pure-Pillow module matching Alikhann's exact 8-direction 56x56 head specification
(448x56 RGBA strip, MID=(28,28), order S/SE/E/NE/N/NW/W/SW, camera tilt TY=0.34, TZ=0.94):
  - `audit_hair_strip`: detects flat helmet blobs, low tone depth, floating specks, static 2D cutouts,
    edge bleed, half-alpha, non-grayscale pixels, and mirror asymmetry -> computes `hair_score` (0-100).
  - `enhance_hair_strands`: non-destructively carves oriented hair-strand grooves, adds an anisotropic
    crown sheen highlight, adds subtle tapered flyaway tips, and cleans detached specks.
  - `generate_complex_hair`: pure-Python 3D z-buffer skull/neck volumetric hair renderer producing
    10 intricate, organic dark-fantasy hairstyles across all 8 directions with perfect occlusion.
"""
from __future__ import annotations

import json
import math
import tempfile
from collections import deque
from pathlib import Path

from PIL import Image, ImageOps

from .. import mcp
from ..core.storage import staged
from .anatomy import _create_layered_aseprite

DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
MIRROR_PAIRS_8 = ((1, 7, "SE_SW"), (2, 6, "E_W"), (3, 5, "NE_NW"))
GRAY_RAMP = (30, 74, 104, 140, 178, 220, 250)
INTERIOR_RAMP = (74, 104, 140, 178, 220, 250)

# Match tools/cabelos.py 3D camera projection exactly for seamless head-layer fit!
TY, TZ = 0.34, 0.94
HEAD_CY = 26.5
HEAD_RX, HEAD_RY, HEAD_RZ = 5.3, 5.7, 6.3

COMPLEX_HAIRS = (
    "cab_tranca_coroa",
    "cab_valquiria",
    "cab_ondas_cascata",
    "cab_dreads_aneis",
    "cab_cavalheiro_longo",
    "cab_coque_trancado",
    "cab_cortado_selvagem",
    "cab_cacheados_volumosos",
    "cab_tranca_lateral_longa",
    "cab_pagem_runico",
)

ASYMMETRIC_HAIRS = {"cab_tranca_lateral_longa", "cab_cortado_selvagem"}


def _noise(*k: float) -> float:
    v = math.sin(sum(a * b for a, b in zip(k, (12.9898, 78.233, 37.719, 4.581)))) * 43758.5453
    return v - math.floor(v)


def _snap_interior_gray(v: float) -> int:
    best = INTERIOR_RAMP[0]
    bd = abs(v - best)
    for g in INTERIOR_RAMP[1:]:
        d = abs(v - g)
        if d < bd:
            bd = d
            best = g
    return best


def _luma(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _iou_alpha(a_im: Image.Image, b_im: Image.Image, mirror_b: bool = False) -> float:
    aa = a_im.convert("RGBA").getchannel("A")
    bb = (ImageOps.mirror(b_im.convert("RGBA")) if mirror_b else b_im.convert("RGBA")).getchannel("A")
    da = aa.tobytes()
    db = bb.tobytes()
    inter = union = 0
    for va, vb in zip(da, db):
        on_a = va >= 128
        on_b = vb >= 128
        if on_a or on_b:
            union += 1
            if on_a and on_b:
                inter += 1
    return (inter / union) if union else 1.0


def _cell_components(cell: Image.Image) -> list[list[tuple[int, int]]]:
    w, h = cell.size
    px = cell.load()
    seen: set[tuple[int, int]] = set()
    comps: list[list[tuple[int, int]]] = []
    for y in range(h):
        for x in range(w):
            if (x, y) in seen or px[x, y][3] < 128:
                continue
            comp: list[tuple[int, int]] = []
            q = deque([(x, y)])
            seen.add((x, y))
            while q:
                cx, cy = q.popleft()
                comp.append((cx, cy))
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    nx, ny = cx + ox, cy + oy
                    if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and px[nx, ny][3] >= 128:
                        seen.add((nx, ny))
                        q.append((nx, ny))
            comps.append(comp)
    return comps


def _is_outline(px, x: int, y: int, w: int, h: int) -> bool:
    if px[x, y][3] < 128:
        return False
    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nx, ny = x + ox, y + oy
        if nx < 0 or ny < 0 or nx >= w or ny >= h or px[nx, ny][3] < 128:
            return True
    return False


def _audit_cells(
    cells: list[Image.Image],
    check_grayscale: bool = True,
    check_symmetry: bool = True,
    allow_asymmetric: bool = False,
) -> dict:
    cs = cells[0].width
    half_alpha = 0
    edge_bleed_dirs: list[int] = []
    non_gray = 0
    detached_specks = 0
    interior_total = 0
    flat_blob_px = 0
    strand_rhythm_px = 0
    interior_tones: set[int] = set()
    crown_sheen_hits = 0
    face_obstruction = 0
    non_empty = 0

    for idx, cell in enumerate(cells):
        px = cell.load()
        has_any = False
        bleed = False
        ys_on: list[int] = []
        sheen_here = False
        for y in range(cs):
            for x in range(cs):
                r, g, b, a = px[x, y]
                if 0 < a < 255:
                    half_alpha += 1
                if a < 128:
                    continue
                has_any = True
                ys_on.append(y)
                if x < 2 or y < 2 or x >= cs - 2 or y >= cs - 2:
                    bleed = True
                if check_grayscale and not (r == g == b):
                    non_gray += 1
                if not _is_outline(px, x, y, cs, cs):
                    interior_total += 1
                    lum = int(round(_luma((r, g, b))))
                    interior_tones.add(lum // 18)
                    same_c = 0
                    diff_c = 0
                    for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + ox, y + oy
                        if 0 <= nx < cs and 0 <= ny < cs and px[nx, ny][3] >= 128:
                            if not _is_outline(px, nx, ny, cs, cs):
                                nlum = int(round(_luma(px[nx, ny][:3])))
                                if abs(nlum - lum) <= 10:
                                    same_c += 1
                                else:
                                    diff_c += 1
                    if same_c == 4:
                        flat_blob_px += 1
                    if diff_c >= 1:
                        strand_rhythm_px += 1
                    if lum >= 205:
                        sheen_here = True
                if idx == 0 and (cs // 2 - 2) <= x <= (cs // 2 + 2) and (cs // 2 - 2) <= y <= (cs // 2 + 1):
                    face_obstruction += 1
        if has_any:
            non_empty += 1
            if sheen_here:
                crown_sheen_hits += 1
        if bleed:
            edge_bleed_dirs.append(idx)
        comps = _cell_components(cell)
        if len(comps) > 1:
            max_len = max(len(c) for c in comps)
            for c in comps:
                if len(c) <= 2 and len(c) < max_len:
                    detached_specks += 1

    flat_ratio = (flat_blob_px / interior_total) if interior_total else 0.0
    rhythm_ratio = (strand_rhythm_px / interior_total) if interior_total else 0.0
    tone_levels = len(interior_tones)
    has_crown_sheen = crown_sheen_hits >= max(1, non_empty // 2)

    rot_se = 1.0 - _iou_alpha(cells[0], cells[2]) if len(cells) == 8 else 0.0
    rot_sn = 1.0 - _iou_alpha(cells[0], cells[4]) if len(cells) == 8 else 0.0

    sym_scores: dict[str, float] = {}
    asym_bad = False
    if check_symmetry and len(cells) == 8:
        for ia, ib, lbl in MIRROR_PAIRS_8:
            sc = round(_iou_alpha(cells[ia], cells[ib], mirror_b=True), 4)
            sym_scores[lbl] = sc
            if not allow_asymmetric and sc < 0.70:
                asym_bad = True

    flags: list[str] = []
    if half_alpha > 0:
        flags.append("half_alpha")
    if check_grayscale and non_gray > 0:
        flags.append("non_grayscale")
    if edge_bleed_dirs:
        flags.append("edge_bleed")
    if interior_total >= 24 and flat_ratio > 0.30:
        flags.append("flat_helmet_blob")
    if interior_total >= 16 and tone_levels < 4:
        flags.append("low_tone_depth")
    if detached_specks > 0:
        flags.append("detached_floating_specks")
    if non_empty == 8 and (rot_se < 0.06 and rot_sn < 0.06):
        flags.append("static_2d_cutout")
    if asym_bad:
        flags.append("asymmetric_mirror")

    # Composite hair_score (0..100)
    score = 0.0
    # Binary alpha + grayscale + margin health (20 pts)
    score += 10.0 if half_alpha == 0 else 0.0
    score += 5.0 if (not check_grayscale or non_gray == 0) else 0.0
    score += 5.0 if not edge_bleed_dirs else 0.0
    # Tone depth (20 pts) — reward 5+ interior tone levels
    score += 20.0 * min(1.0, tone_levels / 5.0)
    # Strand rhythm vs flat blob (25 pts)
    score += 15.0 * min(1.0, rhythm_ratio / 0.68)
    score += 10.0 * max(0.0, 1.0 - max(0.0, flat_ratio - 0.05) / 0.55)
    # Crown sheen (10 pts)
    score += 10.0 if has_crown_sheen else 0.0
    # 3D rotation across S/E/N (15 pts)
    rot_best = max(rot_se, rot_sn)
    score += 15.0 * min(1.0, rot_best / 0.25)
    # Cleanliness: zero detached specks & mirror symmetry (10 pts)
    score += max(0.0, 5.0 - detached_specks * 2.5)
    score += 5.0 if not asym_bad else 0.0
    score = round(max(0.0, min(100.0, score)), 2)

    valid = (
        half_alpha == 0
        and (not check_grayscale or non_gray == 0)
        and not edge_bleed_dirs
        and detached_specks == 0
        and not asym_bad
        and non_empty > 0
        and score >= 58.0
    )
    return {
        "valid": valid,
        "hair_score": score,
        "weirdness_flags": flags,
        "metrics": {
            "non_empty_dirs": non_empty,
            "interior_pixels": interior_total,
            "tone_levels_used": tone_levels,
            "flat_blob_ratio": round(flat_ratio, 4),
            "strand_rhythm_ratio": round(rhythm_ratio, 4),
            "detached_specks": detached_specks,
            "has_crown_sheen": has_crown_sheen,
            "rotation_delta_s_e": round(rot_se, 4),
            "rotation_delta_s_n": round(rot_sn, 4),
            "face_obstruction_px": face_obstruction,
            "half_alpha_total": half_alpha,
            "non_grayscale_pixels": non_gray,
            "edge_bleed_dirs": edge_bleed_dirs,
            "mirror_iou": sym_scores,
        },
    }


def _enhance_cell(
    cell: Image.Image,
    strand_depth: float,
    add_crown_sheen: bool,
    add_flyaways: bool,
    clean_specks: bool,
    check_grayscale: bool,
    dir_idx: int,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Return (final_cell, strands_overlay, sheen_overlay) preserving silhouette & 2px margin."""
    w, h = cell.size
    out = cell.convert("RGBA").copy()
    # Strictly binarize alpha
    out.putalpha(out.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
    px = out.load()

    # 1. Remove floating detached specks (<= 2 px components)
    if clean_specks:
        comps = _cell_components(out)
        if len(comps) > 1:
            max_len = max(len(c) for c in comps)
            for c in comps:
                if len(c) <= 2 and len(c) < max_len:
                    for sx, sy in c:
                        px[sx, sy] = (0, 0, 0, 0)

    # Gather bounding box & interior pixels
    xs, ys = [], []
    interior: list[tuple[int, int]] = []
    for y in range(h):
        for x in range(w):
            if px[x, y][3] >= 128:
                xs.append(x)
                ys.append(y)
                if not _is_outline(px, x, y, w, h):
                    interior.append((x, y))
    if not interior:
        empty = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        return out, empty, empty

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_y = max(1, max_y - min_y)
    cx = (min_x + max_x) * 0.5
    crown_y = min_y + max(2.0, span_y * 0.20)
    is_back = dir_idx in (3, 4, 5)

    strands_ly = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sheen_ly = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    stp = strands_ly.load()
    shp = sheen_ly.load()

    # 2. Carve oriented radial/vertical strand grooves along hair flow
    depth = max(0.0, min(1.0, float(strand_depth)))
    for x, y in interior:
        r, g, b, _ = px[x, y]
        lum = _luma((r, g, b))
        dx = x - cx
        dy = y - crown_y
        # Flow angle from crown on upper scalp, vertical locks below mid-skull
        if dy <= 2.0:
            ang = math.atan2(dy, dx if abs(dx) > 0.2 else 0.2)
            strand_wave = math.sin(ang * 5.2 + dir_idx * 0.35)
        else:
            # Slight S-wave taper down long locks
            sway = math.sin(y * 0.55) * 0.55
            strand_wave = math.sin((dx + sway) * 2.15)
        shift = 0.0
        if strand_wave > 0.55:
            shift = 34.0 * depth
        elif strand_wave < -0.58:
            shift = -36.0 * depth
        # Top-left directional lighting bias (avoid pillow shading!)
        lit_bias = -10.0 * ((x - cx) / max(3.0, (max_x - min_x) * 0.5)) - (12.0 if is_back else 0.0)
        new_lum = max(74.0, min(220.0, lum + shift + lit_bias))

        # 3. Anisotropic crown sheen band on upper-left scalp arc
        is_sheen = False
        if add_crown_sheen:
            ry_norm = (y - min_y) / span_y
            dist_arc = abs(ry_norm - (0.26 + 0.08 * math.sin((x - cx) * 0.35)))
            if dist_arc < 0.095 and (x <= cx + 2.5) and not is_back:
                new_lum = max(new_lum, 220.0)
                if dist_arc < 0.045 and x < cx:
                    new_lum = 250.0
                is_sheen = True
            elif is_back and abs(ry_norm - 0.22) < 0.08 and x <= cx + 1.0:
                new_lum = max(new_lum, 220.0)
                is_sheen = True

        if check_grayscale:
            gv = _snap_interior_gray(new_lum)
            px[x, y] = (gv, gv, gv, 255)
            if abs(shift) > 0.1:
                stp[x, y] = (gv, gv, gv, 255)
            if is_sheen:
                shp[x, y] = (gv, gv, gv, 255)
        else:
            scale = (new_lum / max(1.0, lum)) if lum > 8 else 1.0
            nr = max(24, min(252, int(round(r * scale))))
            ng = max(24, min(252, int(round(g * scale))))
            nb = max(24, min(252, int(round(b * scale))))
            px[x, y] = (nr, ng, nb, 255)
            if abs(shift) > 0.1:
                stp[x, y] = (nr, ng, nb, 255)
            if is_sheen:
                shp[x, y] = (nr, ng, nb, 255)

    # 4. Subtle tapered flyaway wisps along outer silhouette (keeps >= 2px margin & mirror-safe!)
    if add_flyaways and len(interior) >= 30:
        wisp_col = (140, 140, 140, 255) if check_grayscale else px[interior[0][0], interior[0][1]]
        out_col = (30, 30, 30, 255) if check_grayscale else (24, 18, 22, 255)
        # Add symmetric small wisp accents near lower outer edges so mirror IoU stays high!
        low_y = min(h - 4, max_y)
        if low_y >= min_y + 7:
            row_xs = [x for x in range(3, w - 3) if px[x, low_y - 1][3] >= 128]
            if row_xs:
                lx, rx = row_xs[0], row_xs[-1]
                for tx in (lx, rx):
                    if 3 <= tx < w - 3 and low_y + 1 < h - 2 and px[tx, low_y][3] < 128:
                        px[tx, low_y] = wisp_col
                        stp[tx, low_y] = wisp_col
                        if tx - 1 >= 2 and px[tx - 1, low_y][3] < 128:
                            px[tx - 1, low_y] = out_col
                        if tx + 1 < w - 2 and px[tx + 1, low_y][3] < 128:
                            px[tx + 1, low_y] = out_col
                        if px[tx, low_y + 1][3] < 128:
                            px[tx, low_y + 1] = out_col

    return out, strands_ly, sheen_ly


# ------------------------------------------------------------------ 3D Volumetric Complex Hair Engine

class _Head3D:
    """Pure-Python 3D z-buffer skull/torso occluder matching Alikhann's tools/cabelos.py."""

    def __init__(self) -> None:
        self.balls: list[tuple[float, float, float, float, float]] = []

    def at(self, a: float, e: float, k: float = 1.0) -> tuple[float, float, float]:
        c = math.sqrt(max(0.0, 1.0 - e * e))
        return HEAD_RX * k * c * math.sin(a), HEAD_RY * k * c * math.cos(a), HEAD_RZ * k * e

    def ball(self, x: float, y: float, z: float, r: float, tone: float = 0.0) -> "_Head3D":
        self.balls.append((x, y, z, r, tone))
        return self

    def shell(self, line_fn, r: float = 1.25, k: float = 1.0, clump: float = 0.35, top: float = 1.0, step: float = 0.11, wave_freq: float = 6.0) -> "_Head3D":
        e = -1.0
        while e <= top:
            n = max(1, int(math.tau * math.sqrt(max(0.03, 1.0 - e * e)) / step))
            for i in range(n):
                a = math.tau * i / n - math.pi
                if line_fn(a) < e <= top:
                    q = _noise(round(a * 3.2), 1.0)
                    w = _noise(round(a * 2.4), round(e * 3.4), 3.0)
                    ridge = math.sin(a * wave_freq + e * 1.4) * 0.85
                    self.ball(*self.at(a, e, k + clump * w * 0.18), r + clump * w * 0.45, ridge + (q - 0.5) * 1.2)
            e += step
        return self

    def lock(self, pts: list[tuple[float, float, float]], r0: float, r1: float, tone: float = 0.0, braid: float = 0.0, strand_idx: int = 0) -> "_Head3D":
        tot = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        tot = max(tot, 0.001)
        d = 0.0
        for p, q in zip(pts, pts[1:]):
            L = math.dist(p, q)
            n = max(1, int(L / 0.48))
            for i in range(n):
                u = i / n
                f = d + u * L
                if braid > 0.0:
                    g = abs(math.sin(f * math.pi / braid))
                    bt = (g - 0.65) * 2.2
                    rad = (r0 + (r1 - r0) * f / tot) * (0.64 + 0.40 * g)
                else:
                    bt = (0.55 if (strand_idx % 2 == 0) else -0.55)
                    rad = r0 + (r1 - r0) * f / tot
                self.ball(
                    p[0] + (q[0] - p[0]) * u,
                    p[1] + (q[1] - p[1]) * u,
                    p[2] + (q[2] - p[2]) * u,
                    rad,
                    tone + bt,
                )
            d += L
        return self

    def crown_braid(self, z_front: float = 4.2, z_back: float = 2.2, rad: float = 1.45) -> "_Head3D":
        pts = []
        for i in range(25):
            a = -math.pi + (math.tau * i / 24.0)
            ca = math.cos(a)
            zz = z_back + (z_front - z_back) * max(0.0, (ca + 1.0) * 0.5)
            pts.append((math.sin(a) * (HEAD_RX + 0.85), ca * (HEAD_RY + 0.75), zz))
        return self.lock(pts, rad, rad, tone=0.45, braid=2.1)

    def render_strip(self, cell_size: int = 56, directions: int = 8) -> Image.Image:
        sheet = Image.new("RGBA", (cell_size * directions, cell_size), (0, 0, 0, 0))
        px_out = sheet.load()
        half = cell_size * 0.5
        # Solid skull/neck/torso occluders (id == 0 hides back-side hair behind head/body)
        occluders: list[tuple[float, float, float, float, tuple[float, float, float]]] = [
            (0.0, 0.0, 0.0, 1.0, (HEAD_RX, HEAD_RY, HEAD_RZ)),
        ]
        for z in range(-22, -7, 2):
            for x in (-4.8, -2.4, 0.0, 2.4, 4.8):
                occluders.append((x, 0.0, float(z), 3.4, (1.0, 1.0, 1.0)))
        for z in (-8, -6):
            occluders.append((0.0, 0.0, float(z), 2.8, (1.0, 1.0, 1.0)))

        for d in range(directions):
            ang = d * math.tau / max(1, directions)
            ca, sa = math.cos(ang), math.sin(ang)
            dep = [[-99.0] * cell_size for _ in range(cell_size)]
            own = [[-1] * cell_size for _ in range(cell_size)]
            tone = [[0.0] * cell_size for _ in range(cell_size)]

            def _splat(x: float, y: float, z: float, r: float, t: float, oid: int, sq: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> None:
                rx, ry, rz = r * sq[0], r * sq[1], r * sq[2]
                X = x * ca + y * sa
                Y = -x * sa + y * ca
                sx = half + X
                sy = HEAD_CY + Y * TY - z * TZ
                x0 = max(3, int(math.floor(sx - rx)))
                x1 = min(cell_size - 4, int(math.ceil(sx + rx)))
                y0 = max(3, int(math.floor(sy - rz)))
                y1 = min(cell_size - 4, int(math.ceil(sy + rz)))
                if x1 < x0 or y1 < y0:
                    return
                for yy in range(y0, y1 + 1):
                    v = (yy + 0.5 - sy) / max(0.001, rz)
                    v2 = v * v
                    if v2 > 1.0:
                        continue
                    for xx in range(x0, x1 + 1):
                        u = (xx + 0.5 - sx) / max(0.001, rx)
                        q = u * u + v2
                        if q > 1.0:
                            continue
                        w_z = math.sqrt(1.0 - q)
                        dd = Y * TZ + z * TY + w_z * ry
                        if dd > dep[yy][xx]:
                            dep[yy][xx] = dd
                            own[yy][xx] = oid
                            # Directional top-left key light + specular ridge
                            tone[yy][xx] = 2.75 - u * 0.85 - v * 1.45 + w_z * 0.72 + t

            for x, y, z, r, sq in occluders:
                _splat(x, y, z, r, 0.0, 0, sq)
            for idx, (x, y, z, r, t) in enumerate(self.balls, 1):
                _splat(x, y, z, r, t, idx)

            # Write grayscale interior + 1px dark outline (30) keeping strict >=2px safety margin!
            hair_px: set[tuple[int, int]] = set()
            ox0 = d * cell_size
            for y in range(2, cell_size - 2):
                for x in range(2, cell_size - 2):
                    if own[y][x] > 0:
                        tv = tone[y][x]
                        gi = max(1, min(6, int(round(tv))))
                        gv = GRAY_RAMP[gi]
                        px_out[ox0 + x, y] = (gv, gv, gv, 255)
                        hair_px.add((x, y))
            for x, y in hair_px:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if (nx, ny) not in hair_px and 2 <= nx < cell_size - 2 and 2 <= ny < cell_size - 2:
                        if own[ny][nx] <= 0:
                            px_out[ox0 + nx, ny] = (30, 30, 30, 255)
        return sheet


def _line_fn(front: float, side: float, back: float, turn: float = 1.15):
    def f(a: float) -> float:
        aa = abs(a)
        if aa < turn:
            return front + (aa / turn) ** 3 * 0.12
        if aa < turn + 0.30:
            return front + 0.12 + (side - front - 0.12) * (aa - turn) / 0.30
        return side + (back - side) * (aa - turn - 0.30) / (math.pi - turn - 0.30)
    return f


def _build_complex_head(style_id: str) -> _Head3D:
    H = _Head3D()
    SHORT = _line_fn(0.48, -0.06, -0.58)
    TIGHT = _line_fn(0.54, 0.08, -0.52)
    LOW = _line_fn(0.40, -0.22, -0.72)

    if style_id == "cab_tranca_coroa":
        # Rounded dome shell first, then woven crown braid nested softly into the upper curve
        H.shell(SHORT, 1.25, 1.00, clump=0.35, wave_freq=7.0)
        H.crown_braid(z_front=3.8, z_back=1.4, rad=1.18)
        # Soft wavy cascade down the back & shoulders
        for i in range(13):
            a = 1.55 + (math.tau - 3.1) * i / 12.0
            p = H.at(a, 0.05, 1.07)
            sway = math.sin(i * 1.1) * 0.9
            H.lock([p, (p[0] * 1.14, p[1] - 0.7, -4.5), (p[0] * 1.08 + sway, p[1] - 1.5, -11.5 - 2.0 * _noise(i, 2))], 1.65, 0.65, tone=(_noise(i, 3) - 0.45) * 1.4, strand_idx=i)

    elif style_id == "cab_valquiria":
        H.shell(TIGHT, 1.15, 0.98, clump=0.35, wave_freq=8.0)
        # Twin warrior temple braids swept back to high ponytail
        for s in (-1, 1):
            H.lock([(s * 4.4, 3.2, 3.2), (s * 5.8, 0.0, 2.6), (s * 3.8, -5.2, 3.4)], 1.25, 0.95, tone=0.3, braid=1.8)
        # High dynamic half-ponytail flaring outward
        H.ball(0.0, -5.8, 4.0, 1.9, -1.2)
        for i in range(7):
            ox = (i - 3) * 0.75
            H.lock([(ox * 0.4, -6.2, 4.2), (ox * 1.1, -9.2, 2.8), (ox * 1.5, -10.4, -5.5 - abs(ox))], 1.45, 0.55, tone=(i % 2 - 0.5) * 1.2, strand_idx=i)

    elif style_id == "cab_ondas_cascata":
        H.shell(LOW, 1.25, 1.02, clump=0.40, wave_freq=8.0)
        # Lush layered S-wave locks falling cleanly around sides and back
        for i in range(17):
            a = 1.25 + (math.tau - 2.5) * i / 16.0
            p = H.at(a, 0.12, 1.08)
            w1 = math.sin(i * 1.3) * 1.2
            w2 = -w1 * 0.9
            H.lock([
                p,
                (p[0] * 1.18 + w1, p[1] * 1.08 - 0.6, -3.5),
                (p[0] * 1.12 + w2, p[1] * 1.04 - 1.2, -9.5),
                (p[0] * 1.06 + w1 * 0.6, p[1] - 1.4, -13.5 - 1.8 * _noise(i, 7)),
            ], 1.65, 0.65, tone=(_noise(i, 5) - 0.45) * 1.8, strand_idx=i)

    elif style_id == "cab_dreads_aneis":
        H.shell(SHORT, 1.15, 1.00, clump=0.55, wave_freq=10.0)
        for i in range(15):
            a = 1.15 + (math.tau - 2.3) * i / 14.0
            p = H.at(a, 0.25, 1.06)
            drop = -10.5 - 4.2 * _noise(i, 4)
            H.lock([p, (p[0] * 1.20, p[1] * 1.14 - 0.5, -4.0), (p[0] * 1.16, p[1] * 1.08 - 0.9, drop)], 1.35, 0.95, tone=(_noise(i, 9) - 0.5) * 1.3, braid=2.4, strand_idx=i)

    elif style_id == "cab_cavalheiro_longo":
        # Swept-back swordsman mane with fine temple strands
        H.shell(SHORT, 1.15, 1.00, clump=0.35, wave_freq=7.5)
        for s in (-1, 1):
            H.lock([(s * 4.8, 3.4, 2.2), (s * 5.8, 1.8, -3.0), (s * 5.4, 2.0, -7.8)], 1.0, 0.45, tone=0.5, strand_idx=0)
        for i in range(13):
            a = 1.7 + (math.tau - 3.4) * i / 12.0
            p = H.at(a, 0.3, 1.08)
            H.lock([p, (p[0] * 1.08, p[1] - 2.2, -1.5), (p[0] * 1.02, p[1] - 3.0, -10.8 - 2.2 * _noise(i, 1))], 1.55, 0.60, tone=(_noise(i, 6) - 0.4) * 1.8, strand_idx=i)

    elif style_id == "cab_coque_trancado":
        H.shell(TIGHT, 1.10, 0.98, clump=0.25, wave_freq=6.0)
        # Elaborate high braided crown bun
        for i in range(14):
            a = (i / 14.0) * math.tau
            H.ball(math.cos(a) * 2.3, -4.6 + math.sin(a) * 1.8, 7.6 + math.sin(a * 2.0) * 0.6, 1.45, math.cos(a) * 1.1)
        H.ball(0.0, -4.8, 8.2, 2.1, 0.9)
        # Hairpin diagonal accent
        H.lock([(-4.2, -4.4, 6.2), (4.4, -4.8, 9.4)], 0.55, 0.55, tone=2.4)
        for s in (-1, 1):
            H.lock([(s * 4.8, 3.0, 1.5), (s * 5.6, 2.4, -4.0), (s * 5.0, 2.6, -7.2)], 0.95, 0.45, tone=0.4)

    elif style_id == "cab_cortado_selvagem":
        # Asymmetric feathered wild wolf cut with sharp directional spikes
        H.shell(SHORT, 1.20, 1.01, clump=0.55, wave_freq=7.0)
        for i in range(18):
            a = _noise(i, 1) * math.tau
            e = 0.20 + _noise(i, 2) * 0.72
            p = H.at(a, e, 1.04)
            q = H.at(a + (0.25 if i % 3 == 0 else -0.15), max(-0.4, e - 0.12), 1.48)
            H.lock([p, (q[0], q[1] - 0.4, q[2])], 1.45, 0.40, tone=(_noise(i, 8) - 0.45) * 1.8, strand_idx=i)
        # Sweeping asymmetric front lock
        H.lock([(-2.8, 5.2, 4.4), (0.8, 6.2, 2.8), (3.4, 5.6, 0.6)], 1.4, 0.45, tone=0.9)

    elif style_id == "cab_cacheados_volumosos":
        # Defined C-curl coil clusters (deep shadow pockets + bright crests — NEVER a flat ball!)
        H.shell(LOW, 1.25, 1.04, clump=0.95, wave_freq=10.0)
        for i in range(28):
            a = 0.95 + (math.tau - 1.9) * _noise(i, 1)
            e = -0.35 + _noise(i, 2) * 1.25
            p = H.at(a, e, 1.18 + _noise(i, 3) * 0.16)
            cr = 1.45 + _noise(i, 4) * 0.85
            H.ball(p[0], p[1], p[2], cr, (_noise(i, 5) - 0.45) * 2.4)
            H.ball(p[0] + 0.5, p[1] - 0.4, p[2] - 0.6, cr * 0.72, -1.6)

    elif style_id == "cab_tranca_lateral_longa":
        H.shell(SHORT, 1.18, 0.99, clump=0.35, wave_freq=7.0)
        # Sweeping side part across top
        H.lock([(-3.5, 4.0, 5.2), (1.0, 4.8, 5.6), (5.2, 2.4, 3.0)], 1.45, 0.85, tone=0.9)
        # Thick asymmetric herringbone braid resting forward over the left shoulder
        H.lock([(-3.8, -4.6, 1.2), (-6.4, -1.8, -4.5), (-6.2, 2.8, -10.2), (-5.2, 4.8, -15.2)], 2.1, 1.0, tone=0.2, braid=2.2)
        H.ball(-5.1, 5.0, -15.6, 1.1, -1.5)
        for i in range(5):
            a = 2.0 + i * 0.35
            p = H.at(a, 0.0, 1.06)
            H.lock([p, (p[0], p[1] - 1.2, -6.5)], 1.25, 0.55, tone=-0.3, strand_idx=i)

    elif style_id == "cab_pagem_runico":
        # Feathered medieval pageboy/bob hugging jaw & tucked cleanly with crown sheen
        H.shell(LOW, 1.22, 1.04, clump=0.30, wave_freq=9.0)
        for i in range(18):
            a = 1.28 + (math.tau - 2.56) * i / 17.0
            p = H.at(a, 0.02, 1.10)
            H.lock([p, (p[0] * 1.12, p[1] * 1.08, -4.2), (p[0] * 0.96, p[1] * 0.98, -7.8)], 1.55, 0.78, tone=(_noise(i, 4) - 0.45) * 1.6, strand_idx=i)
        # Crown ornamental band groove
        H.crown_braid(z_front=4.5, z_back=3.2, rad=0.92)
    else:
        raise ValueError(f"Unknown style_id '{style_id}'. Choices: {COMPLEX_HAIRS}")
    return H


def _load_cells(filename: str, cell_size: int, directions: int) -> tuple[list[Image.Image], str]:
    p = Path(filename)
    if not p.is_file():
        return [], f"File not found: {filename}"
    sheet = Image.open(p).convert("RGBA")
    exp_w, exp_h = cell_size * directions, cell_size
    if sheet.size != (exp_w, exp_h):
        return [], f"Expected {exp_w}x{exp_h}, got {sheet.width}x{sheet.height}"
    return [sheet.crop((i * cell_size, 0, (i + 1) * cell_size, cell_size)) for i in range(directions)], ""


@mcp.tool()
async def audit_hair_strip(
    filename: str,
    cell_size: int = 56,
    directions: int = 8,
    check_grayscale: bool = True,
    check_symmetry: bool = True,
    allow_asymmetric: bool = False,
) -> str:
    """Audit an 8-direction hair strip for strand rhythm, tone depth, crown sheen, specks, 3D rotation, grayscale, and binary alpha."""
    cells, err = _load_cells(filename, cell_size, directions)
    if err:
        return json.dumps({"valid": False, "hair_score": 0.0, "weirdness_flags": [err], "metrics": {}})
    rep = _audit_cells(cells, check_grayscale=check_grayscale, check_symmetry=check_symmetry, allow_asymmetric=allow_asymmetric)
    rep["file"] = str(filename)
    return json.dumps(rep)


@mcp.tool()
async def enhance_hair_strands(
    input_png: str,
    output_filename: str,
    cell_size: int = 56,
    directions: int = 8,
    strand_depth: float = 0.65,
    add_crown_sheen: bool = True,
    add_flyaways: bool = True,
    clean_specks: bool = True,
    check_grayscale: bool = True,
    allow_asymmetric: bool = False,
    overwrite: bool = False,
) -> str:
    """Non-destructively enhance hair strips with radial/vertical strand grooves, crown sheen, flyaway tips, and speck cleanup."""
    cells, err = _load_cells(input_png, cell_size, directions)
    if err:
        return json.dumps({"ok": False, "error": err})

    before = _audit_cells(cells, check_grayscale=check_grayscale, check_symmetry=True, allow_asymmetric=allow_asymmetric)
    out_cells, strand_cells, sheen_cells = [], [], []
    for di, cell in enumerate(cells):
        oc, sc, hc = _enhance_cell(cell, strand_depth, add_crown_sheen, add_flyaways, clean_specks, check_grayscale, di)
        out_cells.append(oc)
        strand_cells.append(sc)
        sheen_cells.append(hc)
    after = _audit_cells(out_cells, check_grayscale=check_grayscale, check_symmetry=True, allow_asymmetric=allow_asymmetric)

    out = Path(output_filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p_b, p_s, p_h = [], [], []
            for i in range(directions):
                pb, ps, ph = tdir / f"b_{i}.png", tdir / f"s_{i}.png", tdir / f"h_{i}.png"
                out_cells[i].save(pb); strand_cells[i].save(ps); sheen_cells[i].save(ph)
                p_b.append(pb); p_s.append(ps); p_h.append(ph)
            labels = list(DIRS_8) if directions == 8 else [f"d{i+1}" for i in range(directions)]
            _create_layered_aseprite(
                str(out),
                [("hair_base", p_b, 255), ("hair_strands", p_s, 255), ("hair_sheen", p_h, 255)],
                cell_size, cell_size, directions,
                [(labels[i], i + 1, i + 1) for i in range(directions)],
                None, overwrite,
            )
    else:
        strip = Image.new("RGBA", (cell_size * directions, cell_size), (0, 0, 0, 0))
        for i, c in enumerate(out_cells):
            strip.alpha_composite(c, (i * cell_size, 0))
        with staged(out, overwrite) as tmp_out:
            strip.save(tmp_out, "PNG")

    return json.dumps({
        "ok": True,
        "output": str(out),
        "before_score": before["hair_score"],
        "after_score": after["hair_score"],
        "delta_score": round(after["hair_score"] - before["hair_score"], 2),
        "before_flags": before["weirdness_flags"],
        "after_flags": after["weirdness_flags"],
        "after_metrics": after["metrics"],
    })


@mcp.tool()
async def generate_complex_hair(
    filename: str,
    style_id: str = "cab_tranca_coroa",
    cell_size: int = 56,
    directions: int = 8,
    overwrite: bool = False,
) -> str:
    """Generate a high-detail 3D z-buffered 8-direction hairstyle strip (.png) or tagged 8-frame .aseprite."""
    if style_id not in COMPLEX_HAIRS:
        return json.dumps({"ok": False, "error": f"Unknown style_id '{style_id}'. Choices: {COMPLEX_HAIRS}"})
    head = _build_complex_head(style_id)
    strip = head.render_strip(cell_size=cell_size, directions=directions)
    out = Path(filename)

    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            paths: list[Path] = []
            for i in range(directions):
                fp = tdir / f"d_{i}.png"
                strip.crop((i * cell_size, 0, (i + 1) * cell_size, cell_size)).save(fp)
                paths.append(fp)
            labels = list(DIRS_8) if directions == 8 else [f"d{i+1}" for i in range(directions)]
            _create_layered_aseprite(
                str(out),
                [(style_id, paths, 255)],
                cell_size, cell_size, directions,
                [(labels[i], i + 1, i + 1) for i in range(directions)],
                None, overwrite,
            )
    else:
        with staged(out, overwrite) as tmp_out:
            strip.save(tmp_out, "PNG")

    cells = [strip.crop((i * cell_size, 0, (i + 1) * cell_size, cell_size)) for i in range(directions)]
    aud = _audit_cells(cells, check_grayscale=True, check_symmetry=True, allow_asymmetric=style_id in ASYMMETRIC_HAIRS)
    return json.dumps({
        "ok": True,
        "output": str(out),
        "style_id": style_id,
        "hair_score": aud["hair_score"],
        "valid": aud["valid"],
        "weirdness_flags": aud["weirdness_flags"],
        "metrics": aud["metrics"],
    })
