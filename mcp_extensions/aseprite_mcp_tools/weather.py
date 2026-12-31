"""Alikhann Top-Down Weather, Environmental Particles & Lightning Engine for aseprite-mcp.

Generates crisp dark-fantasy pixel-art weather strips, lightning strikes, seamlessly
tileable & loop-exact overlays, and full scene compositions:
  - 10 environmental particle types: rain_drop, rain_splash, snow_flake, blizzard_gust,
    wind_gust, leaf_fall, fog_wisp, ember_ash, arcane_mote, sand_gust.
  - 4 lightning event variants: sky_strike, fork_bolt, ground_scorch, sheet_flash_arc
    across 3 palettes (storm_blue, arcane_tempest, zarvia_gold).
  - 5 toroidally tileable & loop-exact overlays: rain_sheet, heavy_storm_sheet,
    snow_sheet, blizzard_sheet, fog_band_sheet.
  - Strictly binary alpha (0 or 255), Bayer 4x4 dithering for mist/fog, and clean
    palette budgets compatible with Alikhann's GL Compatibility pixel renderer.
"""
from __future__ import annotations

import json
import math
import random
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .. import mcp
from ..core.storage import staged
from .anatomy import _create_layered_aseprite
from .reference import rgb

WEATHER_PARTICLE_TYPES = (
    "rain_drop",
    "rain_splash",
    "snow_flake",
    "blizzard_gust",
    "wind_gust",
    "leaf_fall",
    "fog_wisp",
    "ember_ash",
    "arcane_mote",
    "sand_gust",
)

LIGHTNING_VARIANTS = (
    "sky_strike",
    "fork_bolt",
    "ground_scorch",
    "sheet_flash_arc",
)

WEATHER_OVERLAY_TYPES = (
    "rain_sheet",
    "heavy_storm_sheet",
    "snow_sheet",
    "blizzard_sheet",
    "fog_band_sheet",
)

INTENSITY_SCALE: dict[str, tuple[float, float]] = {
    "light": (0.72, 0.65),
    "medium": (1.0, 1.0),
    "heavy": (1.28, 1.38),
}

WEATHER_PALETTES: dict[str, list[str]] = {
    "rain_drop": ["#263856", "#5D7EA8", "#A8C8E8", "#E6F4FF"],
    "rain_splash": ["#2B4162", "#6288B4", "#B0D2EE", "#F0F8FF"],
    "snow_flake": ["#9AB4D4", "#C6DCF4", "#E6F2FC", "#FFFFFF"],
    "blizzard_gust": ["#8CA8CC", "#BCD6F0", "#E2EFFC", "#FFFFFF"],
    "wind_gust": ["#384252", "#6A7A8C", "#A8BAC6", "#E2EEF2"],
    "leaf_fall": ["#3A4824", "#7A6A2E", "#B46A2C", "#D8A852"],
    "fog_wisp": ["#2E3446", "#4E5870", "#7A87A0", "#AAB6CC"],
    "ember_ash": ["#2A1F24", "#5C4C4E", "#F27D28", "#FFE894"],
    "arcane_mote": ["#265B7A", "#389EB0", "#6FD8D0", "#E4FFFF"],
    "sand_gust": ["#5C4630", "#9C7A52", "#D6B480", "#F2DFB6"],
}

LIGHTNING_PALETTES: dict[str, dict[str, str]] = {
    "storm_blue": {
        "outline": "#181C32",
        "outer": "#3B5CA8",
        "mid": "#78B2F0",
        "inner": "#D6EEFF",
        "core": "#FFFFFF",
        "scorch": "#1C1A24",
    },
    "arcane_tempest": {
        "outline": "#121628",
        "outer": "#265B7A",
        "mid": "#4BC8C8",
        "inner": "#B6FAFF",
        "core": "#FFFFFF",
        "scorch": "#141D26",
    },
    "zarvia_gold": {
        "outline": "#221410",
        "outer": "#9C5C1C",
        "mid": "#E8A838",
        "inner": "#FFF0A8",
        "core": "#FFFFFF",
        "scorch": "#241914",
    },
}

_BAYER_4X4 = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)

_LOOPING_PARTICLES = frozenset(
    {"rain_drop", "snow_flake", "leaf_fall", "fog_wisp", "ember_ash", "arcane_mote"}
)


def _rgba(hx: str) -> tuple[int, int, int, int]:
    r, g, b = rgb(hx)
    return (r, g, b, 255)


def _binarize_alpha(im: Image.Image) -> Image.Image:
    a = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    im.putalpha(a)
    return im


def _safe_px(px, x: int, y: int, col: tuple[int, int, int, int], w: int, h: int, margin: int = 1, top_margin: int | None = None) -> None:
    tm = margin if top_margin is None else top_margin
    if margin <= x < w - margin and tm <= y < h - margin:
        px[x, y] = col


def _safe_dot(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, col: tuple[int, int, int, int], w: int, h: int, margin: int = 1, top_margin: int | None = None) -> None:
    tm = margin if top_margin is None else top_margin
    ix, iy = int(round(x)), int(round(y))
    ir = max(0, int(round(r)))
    x0 = max(margin, ix - ir)
    y0 = max(tm, iy - ir)
    x1 = min(w - margin - 1, ix + ir)
    y1 = min(h - margin - 1, iy + ir)
    if x1 < x0 or y1 < y0:
        return
    if ir <= 0:
        draw.point((x0, y0), fill=col)
    else:
        draw.ellipse([x0, y0, x1, y1], fill=col)


def _safe_line(draw: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float, width: int, col: tuple[int, int, int, int], w: int, h: int, margin: int = 1, top_margin: int | None = None) -> None:
    steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 1.6))
    rad = max(0.0, (width - 1) * 0.5)
    for i in range(steps + 1):
        u = i / steps
        _safe_dot(draw, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, rad, col, w, h, margin=margin, top_margin=top_margin)


def _safe_ring_34(px, cx: float, cy: float, rx: float, ry: float, col: tuple[int, int, int, int], w: int, h: int, thick: float = 0.9, margin: int = 1) -> None:
    if rx <= 0.5 or ry <= 0.5:
        return
    steps = max(16, int(max(rx, ry) * 10))
    for i in range(steps):
        a = (i / steps) * math.tau
        ox = math.cos(a) * rx
        oy = math.sin(a) * ry
        _safe_px(px, int(round(cx + ox)), int(round(cy + oy)), col, w, h, margin=margin)
        if thick > 1.2:
            _safe_px(px, int(round(cx + ox * 0.88)), int(round(cy + oy * 0.88)), col, w, h, margin=margin)


def _wrap_line(px, x0: float, y0: float, x1: float, y1: float, col: tuple[int, int, int, int], w: int, h: int, thick: int = 1) -> None:
    steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 1.5))
    for i in range(steps + 1):
        u = i / steps
        ix = int(round(x0 + (x1 - x0) * u)) % w
        iy = int(round(y0 + (y1 - y0) * u)) % h
        px[ix, iy] = col
        if thick >= 2:
            px[(ix + 1) % w, iy] = col


def _draw_diamond(px, cx: int, cy: int, r: int, col: tuple[int, int, int, int], w: int, h: int, margin: int = 1) -> None:
    if r <= 0:
        _safe_px(px, cx, cy, col, w, h, margin=margin)
        return
    for dy in range(-r, r + 1):
        span = r - abs(dy)
        for dx in range(-span, span + 1):
            _safe_px(px, cx + dx, cy + dy, col, w, h, margin=margin)


def _draw_fluffy_flake(
    sp,
    cp,
    hp,
    ix: int,
    iy: int,
    kind: int,
    c0: tuple[int, int, int, int],
    c1: tuple[int, int, int, int],
    c2: tuple[int, int, int, int],
    c3: tuple[int, int, int, int],
    w: int,
    h: int,
    margin: int = 2,
) -> None:
    """Draw a soft, puffy pixel snowflake without dark hailstone drop-shadows."""
    if kind == 0:
        # Soft distant flake: bright core + single icy halo pixel
        _safe_px(cp, ix + 1, iy, c1, w, h, margin=margin)
        _safe_px(hp, ix, iy, c3, w, h, margin=margin)
    elif kind == 1:
        # Fluffy 2x2 rounded snow puff
        _safe_px(cp, ix + 1, iy, c2, w, h, margin=margin)
        _safe_px(cp, ix, iy + 1, c2, w, h, margin=margin)
        _safe_px(sp, ix + 1, iy + 1, c1, w, h, margin=margin)
        _safe_px(hp, ix, iy, c3, w, h, margin=margin)
    elif kind == 2:
        # Soft 3x3 '+' snowflake
        _safe_px(cp, ix, iy - 1, c2, w, h, margin=margin)
        _safe_px(cp, ix - 1, iy, c2, w, h, margin=margin)
        _safe_px(cp, ix + 1, iy, c1, w, h, margin=margin)
        _safe_px(cp, ix, iy + 1, c1, w, h, margin=margin)
        _safe_px(hp, ix, iy, c3, w, h, margin=margin)
    else:
        # Feathery 5x5 crystalline star flake (softened outer tips & corners)
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            _safe_px(sp, ix + dx, iy + dy, c0, w, h, margin=margin)
        for dx, dy in ((0, -2), (-2, 0), (2, 0), (0, 2)):
            _safe_px(cp, ix + dx, iy + dy, c1, w, h, margin=margin)
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            _safe_px(cp, ix + dx, iy + dy, c2, w, h, margin=margin)
        _safe_px(hp, ix, iy, c3, w, h, margin=margin)


def _draw_wrap_flake(
    px,
    ix: int,
    iy: int,
    kind: int,
    c0: tuple[int, int, int, int],
    c1: tuple[int, int, int, int],
    c2: tuple[int, int, int, int],
    c3: tuple[int, int, int, int],
    w: int,
    h: int,
) -> None:
    """Toroidally wrapped fluffy snowflake for seamless tileable overlays."""
    if kind == 0:
        px[(ix + 1) % w, iy % h] = c1
        px[ix % w, iy % h] = c2
    elif kind == 1:
        px[(ix + 1) % w, iy % h] = c2
        px[ix % w, (iy + 1) % h] = c2
        px[(ix + 1) % w, (iy + 1) % h] = c1
        px[ix % w, iy % h] = c3
    elif kind == 2:
        px[ix % w, (iy - 1) % h] = c2
        px[(ix - 1) % w, iy % h] = c2
        px[(ix + 1) % w, iy % h] = c1
        px[ix % w, (iy + 1) % h] = c1
        px[ix % w, iy % h] = c3
    else:
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            px[(ix + dx) % w, (iy + dy) % h] = c0
        for dx, dy in ((0, -2), (-2, 0), (2, 0), (0, 2)):
            px[(ix + dx) % w, (iy + dy) % h] = c1
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            px[(ix + dx) % w, (iy + dy) % h] = c2
        px[ix % w, iy % h] = c3


def _midpoint_bolt(x0: float, y0: float, x1: float, y1: float, disp: float, depth: int, rng: random.Random) -> list[tuple[float, float]]:
    pts = [(x0, y0), (x1, y1)]
    d = disp
    for _ in range(depth):
        new_pts = [pts[0]]
        for i in range(len(pts) - 1):
            ax, ay = pts[i]
            bx, by = pts[i + 1]
            mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
            dx, dy = bx - ax, by - ay
            ln = max(1e-4, math.hypot(dx, dy))
            nx, ny = -dy / ln, dx / ln
            off = rng.uniform(-d, d)
            new_pts.append((mx + nx * off, my + ny * off))
            new_pts.append((bx, by))
        pts = new_pts
        d *= 0.52
    return pts


def _render_particle_frame(
    weather_type: str,
    f: int,
    total: int,
    w: int,
    h: int,
    pal: list[tuple[int, int, int, int]],
    wind_deg: float,
    intensity: str,
    seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Return (shadow_layer, core_layer, highlight_layer) for one weather particle frame."""
    shd = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hi = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sp, cp, hp = shd.load(), core.load(), hi.load()
    sd, cd, hd = ImageDraw.Draw(shd), ImageDraw.Draw(core), ImageDraw.Draw(hi)

    c0, c1, c2, c3 = pal
    rad_scale, cnt_scale = INTENSITY_SCALE.get(intensity, INTENSITY_SCALE["medium"])
    is_loop = weather_type in _LOOPING_PARTICLES
    t = (f / max(total, 1)) if is_loop else (f / max(total - 1, 1))
    ang = math.radians(wind_deg)
    sin_w, cos_w = math.sin(ang), math.cos(ang)
    rng = random.Random(seed * 919 + 31)
    cx, cy = w * 0.5, h * 0.5
    s = min(w, h) * 0.44

    if weather_type == "rain_drop":
        n_drops = max(4, int(6 * cnt_scale))
        drops = [(rng.uniform(4, w - 5), rng.uniform(0, 1), rng.uniform(5.0, 9.0) * rad_scale) for _ in range(n_drops)]
        for bx, phase, ln in drops:
            u = (phase + t) % 1.0
            if u > 0.88:
                continue
            y_head = 3.0 + u * (h - 7.0)
            x_head = bx + (u - 0.5) * sin_w * w * 0.45
            x_tail = x_head - sin_w * ln
            y_tail = y_head - cos_w * ln
            _safe_line(sd, x_tail + 1, y_tail, x_head + 1, y_head, 1, c0, w, h, margin=2)
            _safe_line(cd, x_tail, y_tail, x_head, y_head, 1, c1 if ln < 7.0 else c2, w, h, margin=2)
            _safe_px(hp, int(round(x_head)), int(round(y_head)), c3, w, h, margin=2)
            if ln > 6.5:
                _safe_px(cp, int(round(x_head - sin_w * 2)), int(round(y_head - cos_w * 2)), c2, w, h, margin=2)

    elif weather_type == "rain_splash":
        gy = h * 0.62
        if t < 0.96:
            rx = max(1.5, s * (0.20 + 0.82 * t) * min(1.15, rad_scale))
            ry = rx * 0.52
            if t < 0.65:
                _safe_ring_34(sp, cx, gy + 1.0, rx, ry, c0, w, h, thick=1.0, margin=2)
                _safe_ring_34(cp, cx, gy, rx, ry, c1 if t > 0.35 else c2, w, h, thick=1.0, margin=2)
            else:
                # Broken ring segments dissipating on late frames
                for seg in range(4):
                    a0 = seg * (math.pi * 0.5) + 0.25
                    for k in range(4):
                        a = a0 + k * 0.14
                        _safe_px(cp, int(round(cx + math.cos(a) * rx)), int(round(gy + math.sin(a) * ry)), c1, w, h, margin=2)
            # Rising crown droplets
            n_cr = max(3, int(4 * cnt_scale))
            for i in range(n_cr):
                da = -math.pi * 0.85 + (i / max(1, n_cr - 1)) * math.pi * 0.70
                sp_r = s * rng.uniform(0.55, 0.85)
                dx = cx + math.cos(da) * sp_r * t * 0.85
                dy = gy + math.sin(da) * sp_r * (t - 0.85 * t * t) * 1.4
                if dy <= gy + 2:
                    _safe_px(hp if t < 0.55 else cp, int(round(dx)), int(round(dy)), c3 if t < 0.45 else c2, w, h, margin=2)
            if t < 0.28:
                _safe_dot(hd, cx, gy - 1, 1.0, c3, w, h, margin=2)

    elif weather_type == "snow_flake":
        n_fl = max(5, int(7 * cnt_scale))
        kinds_pool = [0, 1, 1, 2, 2, 3]
        flakes = [
            (
                rng.uniform(4.5, w - 5.5),
                rng.uniform(0.0, 1.0),
                rng.uniform(1.0, 1.8),
                3 if i == 0 else kinds_pool[(i + rng.randint(0, len(kinds_pool) - 1)) % len(kinds_pool)],
            )
            for i in range(n_fl)
        ]
        for idx, (bx, phase, sway, kind) in enumerate(flakes):
            u = (phase + t) % 1.0
            px_x = bx + math.sin((u + phase) * math.tau + idx * 0.9) * sway * 3.0 + sin_w * 2.5 * (u - 0.5)
            px_y = 4.0 + u * (h - 9.0)
            ix, iy = int(round(px_x)), int(round(px_y))
            _draw_fluffy_flake(sp, cp, hp, ix, iy, kind, c0, c1, c2, c3, w, h, margin=2)

    elif weather_type == "blizzard_gust":
        # Billowing powdery snow clouds (Bayer 4x4 dither) + swirling fluffy flakes (zero hail lines)
        env = math.sin(t * math.pi)
        n_puffs = 3
        puffs = [
            (
                w * (0.16 + 0.30 * i) + (t - 0.5) * w * 0.58,
                h * (0.30 + 0.22 * (i % 3)) + math.sin(t * math.tau + i * 1.9) * 2.2,
                rng.uniform(7.5, 11.5) * rad_scale,
                rng.uniform(3.2, 5.0) * rad_scale,
            )
            for i in range(n_puffs)
        ]
        for y in range(2, h - 2):
            for x in range(2, w - 2):
                density_v = 0.0
                for pcx, pcy, rx, ry in puffs:
                    nx = (x - pcx) / max(1.0, rx)
                    ny = (y - pcy) / max(1.0, ry)
                    wave = math.sin(x * 0.32 + t * 5.0 + pcy * 0.1) * 0.14
                    d2 = nx * nx + (ny + wave) * (ny + wave)
                    if d2 < 1.0:
                        density_v = max(density_v, (1.0 - d2) * (0.45 + 0.55 * env))
                if density_v > 0.08:
                    thr = (_BAYER_4X4[y % 4][x % 4] + 0.5) / 16.0
                    if density_v > thr + 0.42:
                        cp[x, y] = c2
                    elif density_v > thr + 0.18:
                        cp[x, y] = c1
                    elif density_v > thr + 0.04:
                        sp[x, y] = c0
        n_fl = max(6, int(8 * cnt_scale))
        for i in range(n_fl):
            bx = rng.uniform(2.0, w - 8.0)
            by = rng.uniform(4.0, h - 5.0)
            fx = 3.0 + ((bx + t * w * rng.uniform(0.55, 0.95)) % (w - 7.0))
            fy = by + math.sin(t * math.tau + i * 1.3) * 3.0 + sin_w * 2.0 * (t - 0.5)
            kind = 3 if i == 0 else (2 if i % 3 == 0 else (1 if i % 2 == 0 else 0))
            if env > 0.18 or i % 2 == 0:
                _draw_fluffy_flake(sp, cp, hp, int(round(fx)), int(round(fy)), kind, c0, c1, c2, c3, w, h, margin=2)

    elif weather_type == "wind_gust":
        # Sweeping horizontal 2px tapered wind ribbon with curling tip & dust specks
        ribbon_y = h * 0.50
        env = math.sin(t * math.pi)
        n_pts = 28
        for i in range(n_pts):
            u = i / (n_pts - 1)
            head = 0.24 + 0.72 * t
            tail = max(0.0, head - 0.62)
            if u < tail or u > head:
                continue
            local = (u - tail) / max(0.01, head - tail)
            rx = 3.0 + u * (w - 9.0)
            ry = ribbon_y + math.sin(u * math.tau * 1.15 - t * 2.5) * (h * 0.16)
            if local > 0.80:
                ca = (local - 0.80) / 0.20 * math.pi * 1.35
                rx += math.cos(ca) * 3.5
                ry -= math.sin(ca) * 4.5
            col = c3 if local > 0.68 and env > 0.28 else (c2 if local > 0.32 else c1)
            ix, iy = int(round(rx)), int(round(ry))
            _safe_px(sp, ix, iy + 1, c0, w, h, margin=2)
            _safe_px(hp if col == c3 else cp, ix, iy, col, w, h, margin=2)
            if 0.20 < local < 0.86:
                _safe_px(cp, ix, iy - 1, c2 if local > 0.5 else c1, w, h, margin=2)
                _safe_px(sp, ix - 1, iy + 1, c0, w, h, margin=2)
        # Secondary swirling ribbon & trailing wind streaks
        for k in range(3):
            du = k * 0.26 + t * 0.88
            if 0.06 < du < 0.90 and t < 0.92:
                dx = 4.0 + du * (w - 9.0)
                dy = ribbon_y + (-6.5 if k == 0 else (6.5 if k == 1 else -1.5)) + math.sin(du * 8.0) * 1.5
                _safe_line(cd, dx - 6, dy, dx, dy, 1, c2 if k == 0 else c1, w, h, margin=2)
                _safe_px(hp, int(round(dx)), int(round(dy)), c3 if k == 0 else c2, w, h, margin=2)

    elif weather_type == "leaf_fall":
        n_lf = max(3, int(4 * cnt_scale))
        leaves = [(rng.uniform(5, w - 6), rng.uniform(0, 1), rng.uniform(3.5, 6.0), rng.choice([1, 2, 3])) for _ in range(n_lf)]
        for bx, phase, sway, tint_i in leaves:
            u = (phase + t) % 1.0
            lx = bx + math.sin((u + phase) * math.tau) * sway
            ly = 3.0 + u * (h - 7.0)
            flip = math.cos((u + phase) * math.tau * 2.0)
            ix, iy = int(round(lx)), int(round(ly))
            main_c = pal[tint_i]
            if abs(flip) < 0.35:
                _safe_px(sp, ix, iy + 1, c0, w, h, margin=2)
                _safe_px(cp, ix, iy, main_c, w, h, margin=2)
                _safe_px(hp, ix + 1, iy, c3, w, h, margin=2)
            else:
                sx = 1 if flip > 0 else -1
                _safe_px(sp, ix, iy + 1, c0, w, h, margin=2)
                _safe_px(sp, ix + sx, iy + 1, c0, w, h, margin=2)
                _safe_px(cp, ix - sx, iy, c0 if tint_i > 1 else c1, w, h, margin=2)
                _safe_px(cp, ix, iy, main_c, w, h, margin=2)
                _safe_px(cp, ix + sx, iy, main_c, w, h, margin=2)
                _safe_px(hp, ix + sx, iy - 1, c3 if tint_i == 3 else c2, w, h, margin=2)

    elif weather_type == "fog_wisp":
        # Strictly binary-alpha ordered Bayer 4x4 dithered drifting mist bank
        shift = t * math.tau
        for y in range(2, h - 2):
            ny = (y - h * 0.5) / (h * 0.42)
            for x in range(2, w - 2):
                nx = (x - w * 0.5) / (w * 0.44)
                ell = 1.0 - (nx * nx + ny * ny)
                if ell <= 0.0:
                    continue
                wave = 0.5 + 0.30 * math.cos(x * math.tau / w + shift) + 0.20 * math.sin(y * math.tau / h - shift * 0.0 + x * math.tau / (w * 0.5))
                dens = max(0.0, min(1.0, ell * (0.55 + 0.55 * wave)))
                thr = (_BAYER_4X4[y % 4][x % 4] + 0.5) / 16.0
                if dens > thr + 0.28:
                    hp[x, y] = c3 if dens > 0.72 else c2
                elif dens > thr + 0.12:
                    cp[x, y] = c2 if dens > 0.52 else c1
                elif dens > thr:
                    sp[x, y] = c0

    elif weather_type == "ember_ash":
        n_em = max(5, int(7 * cnt_scale))
        motes = [(rng.uniform(4, w - 5), rng.uniform(0, 1), rng.uniform(1.5, 3.8), i % 3 != 0) for i in range(n_em)]
        for bx, phase, sway, is_ember in motes:
            u = (phase + t) % 1.0
            my = (h - 4.0) - u * (h - 8.0)
            mx = bx + math.sin((u + phase) * math.tau) * sway
            ix, iy = int(round(mx)), int(round(my))
            if is_ember:
                hot = math.sin((u + phase) * math.tau) > 0.2
                _safe_px(sp, ix, iy + 1, c1, w, h, margin=2)
                _safe_px(cp, ix, iy, c2, w, h, margin=2)
                if hot:
                    _safe_px(hp, ix, iy, c3, w, h, margin=2)
                    _safe_px(cp, ix, iy - 1, c2, w, h, margin=2)
            else:
                _safe_px(sp, ix, iy, c0, w, h, margin=2)
                _safe_px(cp, ix + 1, iy, c1, w, h, margin=2)

    elif weather_type == "arcane_mote":
        # Residual Cascata Arcana mana motes (semantic cyan)
        n_mt = max(4, int(5 * cnt_scale))
        motes = [(rng.uniform(5, w - 6), rng.uniform(5, h - 6), rng.uniform(0, 1)) for _ in range(n_mt)]
        for bx, by, phase in motes:
            u = (phase + t) % 1.0
            mx = bx + math.sin(u * math.tau) * 2.2
            my = by + math.cos(u * math.tau) * 1.8
            pulse = 0.5 + 0.5 * math.sin((u + phase) * math.tau)
            ix, iy = int(round(mx)), int(round(my))
            if pulse > 0.68:
                _draw_diamond(cp, ix, iy, 2, c1, w, h, margin=2)
                _draw_diamond(cp, ix, iy, 1, c2, w, h, margin=2)
                _safe_px(hp, ix, iy, c3, w, h, margin=2)
            elif pulse > 0.32:
                _draw_diamond(cp, ix, iy, 1, c2, w, h, margin=2)
                _safe_px(hp, ix, iy, c3, w, h, margin=2)
            else:
                _safe_px(sp, ix, iy, c0, w, h, margin=2)
                _safe_px(cp, ix, iy, c1, w, h, margin=2)

    elif weather_type == "sand_gust":
        n_sd = max(6, int(10 * cnt_scale))
        for i in range(n_sd):
            by = rng.uniform(4, h - 5)
            bx = rng.uniform(0.0, 0.42) * w
            spd = rng.uniform(0.65, 1.0) * w
            ln = rng.uniform(6.0, 14.0) * rad_scale
            hx = bx + spd * t
            hy = by + math.sin(t * math.pi + i) * 2.2
            tx = hx - ln * cos_w
            ty = hy - ln * sin_w * 0.4
            if hx < w - 2:
                _safe_line(sd, tx, ty + 1, hx, hy + 1, 1, c0, w, h, margin=2)
                _safe_line(cd, tx, ty, hx, hy, 2 if i % 4 == 0 and t < 0.72 else 1, c1 if i % 2 else c2, w, h, margin=2)
                _safe_px(hp, int(round(hx)), int(round(hy)), c3, w, h, margin=2)
        for i in range(5):
            px_x = rng.uniform(4, w - 5) * (0.25 + 0.75 * t)
            px_y = rng.uniform(4, h - 5)
            _safe_px(cp, int(round(px_x)), int(round(px_y)), c2 if i % 2 else c1, w, h, margin=2)

    return _binarize_alpha(shd), _binarize_alpha(core), _binarize_alpha(hi)


def _draw_bolt_polyline(
    gd: ImageDraw.ImageDraw,
    cd: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    outer_w: int,
    core_w: int,
    outline_c: tuple[int, int, int, int],
    outer_c: tuple[int, int, int, int],
    mid_c: tuple[int, int, int, int],
    inner_c: tuple[int, int, int, int],
    core_c: tuple[int, int, int, int],
    w: int,
    h: int,
    top_margin: int = 0,
) -> None:
    for i in range(len(pts) - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        if outer_w >= 4:
            _safe_line(gd, ax, ay, bx, by, outer_w + 2, outline_c, w, h, margin=2, top_margin=top_margin)
        if outer_w >= 2:
            _safe_line(gd, ax, ay, bx, by, outer_w, outer_c, w, h, margin=2, top_margin=top_margin)
        _safe_line(gd, ax, ay, bx, by, max(1, core_w + 1), mid_c, w, h, margin=2, top_margin=top_margin)
        _safe_line(cd, ax, ay, bx, by, max(1, core_w), inner_c, w, h, margin=2, top_margin=top_margin)
        if core_w >= 2:
            _safe_line(cd, ax, ay, bx, by, 1, core_c, w, h, margin=2, top_margin=top_margin)


def _render_lightning_frame(
    variant: str,
    f: int,
    total: int,
    w: int,
    h: int,
    pal: dict[str, str],
    seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    """Return (bolt_glow, bolt_core, bolt_branches, ground_impact) for one frame."""
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    br = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    imp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd, cd, bd, idr = ImageDraw.Draw(glow), ImageDraw.Draw(core), ImageDraw.Draw(br), ImageDraw.Draw(imp)
    ip = imp.load()

    out_c = _rgba(pal["outline"])
    outer_c = _rgba(pal["outer"])
    mid_c = _rgba(pal["mid"])
    inner_c = _rgba(pal["inner"])
    core_c = _rgba(pal["core"])
    scorch_c = _rgba(pal["scorch"])

    rng = random.Random(seed * 613 + 7)
    t = f / max(total - 1, 1)
    gx, gy = w * 0.5, h - 18.0

    if variant in ("sky_strike", "fork_bolt"):
        main_pts = _midpoint_bolt(w * 0.5 + rng.uniform(-5, 5), 0.0, gx, gy, w * 0.16, 4, rng)
        if variant == "fork_bolt":
            split_idx = len(main_pts) // 2
            sx, sy = main_pts[split_idx]
            left_end = (max(8.0, w * 0.24), gy)
            right_end = (min(w - 9.0, w * 0.76), gy)
            left_pts = _midpoint_bolt(sx, sy, left_end[0], left_end[1], w * 0.10, 3, rng)
            right_pts = _midpoint_bolt(sx, sy, right_end[0], right_end[1], w * 0.10, 3, rng)
            trunk_pts = main_pts[: split_idx + 1]
            impact_pts = [left_end, right_end]
        else:
            trunk_pts = main_pts
            left_pts, right_pts = [], []
            impact_pts = [(gx, gy)]

        branches: list[list[tuple[float, float]]] = []
        for bi in (len(trunk_pts) // 4, len(trunk_pts) // 2, (len(trunk_pts) * 3) // 4):
            bi = max(1, min(len(trunk_pts) - 2, bi))
            bx0, by0 = trunk_pts[bi]
            side = -1 if bi % 2 == 0 else 1
            bx1 = max(5.0, min(w - 6.0, bx0 + side * rng.uniform(10.0, 20.0)))
            by1 = min(h - 14.0, by0 + rng.uniform(14.0, 26.0))
            branches.append(_midpoint_bolt(bx0, by0, bx1, by1, 4.5, 2, rng))

        if f <= 1:
            # Telegraph: static ground crackle + thin descending leader
            lead = trunk_pts[: max(2, len(trunk_pts) // (3 if f == 0 else 2))]
            for i in range(len(lead) - 1):
                _safe_line(gd, lead[i][0], lead[i][1], lead[i + 1][0], lead[i + 1][1], 1, mid_c if f == 1 else outer_c, w, h, margin=2, top_margin=0)
            for ix, iy in impact_pts:
                rx = 6.0 + f * 4.0
                _safe_ring_34(ip, ix, iy, rx, rx * 0.50, outer_c if f == 0 else mid_c, w, h, thick=1.0, margin=2)
                for k in range(3 + f * 2):
                    a = rng.uniform(0, math.tau)
                    _safe_px(ip, int(round(ix + math.cos(a) * rx * 0.7)), int(round(iy + math.sin(a) * rx * 0.35)), inner_c, w, h, margin=2)
        elif f in (2, 3, 4):
            # Peak strike (f2, f3) & secondary re-strike flicker (f4)
            ow = 5 if f == 2 else (4 if f == 3 else 3)
            cw = 3 if f == 2 else (2 if f == 3 else 1)
            _draw_bolt_polyline(gd, cd, trunk_pts, ow, cw, out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=0)
            if variant == "fork_bolt":
                _draw_bolt_polyline(gd, cd, left_pts, max(2, ow - 1), max(1, cw - 1), out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=0)
                _draw_bolt_polyline(gd, cd, right_pts, max(2, ow - 1), max(1, cw - 1), out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=0)
            for bpts in branches:
                _draw_bolt_polyline(bd, bd, bpts, 2, 1, out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=0)
            for ix, iy in impact_pts:
                rr = (14.0 if f == 2 else (19.0 if f == 3 else 22.0)) * (0.78 if variant == "fork_bolt" else 1.0)
                _safe_dot(idr, ix, iy, rr * 0.36, core_c if f == 2 else inner_c, w, h, margin=2)
                _safe_ring_34(ip, ix, iy, rr, rr * 0.50, out_c, w, h, thick=1.0, margin=2)
                _safe_ring_34(ip, ix, iy, rr * 0.88, rr * 0.44, mid_c if f != 2 else core_c, w, h, thick=1.5, margin=2)
                for k in range(6):
                    a = k * (math.tau / 6.0) + f * 0.35
                    _safe_line(idr, ix + math.cos(a) * rr * 0.35, iy + math.sin(a) * rr * 0.18, ix + math.cos(a) * rr * 1.15, iy + math.sin(a) * rr * 0.58, 1, inner_c if k % 2 == 0 else mid_c, w, h, margin=2)
        else:
            # Dissipation: broken residual arcs + fading ground scorch ring
            fr = random.Random(seed * 197 + f * 41)
            for i in range(0, len(trunk_pts) - 1):
                if fr.random() < max(0.18, 0.72 - (f - 5) * 0.25):
                    _safe_line(gd, trunk_pts[i][0], trunk_pts[i][1], trunk_pts[i + 1][0], trunk_pts[i + 1][1], 1, outer_c if f >= 6 else mid_c, w, h, margin=2, top_margin=0)
            if f == 5:
                for bpts in branches[:2]:
                    _safe_line(bd, bpts[0][0], bpts[0][1], bpts[-1][0], bpts[-1][1], 1, outer_c, w, h, margin=2, top_margin=0)
            for ix, iy in impact_pts:
                rr = (16.0 if f == 5 else 12.0) * (0.78 if variant == "fork_bolt" else 1.0)
                _safe_ring_34(ip, ix, iy, rr, rr * 0.50, scorch_c if f == total - 1 else outer_c, w, h, thick=1.0, margin=2)
                if f < total - 1:
                    for k in range(3):
                        a = fr.uniform(0, math.tau)
                        _safe_px(ip, int(round(ix + math.cos(a) * rr * 0.5)), int(round(iy - (f - 4) * 4)), mid_c if k == 0 else inner_c, w, h, margin=2)

    elif variant == "ground_scorch":
        cx, cy = w * 0.5, h * 0.52
        rx, ry = w * 0.36, h * 0.30
        # Jagged organic charred crater ellipse with soft Bayer rim
        for y in range(2, h - 2):
            for x in range(2, w - 2):
                nx = (x - cx) / rx
                ny = (y - cy) / ry
                d = math.sqrt(nx * nx + ny * ny)
                ang = math.atan2(ny, nx)
                rag = math.sin(ang * 5.0 + seed) * 0.14 + math.cos(ang * 9.0 - seed) * 0.08
                nd = d + rag
                if nd <= 0.62:
                    ip[x, y] = scorch_c
                elif nd <= 0.86:
                    if (x + y) % 2 == 0:
                        ip[x, y] = scorch_c
                    else:
                        ip[x, y] = out_c
                elif nd <= 1.02:
                    thr = (_BAYER_4X4[y % 4][x % 4] + 0.5) / 16.0
                    if (1.02 - nd) / 0.16 > thr:
                        ip[x, y] = out_c
        # Radial scorch cracks + fading electrical arcs
        for k in range(6):
            a = k * (math.tau / 6.0) + rng.uniform(-0.22, 0.22)
            ex = cx + math.cos(a) * rx * 1.10
            ey = cy + math.sin(a) * ry * 1.10
            _safe_line(idr, cx, cy, ex, ey, 1, scorch_c, w, h, margin=2)
            if t < 0.78 and (k + f) % 2 == 0:
                arc = _midpoint_bolt(cx, cy, cx + math.cos(a) * rx * (0.9 - 0.3 * t), cy + math.sin(a) * ry * (0.9 - 0.3 * t), 2.5, 2, random.Random(seed + k * 31 + f))
                _draw_bolt_polyline(gd, cd, arc, 2 if t < 0.35 else 1, 1, out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=2)
        if t < 0.40:
            _safe_dot(cd, cx, cy, 3.0 * (1.0 - t), core_c, w, h, margin=2)

    elif variant == "sheet_flash_arc":
        y_mid = h * 0.40
        pts = _midpoint_bolt(5.0, y_mid + rng.uniform(-4, 4), w - 6.0, y_mid + rng.uniform(-4, 4), h * 0.16, 4, rng)
        sub1 = _midpoint_bolt(pts[len(pts) // 3][0], pts[len(pts) // 3][1], w * 0.52, h * 0.72, 6.0, 3, rng)
        sub2 = _midpoint_bolt(pts[(len(pts) * 2) // 3][0], pts[(len(pts) * 2) // 3][1], w * 0.80, h * 0.68, 5.0, 2, rng)
        if f == 0:
            _draw_bolt_polyline(gd, cd, pts[: len(pts) // 2], 2, 1, out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=2)
        elif f in (1, 2, 3):
            ow = 4 if f == 1 else (3 if f == 2 else 2)
            cw = 2 if f in (1, 2) else 1
            _draw_bolt_polyline(gd, cd, pts, ow, cw, out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=2)
            _draw_bolt_polyline(bd, bd, sub1, 2, 1, out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=2)
            if f in (1, 2):
                _draw_bolt_polyline(bd, bd, sub2, 2, 1, out_c, outer_c, mid_c, inner_c, core_c, w, h, top_margin=2)
        else:
            fr = random.Random(seed * 73 + f * 17)
            for i in range(len(pts) - 1):
                if fr.random() < max(0.25, 0.75 - (f - 4) * 0.30):
                    _safe_line(gd, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 1, outer_c if f == total - 1 else mid_c, w, h, margin=2, top_margin=2)

    return _binarize_alpha(glow), _binarize_alpha(core), _binarize_alpha(br), _binarize_alpha(imp)


def _render_overlay_frame(
    weather_type: str,
    f: int,
    total: int,
    w: int,
    h: int,
    wind_deg: float,
    density: str,
    seed: int,
) -> tuple[Image.Image, Image.Image]:
    """Return (overlay_far, overlay_near) seamlessly tileable AND loop-exact."""
    far = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    near = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fp, np_ = far.load(), near.load()
    d_mul = {"light": 0.70, "medium": 1.0, "heavy": 1.40}.get(density, 1.0)
    t = f / max(total, 1)
    rng = random.Random(seed * 401 + 17)
    ang = math.radians(wind_deg)
    sin_w, cos_w = math.sin(ang), math.cos(ang)

    if weather_type in ("rain_sheet", "heavy_storm_sheet"):
        is_storm = weather_type == "heavy_storm_sheet"
        pal = [_rgba(c) for c in WEATHER_PALETTES["rain_drop"]]
        n_far = max(12, int((20 if not is_storm else 30) * d_mul))
        n_near = max(8, int((12 if not is_storm else 20) * d_mul))
        dx_tot = -w if is_storm or abs(wind_deg) > 10 else 0
        dy_tot = h
        # Seed uniformly across 4 quadrants so tiling never clumps
        for i in range(n_far):
            bx = ((i % 4) * 0.25 + rng.uniform(0.02, 0.23)) * w
            by = (((i // 4) % 4) * 0.25 + rng.uniform(0.02, 0.23)) * h
            ln = rng.uniform(5.0, 8.0) if not is_storm else rng.uniform(8.0, 12.0)
            hx = (bx + t * dx_tot) % w
            hy = (by + t * dy_tot) % h
            _wrap_line(fp, hx - sin_w * ln, hy - cos_w * ln, hx, hy, pal[1] if not is_storm else pal[0], w, h, thick=1)
        for i in range(n_near):
            bx = ((i % 4) * 0.25 + rng.uniform(0.02, 0.23)) * w
            by = (((i // 4) % 4) * 0.25 + rng.uniform(0.02, 0.23)) * h
            ln = rng.uniform(7.0, 11.0) if not is_storm else rng.uniform(11.0, 16.0)
            hx = (bx + t * dx_tot) % w
            hy = (by + t * dy_tot) % h
            _wrap_line(np_, hx - sin_w * ln, hy - cos_w * ln, hx, hy, pal[2], w, h, thick=1)
            np_[int(round(hx)) % w, int(round(hy)) % h] = pal[3]

    elif weather_type in ("snow_sheet", "blizzard_sheet"):
        is_bliz = weather_type == "blizzard_sheet"
        pal = [_rgba(c) for c in WEATHER_PALETTES["blizzard_gust" if is_bliz else "snow_flake"]]
        c0, c1, c2, c3 = pal
        n_far = max(14, int(18 * d_mul))
        n_near = max(10, int((13 if not is_bliz else 18) * d_mul))
        dx_tot = -w if is_bliz else 0
        dy_tot = h
        if is_bliz:
            # Sparse toroidal wind-swept powdery snowdrift wisps (not a checkered carpet)
            phase = t * math.tau
            for y in range(h):
                wy = y * math.tau / h
                for x in range(w):
                    wx = x * math.tau / w
                    val = (
                        0.32
                        + 0.24 * math.cos(wx + phase + 0.7 * math.sin(2.0 * wy))
                        + 0.20 * math.sin(2.0 * wy - 0.35 * math.cos(wx + phase))
                    )
                    thr = (_BAYER_4X4[y % 4][x % 4] + 0.5) / 16.0
                    if val > thr + 0.52:
                        fp[x, y] = c1
                    elif val > thr + 0.40:
                        fp[x, y] = c0
        for i in range(n_far):
            bx = ((i % 4) * 0.25 + rng.uniform(0.02, 0.23)) * w
            by = (((i // 4) % 4) * 0.25 + rng.uniform(0.02, 0.23)) * h
            sway = math.sin((t + i * 0.17) * math.tau) * (2.6 if not is_bliz else 3.2)
            ix = int(round(bx + sway + t * dx_tot)) % w
            iy = int(round(by + t * dy_tot)) % h
            kind = 1 if i % 3 == 0 else 0
            _draw_wrap_flake(fp, ix, iy, kind, c0, c0, c1, c2, w, h)
        for i in range(n_near):
            bx = ((i % 4) * 0.25 + rng.uniform(0.02, 0.23)) * w
            by = (((i // 4) % 4) * 0.25 + rng.uniform(0.02, 0.23)) * h
            sway = math.sin((t + i * 0.23) * math.tau) * (3.6 if not is_bliz else 4.2)
            turbulence = math.cos((t + i * 0.31) * math.tau) * (1.8 if is_bliz else 0.0)
            ix = int(round(bx + sway + t * dx_tot)) % w
            iy = int(round(by + turbulence + t * dy_tot)) % h
            if i < 2:
                kind = 3
            elif i % 2 == 0:
                kind = 2
            else:
                kind = 1
            _draw_wrap_flake(np_, ix, iy, kind, c0, c1, c2, c3, w, h)

    elif weather_type == "fog_band_sheet":
        pal = [_rgba(c) for c in WEATHER_PALETTES["fog_wisp"]]
        phase = t * math.tau
        for y in range(h):
            wy = y * math.tau / h
            for x in range(w):
                wx = x * math.tau / w
                val = (
                    0.50
                    + 0.24 * math.cos(wx - phase)
                    + 0.16 * math.sin(2.0 * wy + math.cos(wx - phase) * 0.8)
                    + 0.14 * math.cos(2.0 * wx - phase + wy)
                )
                thr = (_BAYER_4X4[y % 4][x % 4] + 0.5) / 16.0
                if val > thr + 0.34:
                    np_[x, y] = pal[2] if val > 0.82 else pal[1]
                elif val > thr + 0.18:
                    fp[x, y] = pal[0]

    return _binarize_alpha(far), _binarize_alpha(near)


def _save_weather_output(
    out: Path,
    layer_specs: list[tuple[str, list[Image.Image], int]],
    merged: list[Image.Image],
    w: int,
    h: int,
    n: int,
    tag_name: str,
    overwrite: bool,
) -> None:
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            ase_layers: list[tuple[str, list[Path], int]] = []
            for lname, frames_imgs, opac in layer_specs:
                paths: list[Path] = []
                for f, fim in enumerate(frames_imgs):
                    fp = tdir / f"{lname}_{f}.png"
                    fim.save(fp)
                    paths.append(fp)
                ase_layers.append((lname, paths, opac))
            _create_layered_aseprite(
                str(out),
                ase_layers,
                w,
                h,
                n,
                [(tag_name, 1, n)],
                None,
                overwrite,
            )
    else:
        strip = Image.new("RGBA", (w * n, h), (0, 0, 0, 0))
        for f, fm in enumerate(merged):
            strip.alpha_composite(fm, (f * w, 0))
        with staged(out, overwrite) as tmp_out:
            strip.save(tmp_out, "PNG")


@mcp.tool()
async def generate_weather_particle_strip(
    output_path: str,
    weather_type: str = "rain_drop",
    width: int = 32,
    height: int = 32,
    frames: int = 6,
    duration_ms: int = 75,
    wind_deg: float = -15.0,
    intensity: str = "medium",
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a binary-alpha top-down weather particle strip (.png) or layered .aseprite."""
    if weather_type not in WEATHER_PARTICLE_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown weather_type '{weather_type}'. Choices: {WEATHER_PARTICLE_TYPES}"})
    w, h, n = max(24, int(width)), max(24, int(height)), max(2, int(frames))
    pal = [_rgba(c) for c in WEATHER_PALETTES[weather_type]]
    l_shd, l_core, l_hi, merged = [], [], [], []
    for f in range(n):
        ls, lc, lh = _render_particle_frame(weather_type, f, n, w, h, pal, float(wind_deg), intensity, int(seed))
        l_shd.append(ls)
        l_core.append(lc)
        l_hi.append(lh)
        comp = Image.alpha_composite(ls, lc)
        comp = Image.alpha_composite(comp, lh)
        merged.append(_binarize_alpha(comp))

    out = Path(output_path)
    _save_weather_output(
        out,
        [("weather_shadow", l_shd, 255), ("weather_core", l_core, 255), ("weather_highlight", l_hi, 255)],
        merged,
        w,
        h,
        n,
        weather_type,
        overwrite,
    )
    return json.dumps({
        "ok": True,
        "output": str(out),
        "weather_type": weather_type,
        "frames": n,
        "duration_ms": int(duration_ms),
        "cell_size": [w, h],
        "loop": weather_type in _LOOPING_PARTICLES,
    })


@mcp.tool()
async def generate_lightning_event(
    output_path: str,
    variant: str = "sky_strike",
    width: int = 64,
    height: int = 128,
    frames: int = 8,
    duration_ms: int = 55,
    palette: str = "storm_blue",
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a dramatic 3-phase lightning strike, fork bolt, ground scorch, or sheet flash arc."""
    if variant not in LIGHTNING_VARIANTS:
        return json.dumps({"ok": False, "error": f"Unknown variant '{variant}'. Choices: {LIGHTNING_VARIANTS}"})
    if palette not in LIGHTNING_PALETTES:
        return json.dumps({"ok": False, "error": f"Unknown palette '{palette}'. Choices: {sorted(LIGHTNING_PALETTES)}"})
    w, h, n = max(32, int(width)), max(32, int(height)), max(4, int(frames))
    pal = LIGHTNING_PALETTES[palette]
    l_gl, l_co, l_br, l_im, merged = [], [], [], [], []
    for f in range(n):
        lg, lc, lb, li = _render_lightning_frame(variant, f, n, w, h, pal, int(seed))
        l_gl.append(lg)
        l_co.append(lc)
        l_br.append(lb)
        l_im.append(li)
        comp = Image.alpha_composite(li, lg)
        comp = Image.alpha_composite(comp, lb)
        comp = Image.alpha_composite(comp, lc)
        merged.append(_binarize_alpha(comp))

    out = Path(output_path)
    _save_weather_output(
        out,
        [("ground_impact", l_im, 255), ("bolt_glow", l_gl, 255), ("bolt_branches", l_br, 255), ("bolt_core", l_co, 255)],
        merged,
        w,
        h,
        n,
        variant,
        overwrite,
    )
    return json.dumps({
        "ok": True,
        "output": str(out),
        "variant": variant,
        "palette": palette,
        "frames": n,
        "duration_ms": int(duration_ms),
        "cell_size": [w, h],
        "allow_top_entry": variant in ("sky_strike", "fork_bolt"),
    })


@mcp.tool()
async def generate_weather_tile_overlay(
    output_path: str,
    weather_type: str = "rain_sheet",
    width: int = 64,
    height: int = 64,
    frames: int = 6,
    duration_ms: int = 70,
    wind_deg: float = -15.0,
    density: str = "medium",
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a toroidally seamless & loop-exact weather tile overlay (.png strip or .aseprite)."""
    if weather_type not in WEATHER_OVERLAY_TYPES:
        return json.dumps({"ok": False, "error": f"Unknown weather_type '{weather_type}'. Choices: {WEATHER_OVERLAY_TYPES}"})
    w, h, n = max(32, int(width)), max(32, int(height)), max(2, int(frames))
    l_far, l_near, merged = [], [], []
    for f in range(n):
        lf, ln = _render_overlay_frame(weather_type, f, n, w, h, float(wind_deg), density, int(seed))
        l_far.append(lf)
        l_near.append(ln)
        merged.append(_binarize_alpha(Image.alpha_composite(lf, ln)))

    out = Path(output_path)
    _save_weather_output(
        out,
        [("overlay_far", l_far, 255), ("overlay_near", l_near, 255)],
        merged,
        w,
        h,
        n,
        weather_type,
        overwrite,
    )
    return json.dumps({
        "ok": True,
        "output": str(out),
        "weather_type": weather_type,
        "frames": n,
        "duration_ms": int(duration_ms),
        "cell_size": [w, h],
        "tileable": True,
        "loop_exact": True,
    })


@mcp.tool()
async def compose_weather_scene(
    base_floor_path: str,
    output_path: str,
    weather_preset: str = "storm",
    actor_paths: list[str] | None = None,
    frames: int = 8,
    width: int = 256,
    height: int = 160,
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Compose a top-down weather diorama strip (.png) or animated .gif over a real floor tile."""
    w, h, n = max(64, int(width)), max(64, int(height)), max(2, int(frames))
    base = Image.new("RGBA", (w, h), (38, 36, 44, 255))
    fp = Path(base_floor_path)
    if fp.is_file():
        with Image.open(fp) as raw:
            tile = raw.convert("RGBA")
        for y in range(0, h, tile.height):
            for x in range(0, w, tile.width):
                base.alpha_composite(tile.crop((0, 0, min(tile.width, w - x), min(tile.height, h - y))), (x, y))

    preset = weather_preset.lower()
    tint_map = {
        "storm": (0.64, 0.72, 0.88),
        "rain": (0.78, 0.84, 0.94),
        "blizzard": (0.76, 0.86, 1.00),
        "snow": (0.86, 0.92, 1.00),
        "fog": (0.80, 0.86, 0.92),
        "sandstorm": (1.00, 0.84, 0.62),
        "arcane_mist": (0.72, 0.88, 0.94),
    }
    tr, tg, tb = tint_map.get(preset, (0.82, 0.86, 0.94))
    tinted = base.copy()
    tp = tinted.load()
    for y in range(h):
        for x in range(w):
            r, g, b, _ = tp[x, y]
            tp[x, y] = (min(255, int(r * tr)), min(255, int(g * tg)), min(255, int(b * tb)), 255)

    actors: list[Image.Image] = []
    for ap in actor_paths or []:
        p = Path(ap)
        if p.is_file():
            with Image.open(p) as raw:
                cell = raw.convert("RGBA")
            if cell.width >= 80 and cell.height >= 80:
                cell = cell.crop((0, 0, 80, 80))
            actors.append(cell)

    out_frames: list[Image.Image] = []
    ov_type = {
        "storm": "heavy_storm_sheet",
        "rain": "rain_sheet",
        "snow": "snow_sheet",
        "blizzard": "blizzard_sheet",
        "fog": "fog_band_sheet",
        "arcane_mist": "fog_band_sheet",
    }.get(preset, "rain_sheet")

    for f in range(n):
        fr = tinted.copy()
        if preset == "storm" and f in (2, 3):
            dr = ImageDraw.Draw(fr)
            flash = Image.new("RGBA", (w, h), (210, 232, 255, 72 if f == 2 else 36))
            fr = Image.alpha_composite(fr, flash)
        for idx, act in enumerate(actors):
            ax = int(w * (0.28 + idx * 0.24) - act.width * 0.5)
            ay = int(h * 0.72 - act.height * 0.78)
            sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(sh).ellipse([ax + 24, ay + act.height - 20, ax + act.width - 24, ay + act.height - 8], fill=(10, 10, 16, 150))
            fr = Image.alpha_composite(fr, sh)
            fr.alpha_composite(act, (ax, ay))

        lf, ln = _render_overlay_frame(ov_type, f, n, 64, 64, -22.0 if preset in ("storm", "blizzard") else -12.0, "heavy" if preset in ("storm", "blizzard") else "medium", int(seed))
        ov = Image.alpha_composite(lf, ln)
        for yy in range(0, h, 64):
            for xx in range(0, w, 64):
                fr.alpha_composite(ov.crop((0, 0, min(64, w - xx), min(64, h - yy))), (xx, yy))

        if preset == "storm":
            lg, lc, lb, li = _render_lightning_frame("sky_strike", f, n, 64, 128, LIGHTNING_PALETTES["storm_blue"], int(seed))
            bolt = Image.alpha_composite(li, lg)
            bolt = Image.alpha_composite(bolt, lb)
            bolt = Image.alpha_composite(bolt, lc)
            fr.alpha_composite(bolt, (w // 2 + 24, max(0, h - 142)))
        elif preset in ("rain", "storm"):
            ls, lc, lh = _render_particle_frame("rain_splash", f, n, 32, 32, [_rgba(c) for c in WEATHER_PALETTES["rain_splash"]], 0.0, "medium", int(seed) + f)
            sp = Image.alpha_composite(Image.alpha_composite(ls, lc), lh)
            fr.alpha_composite(sp, (w // 3, int(h * 0.68)))
        elif preset == "sandstorm":
            ls, lc, lh = _render_particle_frame("sand_gust", f, n, 48, 32, [_rgba(c) for c in WEATHER_PALETTES["sand_gust"]], -18.0, "heavy", int(seed))
            sg = Image.alpha_composite(Image.alpha_composite(ls, lc), lh)
            fr.alpha_composite(sg, (w // 4, int(h * 0.40)))
        elif preset == "arcane_mist":
            ls, lc, lh = _render_particle_frame("arcane_mote", f, n, 32, 32, [_rgba(c) for c in WEATHER_PALETTES["arcane_mote"]], 0.0, "medium", int(seed))
            am = Image.alpha_composite(Image.alpha_composite(ls, lc), lh)
            fr.alpha_composite(am, (w // 2 - 16, h // 2 - 20))

        fr.putalpha(255)
        out_frames.append(fr)

    out = Path(output_path)
    if out.suffix.lower() == ".gif":
        with staged(out, overwrite) as tmp_out:
            out_frames[0].save(tmp_out, format="GIF", save_all=True, append_images=out_frames[1:], duration=100, loop=0, disposal=2)
    else:
        strip = Image.new("RGBA", (w * n, h), (0, 0, 0, 255))
        for f, fm in enumerate(out_frames):
            strip.alpha_composite(fm, (f * w, 0))
        with staged(out, overwrite) as tmp_out:
            strip.save(tmp_out, "PNG")

    return json.dumps({"ok": True, "output": str(out), "preset": preset, "frames": n, "size": [w, h]})


@mcp.tool()
async def audit_weather_fx(
    path: str,
    expected_frames: int | None = None,
    cell_width: int | None = None,
    cell_height: int | None = None,
    check_tileable: bool = False,
    check_loop: bool = False,
    allow_top_entry: bool = False,
    max_colors: int = 24,
) -> str:
    """Audit a weather particle, lightning, or tileable overlay strip for alpha, palette, seams, and loop invariants."""
    p = Path(path)
    if not p.is_file():
        return json.dumps({"valid": False, "issues": [f"File not found: {path}"]})
    with Image.open(p) as raw:
        im = raw.convert("RGBA")
    w, h = im.size
    cw = int(cell_width) if cell_width and cell_width > 0 else (h if w >= h and w % h == 0 else w)
    ch = int(cell_height) if cell_height and cell_height > 0 else h
    frames = max(1, w // max(1, cw))

    half_alpha = 0
    edge_bleed_frames: list[int] = []
    empty_frames: list[int] = []
    quad_fail_frames: list[int] = []
    unique_rgb: set[tuple[int, int, int]] = set()
    frame_areas: list[int] = []

    for fi in range(frames):
        cell = im.crop((fi * cw, 0, (fi + 1) * cw, ch))
        px = cell.load()
        area = 0
        bleed = False
        q = [0, 0, 0, 0]
        hx, hy = cw // 2, ch // 2
        for y in range(ch):
            for x in range(cw):
                r, g, b, a = px[x, y]
                if 0 < a < 255:
                    half_alpha += 1
                if a >= 128:
                    area += 1
                    unique_rgb.add((r, g, b))
                    q[(0 if x < hx else 1) + (0 if y < hy else 2)] += 1
                    if not check_tileable:
                        if x == 0 or x == cw - 1 or y == ch - 1 or (not allow_top_entry and y == 0):
                            bleed = True
        frame_areas.append(area)
        if bleed:
            edge_bleed_frames.append(fi + 1)
        if area == 0:
            empty_frames.append(fi + 1)
        if check_tileable and min(q) == 0:
            quad_fail_frames.append(fi + 1)

    issues: list[str] = []
    if expected_frames is not None and expected_frames > 0 and frames != expected_frames:
        issues.append(f"Expected {expected_frames} frames, got {frames}")
    if cell_width is not None and cw != cell_width:
        issues.append(f"Expected cell_width {cell_width}, got {cw}")
    if cell_height is not None and ch != cell_height:
        issues.append(f"Expected cell_height {cell_height}, got {ch}")
    if half_alpha > 0:
        issues.append(f"Found {half_alpha} semi-transparent pixels (binary alpha required)")
    if len(unique_rgb) > max_colors:
        issues.append(f"Color budget exceeded: {len(unique_rgb)} > {max_colors}")
    if not check_tileable and edge_bleed_frames:
        issues.append(f"Edge bleed on frames: {edge_bleed_frames}")
    if len(empty_frames) > 1 or (frames == 1 and len(empty_frames) == 1):
        issues.append(f"Too many empty frames: {empty_frames}")
    if check_tileable and quad_fail_frames:
        issues.append(f"Tileable quadrant clumping on frames: {quad_fail_frames}")
    if check_loop and len(frame_areas) >= 2:
        hi_a = max(frame_areas[0], frame_areas[-1], 1)
        diff = abs(frame_areas[-1] - frame_areas[0]) / hi_a
        if diff > 0.45:
            issues.append(f"Loop discontinuity between first ({frame_areas[0]}) and last ({frame_areas[-1]}) frame ({diff:.2f} > 0.45)")

    return json.dumps({
        "valid": len(issues) == 0,
        "frames": frames,
        "cell_size": [cw, ch],
        "unique_colors": len(unique_rgb),
        "half_alpha_pixels": half_alpha,
        "edge_bleed_frames": edge_bleed_frames,
        "empty_frames": empty_frames,
        "frame_areas": frame_areas,
        "issues": issues,
    })
