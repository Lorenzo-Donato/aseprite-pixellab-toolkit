"""Deterministic pixel-art particle, VFX, and looping projectile generators + QA audits.

Engine-neutral, strictly binary alpha (0 or 255), layered .aseprite output
(`vfx_outline`, `vfx_core`, `vfx_particles` or `vfx_trail`) or horizontal PNG
strip export. Designed for crisp dark-fantasy readability at 1x gameplay scale.
"""
from __future__ import annotations

import json
import math
import random
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .. import mcp
from ..core.storage import reset_selection, sprite_header, staged
from .anatomy import _create_layered_aseprite
from .motion import render_frames
from .reference import _size, rgb

PARTICLE_PRESETS: dict[str, dict] = {
    "hit_spark": {"palette": ["#C64735", "#F08C3A", "#FFC668", "#FFF5D4"], "outline": "#180F22"},
    "slash_arc": {"palette": ["#5C6A86", "#A4B8D4", "#DCE6F2", "#FFF8E6"], "outline": "#180F22"},
    "fire_burst": {"palette": ["#4A2622", "#B83B24", "#F28A2E", "#FFE89A"], "outline": "#180F22"},
    "ice_shatter": {"palette": ["#2E5E84", "#5BA6CC", "#AEE6F5", "#F2FDFF"], "outline": "#141828"},
    "arcane_pulse": {"palette": ["#265B7A", "#389EB0", "#6FD8D0", "#DDFEFE"], "outline": "#121626"},
    "blood_splatter": {"palette": ["#4A121C", "#881D28", "#BF3238", "#E86A62"], "outline": "#1A0A10"},
    "poison_cloud": {"palette": ["#2E4A26", "#4E8232", "#88C24A", "#D4F088"], "outline": "#141E12"},
    "shadow_wisp": {"palette": ["#241634", "#4A2A6B", "#7E4EB0", "#C498EA"], "outline": "#100818"},
    "dust_puff": {"palette": ["#4C4238", "#7A6B58", "#A89880", "#D4C6AE"], "outline": "#1E1916"},
    "heal_motes": {"palette": ["#2F6B4E", "#52A86E", "#98DC8E", "#EDFFD4"], "outline": "#122018"},
}

PROJECTILE_PRESETS: dict[str, dict] = {
    "fireball": {"palette": ["#8E2A1E", "#D96024", "#FFA838", "#FFF0B0"], "outline": "#180F22"},
    "arcane_bolt": {"palette": ["#235674", "#3694AC", "#6FD8D0", "#E4FFFF"], "outline": "#121626"},
    "ice_shard": {"palette": ["#2E5A82", "#5AA8CE", "#B0ECFA", "#F4FEFF"], "outline": "#141828"},
    "shadow_orb": {"palette": ["#221432", "#4C2C72", "#8856BE", "#D4AEF6"], "outline": "#100818"},
    "poison_glob": {"palette": ["#2A4624", "#508830", "#8EC846", "#DCF690"], "outline": "#141E12"},
    "arrow_trail": {"palette": ["#4E3B2C", "#8A6B4A", "#C4CAD4", "#FFF4D8"], "outline": "#181016"},
}


def _rgba(hex_color: str) -> tuple[int, int, int, int]:
    r, g, b = rgb(hex_color)
    return (r, g, b, 255)


def _resolve_palette(preset_map: dict, preset: str, palette: list[str] | None) -> list[tuple[int, int, int, int]]:
    if preset not in preset_map:
        raise ValueError(f"Unknown preset '{preset}'. Choices: {sorted(preset_map)}")
    src = palette if palette is not None else preset_map[preset]["palette"]
    if len(src) < 2:
        raise ValueError("palette must contain at least 2 #RRGGBB colors")
    cols = [_rgba(c) for c in src]
    while len(cols) < 4:
        cols.append(cols[-1])
    return cols[:4]


def _add_outline(core: Image.Image, parts: Image.Image, outline_rgba: tuple[int, int, int, int] | None) -> Image.Image:
    w, h = core.size
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if outline_rgba is None:
        return out
    ca = core.getchannel("A").load()
    pa = parts.getchannel("A").load()
    op = out.load()
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if ca[x, y] or pa[x, y]:
                continue
            if (
                ca[x - 1, y] or ca[x + 1, y] or ca[x, y - 1] or ca[x, y + 1]
                or pa[x - 1, y] or pa[x + 1, y] or pa[x, y - 1] or pa[x, y + 1]
            ):
                op[x, y] = outline_rgba
    return out


def _dot(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, col: tuple[int, int, int, int], w: int, h: int) -> None:
    ix, iy = int(round(x)), int(round(y))
    ir = max(0, int(round(r)))
    # Keep a 2px border clear so outlines never clip at the canvas edge.
    x0 = max(2, ix - ir)
    y0 = max(2, iy - ir)
    x1 = min(w - 3, ix + ir)
    y1 = min(h - 3, iy + ir)
    if x1 < x0 or y1 < y0:
        return
    if ir <= 0:
        draw.point((x0, y0), fill=col)
    else:
        draw.ellipse([x0, y0, x1, y1], fill=col)


def _line_px(draw: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float, width: int, col: tuple[int, int, int, int], w: int, h: int) -> None:
    steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 1.5))
    r = max(0.0, (width - 1) * 0.5)
    for i in range(steps + 1):
        t = i / steps
        _dot(draw, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, col, w, h)


def _render_particle_frame(
    preset: str,
    f: int,
    total: int,
    w: int,
    h: int,
    pal: list[tuple[int, int, int, int]],
    outline_rgba: tuple[int, int, int, int] | None,
    seed: int,
    loop: bool,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Return (outline_layer, core_layer, particles_layer) for one frame."""
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    parts = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    pd = ImageDraw.Draw(parts)
    cx, cy = w * 0.5, h * 0.5
    s = min(w, h) * 0.5 - 4.0
    t = (f / max(total, 1)) if loop else (f / max(total - 1, 1))
    env = 0.45 + 0.55 * math.sin(t * math.pi * 2.0) ** 2 if loop else math.sin(min(1.0, t) * math.pi)
    rng = random.Random(seed * 997 + 13)
    c0, c1, c2, c3 = pal

    if preset == "hit_spark":
        rad = s * (0.28 + 0.62 * t)
        if t < 0.55:
            _dot(cd, cx, cy, s * 0.24 * (1.0 - t * 0.7), c3, w, h)
            _dot(cd, cx, cy, s * 0.14 * (1.0 - t * 0.8), c2, w, h)
        for i in range(8):
            ang = i * (math.pi / 4.0) + rng.uniform(-0.1, 0.1)
            major = (i % 2 == 0)
            if not major and t > 0.72:
                continue
            r0 = rad * (0.18 if t < 0.3 else min(0.92, 0.42 + (t - 0.3) * 0.72))
            r1 = rad * (1.0 if major else 0.68)
            col = c3 if (major and t < 0.35) else (c2 if (major and t < 0.75) else c1)
            _line_px(pd, cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
                     cx + math.cos(ang) * r1, cy + math.sin(ang) * r1,
                     2 if (major and t < 0.52) else 1, col, w, h)
        # Broken expanding shock arcs that dissipate before the final frame.
        if t < 0.76:
            for seg in range(4):
                a0 = seg * (math.pi / 2.0) + 0.28
                for k in range(7 if t < 0.5 else 4):
                    a = a0 + k * 0.08
                    _dot(pd, cx + math.cos(a) * rad * 0.72, cy + math.sin(a) * rad * 0.72, 0.0, c0 if t > 0.45 else c1, w, h)

    elif preset == "slash_arc":
        a_start = -math.pi * 0.72 + t * math.pi * 0.55
        a_end = -math.pi * 0.50 + min(1.0, t * 1.45) * math.pi * 1.15
        radius = s * 0.72
        steps = 28
        for i in range(steps + 1):
            u = i / steps
            ang = a_start + (a_end - a_start) * u
            thick = max(0.0, (1.0 - abs(u - 0.78) * 1.8) * s * 0.20 * (0.4 + 0.7 * env))
            col = c3 if u > 0.74 and t < 0.7 else (c2 if u > 0.45 else (c1 if u > 0.2 else c0))
            _dot(cd, cx + math.cos(ang) * radius, cy + math.sin(ang) * radius * 0.86, thick, col, w, h)
        for i in range(6):
            ang = a_start + rng.uniform(0.1, 1.0) * (a_end - a_start)
            off = rng.uniform(0.1, 0.35) * s * t
            _dot(pd, cx + math.cos(ang) * (radius + off), cy + math.sin(ang) * (radius + off) * 0.86, 1.0 if t < 0.6 else 0.0, c3 if i % 2 == 0 else c2, w, h)

    elif preset == "fire_burst":
        # Expanding billowing flame lobes with dark smoke rim on fade.
        if 0.12 <= t <= 0.68:
            ring_r = s * (0.28 + 0.70 * t)
            for k in range(36):
                ang = k * (math.pi * 2.0 / 36.0)
                if k % 3 != 0 or t < 0.5:
                    _dot(pd, cx + math.cos(ang) * ring_r, cy + math.sin(ang) * ring_r, 0.6, c1 if t < 0.45 else c0, w, h)
        lobes = [(rng.uniform(0, math.tau), rng.uniform(0.15, 0.55), rng.uniform(0.22, 0.38)) for _ in range(9)]
        for ang, dist, sz in lobes:
            px = cx + math.cos(ang) * s * dist * (0.2 + 0.9 * t)
            py = cy + math.sin(ang) * s * dist * (0.2 + 0.9 * t) - s * 0.14 * t
            rad = s * sz * max(0.12, env * 1.15)
            col = c0 if t > 0.62 else (c1 if t > 0.40 else c2)
            _dot(cd, px, py, rad, col, w, h)
        if t < 0.72:
            _dot(cd, cx, cy - s * 0.06 * t, s * 0.34 * (1.0 - t * 0.85), c3 if t < 0.42 else c2, w, h)
        for i in range(6):
            ang = rng.uniform(0, math.tau)
            r = s * (0.3 + 0.65 * t) * rng.uniform(0.7, 1.0)
            _dot(pd, cx + math.cos(ang) * r, cy + math.sin(ang) * r - s * 0.2 * t, 0.7 if t < 0.6 else 0.0, c3 if i < 2 else c2, w, h)

    elif preset == "ice_shatter":
        rad = s * (0.18 + 0.72 * t)
        if t < 0.45:
            _dot(cd, cx, cy, s * 0.28 * (1.0 - t), c3, w, h)
        for i in range(7):
            ang = i * (math.tau / 7.0) + rng.uniform(-0.18, 0.18)
            r0 = rad * (0.15 + 0.45 * t)
            r1 = r0 + s * rng.uniform(0.18, 0.34) * max(0.25, 1.0 - t * 0.55)
            _line_px(cd, cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
                     cx + math.cos(ang) * r1, cy + math.sin(ang) * r1,
                     3 if t < 0.45 else 2, c1 if t > 0.55 else c2, w, h)
            _dot(pd, cx + math.cos(ang) * r1, cy + math.sin(ang) * r1, 0.6, c3, w, h)
        for i in range(8):
            ang = rng.uniform(0, math.tau)
            rr = s * (0.2 + 0.78 * t) * rng.uniform(0.6, 1.0)
            _dot(pd, cx + math.cos(ang) * rr, cy + math.sin(ang) * rr + s * 0.12 * t * t, 0.5, c3 if i % 2 == 0 else c2, w, h)

    elif preset == "arcane_pulse":
        r_outer = s * (0.22 + 0.72 * t)
        for k in range(36):
            ang = k * (math.tau / 36.0)
            if t < 0.85:
                _dot(cd, cx + math.cos(ang) * r_outer, cy + math.sin(ang) * r_outer, 0.8 if t < 0.5 else 0.0, c2 if k % 2 == 0 else c1, w, h)
        if t > 0.15:
            r_in = s * 0.48 * (1.0 - abs(t - 0.55))
            for k in range(4):
                ang = k * (math.pi / 2.0) + t * math.pi * 0.5
                _line_px(pd, cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in,
                         cx + math.cos(ang + math.pi / 2.0) * r_in, cy + math.sin(ang + math.pi / 2.0) * r_in,
                         1, c3 if t < 0.6 else c2, w, h)
        if t < 0.55:
            _dot(cd, cx, cy, s * 0.22 * (1.0 - t), c3, w, h)
        for i in range(6):
            ang = i * (math.tau / 6.0) + t * math.pi * 1.4
            rr = s * (0.3 + 0.58 * t)
            _dot(pd, cx + math.cos(ang) * rr, cy + math.sin(ang) * rr, 1.0 if t < 0.65 else 0.0, c3 if i % 2 == 0 else c2, w, h)

    elif preset == "blood_splatter":
        base_ang = rng.uniform(-0.35, 0.35)
        for i in range(12):
            ang = base_ang + rng.uniform(-0.85, 0.85)
            spd = rng.uniform(0.35, 0.98)
            px = cx - s * 0.18 + math.cos(ang) * s * spd * (0.15 + 0.9 * t)
            py = cy + math.sin(ang) * s * spd * (0.15 + 0.9 * t) + s * 0.48 * (t ** 2)
            rad = s * rng.uniform(0.08, 0.18) * max(0.18, 1.0 - t * 0.68)
            col = c3 if (i < 3 and t < 0.35) else (c2 if i % 2 == 0 else c1)
            target_d = cd if i < 6 else pd
            _dot(target_d, px, py, rad, col, w, h)
        if t < 0.38:
            _dot(cd, cx - s * 0.12, cy, s * 0.22 * (1.0 - t * 1.5), c2, w, h)

    elif preset == "poison_cloud":
        puffs = [(rng.uniform(0, math.tau), rng.uniform(0.08, 0.48), rng.uniform(0.22, 0.36)) for _ in range(8)]
        for ang, dist, sz in puffs:
            px = cx + math.cos(ang + t * 0.6) * s * dist * (0.35 + 0.75 * t)
            py = cy + math.sin(ang) * s * dist * (0.3 + 0.55 * t) - s * 0.18 * t
            rad = s * sz * max(0.18, env * 1.1)
            _dot(cd, px, py, rad, c0, w, h)
            _dot(cd, px - 1, py - 1, rad * 0.72, c1 if t > 0.55 else c2, w, h)
        for i in range(6):
            bx = cx + rng.uniform(-0.55, 0.55) * s
            by = cy + s * 0.2 - t * s * rng.uniform(0.55, 0.95)
            _dot(pd, bx, by, 1.2 if t < 0.65 else 0.5, c3 if i % 2 == 0 else c2, w, h)

    elif preset == "shadow_wisp":
        for i in range(5):
            ang0 = i * (math.tau / 5.0) + t * math.pi * 1.2
            for k in range(10):
                u = k / 9.0
                ang = ang0 + u * 1.25
                rr = s * (0.14 + 0.72 * u * (0.35 + 0.65 * env))
                col = c3 if (u < 0.25 and t < 0.6) else (c2 if u < 0.55 else (c1 if u < 0.8 else c0))
                _dot(cd if k < 6 else pd, cx + math.cos(ang) * rr, cy + math.sin(ang) * rr - s * 0.12 * t,
                     s * 0.12 * (1.0 - u * 0.65) * max(0.25, env), col, w, h)

    elif preset == "dust_puff":
        for i in range(9):
            ang = math.pi + rng.uniform(-0.4, 0.4) if i % 2 == 0 else rng.uniform(-0.4, 0.4)
            dist = rng.uniform(0.15, 0.72)
            px = cx + math.cos(ang) * s * dist * (0.2 + 0.85 * t)
            py = cy + s * 0.16 - abs(math.sin(ang)) * s * 0.25 * t - rng.uniform(0.0, 0.22) * s * t
            rad = s * rng.uniform(0.16, 0.28) * max(0.12, env)
            _dot(cd if i < 5 else pd, px, py, rad, c0 if t > 0.65 else (c1 if t > 0.4 else c2), w, h)
        if t < 0.45:
            _dot(cd, cx, cy + s * 0.18, s * 0.20 * (1.0 - t), c3, w, h)

    elif preset == "heal_motes":
        # Ground halo + rising pixel plus-signs.
        ring_r = s * (0.45 + 0.25 * env)
        for k in range(28):
            ang = k * (math.tau / 28.0)
            _dot(cd, cx + math.cos(ang) * ring_r, cy + s * 0.34 + math.sin(ang) * ring_r * 0.35, 0.6, c1 if k % 2 == 0 else c2, w, h)
        for i in range(7):
            mx = cx + rng.uniform(-0.55, 0.55) * s
            phase = (t + rng.uniform(0.0, 1.0)) % 1.0 if loop else t
            my = cy + s * 0.36 - phase * s * 1.15
            col = c3 if phase < 0.45 else c2
            _dot(pd, mx, my, 0.0, col, w, h)
            if i < 4 and env > 0.35:
                _dot(pd, mx - 1, my, 0.0, c1, w, h)
                _dot(pd, mx + 1, my, 0.0, c1, w, h)
                _dot(pd, mx, my - 1, 0.0, col, w, h)
                _dot(pd, mx, my + 1, 0.0, c1, w, h)

    outline = _add_outline(core, parts, outline_rgba)
    return outline, core, parts


def _render_projectile_frame(
    preset: str,
    f: int,
    total: int,
    w: int,
    h: int,
    pal: list[tuple[int, int, int, int]],
    outline_rgba: tuple[int, int, int, int] | None,
    seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Return seamless looping (+X facing) (outline_layer, trail_layer, core_layer)."""
    trail = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(trail)
    cd = ImageDraw.Draw(core)
    cy = h * 0.5
    head_x = w * 0.66
    s = min(w, h) * 0.5 - 3.0
    phase = f * (math.tau / max(total, 1))
    c0, c1, c2, c3 = pal
    rng = random.Random(seed * 313 + 7)

    if preset == "fireball":
        for i in range(6):
            u = i / 5.0
            tx = head_x - u * w * 0.48
            ty = cy + math.sin(phase - u * 4.2 + i) * s * 0.16 * u
            _dot(td, tx, ty, s * (0.42 - 0.30 * u), c0 if u > 0.65 else (c1 if u > 0.3 else c2), w, h)
        _dot(cd, head_x, cy, s * 0.40, c2, w, h)
        _dot(cd, head_x + 1, cy, s * 0.25, c3, w, h)
        for k in range(3):
            ox = head_x - ((phase / math.tau + k / 3.0) % 1.0) * w * 0.52
            oy = cy + math.sin(phase * 2.0 + k * 2.1) * s * 0.30
            _dot(td, ox, oy, 0.5, c2 if k % 2 == 0 else c3, w, h)

    elif preset == "arcane_bolt":
        for i in range(10):
            u = i / 9.0
            tx = head_x - u * w * 0.50
            ty = cy + math.sin(phase * 2.0 - u * 6.0) * s * 0.18 * (0.3 + u)
            _dot(td, tx, ty, s * (0.24 - 0.16 * u), c0 if u > 0.6 else (c1 if u > 0.25 else c2), w, h)
        _dot(cd, head_x, cy, s * 0.30 + math.sin(phase) * 0.6, c2, w, h)
        _dot(cd, head_x + 1, cy, s * 0.16, c3, w, h)
        for k in range(2):
            ang = phase + k * math.pi
            _dot(td, head_x + math.cos(ang) * s * 0.38, cy + math.sin(ang) * s * 0.38, 0.6, c3, w, h)

    elif preset == "ice_shard":
        # Crisp crystal arrowhead pointing +X with shimmering frost wake.
        pts = [(head_x + s * 0.42, cy), (head_x - s * 0.18, cy - s * 0.30), (head_x - s * 0.32, cy), (head_x - s * 0.18, cy + s * 0.30)]
        pts = [(max(2, min(w - 3, int(round(x)))), max(2, min(h - 3, int(round(y))))) for x, y in pts]
        cd.polygon(pts, fill=c1)
        _line_px(cd, head_x - s * 0.22, cy - 1, head_x + s * 0.34, cy, 1, c3, w, h)
        for k in range(4):
            off = ((phase / math.tau + k / 4.0) % 1.0)
            _dot(td, head_x - s * 0.35 - off * w * 0.34, cy + math.sin(k * 2.2) * s * 0.22, 0.6 if off < 0.6 else 0.0, c2 if k % 2 == 0 else c3, w, h)

    elif preset == "shadow_orb":
        pulse = math.sin(phase) * 0.8
        _dot(cd, head_x, cy, s * 0.38 + pulse, c1, w, h)
        _dot(cd, head_x, cy, s * 0.24, c0, w, h)
        _dot(cd, head_x - 1, cy - 1, s * 0.14, c3, w, h)
        for i in range(6):
            u = i / 5.0
            tx = head_x - u * w * 0.46
            ty = cy + math.cos(phase - u * 4.5) * s * 0.22 * u
            _dot(td, tx, ty, s * (0.28 - 0.18 * u), c2 if u < 0.4 else c0, w, h)

    elif preset == "poison_glob":
        for i in range(5):
            u = i / 4.0
            tx = head_x - u * w * 0.44
            ty = cy + math.sin(phase - u * 3.8 + rng.uniform(-0.2, 0.2)) * s * 0.18
            _dot(td, tx, ty, s * (0.34 - 0.22 * u), c0 if u > 0.6 else (c1 if u > 0.25 else c2), w, h)
        _dot(cd, head_x, cy, s * 0.36 + math.sin(phase) * 0.6, c1, w, h)
        _dot(cd, head_x - 1, cy - 1, s * 0.18, c3, w, h)

    elif preset == "arrow_trail":
        _line_px(cd, head_x - w * 0.38, cy, head_x + s * 0.32, cy, 1, c1, w, h)
        _dot(cd, head_x + s * 0.32, cy, 1.0, c2, w, h)
        _line_px(cd, head_x - w * 0.36, cy - 2, head_x - w * 0.44, cy, 1, c3, w, h)
        _line_px(cd, head_x - w * 0.36, cy + 2, head_x - w * 0.44, cy, 1, c3, w, h)
        for k in range(3):
            off = ((phase / math.tau + k / 3.0) % 1.0)
            _dot(td, head_x - w * 0.40 - off * w * 0.22, cy + (k - 1) * 2, 0.0, c3 if k == 1 else c2, w, h)

    outline = _add_outline(core, trail, outline_rgba)
    return outline, trail, core


def _save_vfx_output(
    output_filename: str,
    tag_name: str,
    layer_names: tuple[str, str, str],
    frame_triples: list[tuple[Image.Image, Image.Image, Image.Image]],
    width: int,
    height: int,
    duration_ms: int,
    palette: list[tuple[int, int, int, int]],
    overwrite: bool,
) -> dict:
    out_path = Path(output_filename)
    frames = len(frame_triples)
    if out_path.suffix.lower() == ".png":
        strip = Image.new("RGBA", (width * frames, height), (0, 0, 0, 0))
        for fi, (l0, l1, l2) in enumerate(frame_triples):
            cell = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            cell.alpha_composite(l0)
            cell.alpha_composite(l1)
            cell.alpha_composite(l2)
            strip.alpha_composite(cell, (fi * width, 0))
        with staged(out_path, overwrite) as tmp:
            strip.save(tmp, "PNG")
        return {"output": str(out_path), "format": "png_strip", "frames": frames, "cell_size": [width, height], "size": [width * frames, height]}

    if out_path.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            p0, p1, p2 = [], [], []
            for fi, (l0, l1, l2) in enumerate(frame_triples):
                f0, f1, f2 = td_p / f"l0_{fi}.png", td_p / f"l1_{fi}.png", td_p / f"l2_{fi}.png"
                l0.save(f0, "PNG")
                l1.save(f1, "PNG")
                l2.save(f2, "PNG")
                p0.append(f0)
                p1.append(f1)
                p2.append(f2)
            hex_pal = [f"#{r:02X}{g:02X}{b:02X}" for r, g, b, _ in palette]
            _create_layered_aseprite(
                output_filename,
                [(layer_names[0], p0, 255), (layer_names[1], p1, 255), (layer_names[2], p2, 255)],
                width,
                height,
                frames,
                [(tag_name, 1, frames)],
                hex_pal,
                overwrite,
            )
        # Apply requested frame duration to all frames cleanly via staged Lua pass.
        from ..core.commands import AsepriteCommand
        dur_script = (
            "local spr = app.activeSprite\n"
            f"for i = 1, #spr.frames do spr.frames[i].duration = {max(0.01, duration_ms / 1000.0):.4f} end\n"
            "spr:saveAs(spr.filename)\n"
            "print('OK')"
        )
        ok, err = AsepriteCommand.write_sprite(dur_script, output_filename, output_filename, True)
        if not ok:
            raise ValueError(f"Failed setting VFX durations: {err}")
        reset_selection(output_filename)
        return {"output": str(out_path), "format": "aseprite", "frames": frames, "cell_size": [width, height], "layers": list(layer_names), "tag": tag_name, "duration_ms": duration_ms}

    raise ValueError("Output must be .png or .aseprite")


@mcp.tool()
async def generate_particle_vfx(
    output_filename: str,
    preset: str = "hit_spark",
    width: int = 64,
    height: int = 64,
    frames: int = 8,
    palette: list[str] | None = None,
    outline_color: str = "#180F22",
    seed: int = 42,
    loop: bool = False,
    duration_ms: int = 65,
    overwrite: bool = False,
) -> str:
    """Generate deterministic binary-alpha pixel-art particle VFX (.aseprite or horizontal .png strip).

    Presets: hit_spark, slash_arc, fire_burst, ice_shatter, arcane_pulse,
    blood_splatter, poison_cloud, shadow_wisp, dust_puff, heal_motes.
    """
    _size(width, height)
    if not 2 <= frames <= 32:
        raise ValueError("frames must be 2-32")
    if not 20 <= duration_ms <= 2000:
        raise ValueError("duration_ms must be 20-2000")
    pal = _resolve_palette(PARTICLE_PRESETS, preset, palette)
    outline_rgba = _rgba(outline_color) if outline_color.strip() else None
    triples = [_render_particle_frame(preset, f, frames, width, height, pal, outline_rgba, seed, loop) for f in range(frames)]
    full_pal = ([outline_rgba] if outline_rgba else []) + pal
    info = _save_vfx_output(
        output_filename, preset, ("vfx_outline", "vfx_core", "vfx_particles"),
        triples, width, height, duration_ms, full_pal, overwrite,
    )
    info["preset"] = preset
    info["loop"] = loop
    return json.dumps(info)


@mcp.tool()
async def generate_projectile_vfx(
    output_filename: str,
    preset: str = "fireball",
    width: int = 32,
    height: int = 32,
    frames: int = 6,
    palette: list[str] | None = None,
    outline_color: str = "#180F22",
    seed: int = 42,
    duration_ms: int = 70,
    overwrite: bool = False,
) -> str:
    """Generate seamless looping (+X facing) pixel-art projectile VFX (.aseprite or horizontal .png strip).

    Presets: fireball, arcane_bolt, ice_shard, shadow_orb, poison_glob, arrow_trail.
    """
    _size(width, height)
    if not 2 <= frames <= 24:
        raise ValueError("frames must be 2-24")
    pal = _resolve_palette(PROJECTILE_PRESETS, preset, palette)
    outline_rgba = _rgba(outline_color) if outline_color.strip() else None
    triples = [_render_projectile_frame(preset, f, frames, width, height, pal, outline_rgba, seed) for f in range(frames)]
    full_pal = ([outline_rgba] if outline_rgba else []) + pal
    info = _save_vfx_output(
        output_filename, preset, ("vfx_outline", "vfx_trail", "vfx_core"),
        triples, width, height, duration_ms, full_pal, overwrite,
    )
    info["preset"] = preset
    info["loop"] = True
    return json.dumps(info)


@mcp.tool()
async def audit_vfx_sheet(
    filename: str,
    cell_width: int = 0,
    cell_height: int = 0,
    max_colors: int = 24,
    expect_dissipation: bool = False,
    expect_loop: bool = False,
) -> str:
    """Audit a VFX .aseprite or horizontal/grid .png for alpha, palette, energy curve, edge bleed, and loop seam."""
    p = Path(filename)
    if not p.is_file():
        return f"File {filename} not found"

    imgs: list[Image.Image] = []
    if p.suffix.lower() in (".ase", ".aseprite"):
        hdr = sprite_header(p)
        rendered = render_frames(filename, "", 1, hdr["frames"])
        imgs = [rendered[i][0].convert("RGBA") for i in range(1, hdr["frames"] + 1)]
        cw, ch = hdr["width"], hdr["height"]
    else:
        with Image.open(p) as raw:
            sheet = raw.convert("RGBA")
        sw, sh = sheet.size
        if cell_width > 0 and cell_height > 0:
            cw, ch = cell_width, cell_height
        elif sw >= sh and sw % sh == 0:
            cw = ch = sh
        else:
            cw, ch = sw, sh
        for ry in range(0, sh, ch):
            for rx in range(0, sw, cw):
                if rx + cw <= sw and ry + ch <= sh:
                    imgs.append(sheet.crop((rx, ry, rx + cw, ry + ch)))

    if not imgs:
        raise ValueError("No frames decoded from VFX sheet")

    unique_colors: set[tuple[int, int, int]] = set()
    half_alpha_total = 0
    edge_bleed_frames: list[int] = []
    areas: list[int] = []
    detail: list[dict] = []

    for fi, im in enumerate(imgs, start=1):
        alpha = im.getchannel("A")
        hist = alpha.histogram()
        half = sum(hist[1:255])
        half_alpha_total += half
        px = im.load()
        area = sx = sy = 0
        bleed = False
        for y in range(ch):
            for x in range(cw):
                r, g, b, a = px[x, y]
                if a > 0:
                    area += 1
                    sx += x
                    sy += y
                    unique_colors.add((r, g, b))
                    if x == 0 or y == 0 or x == cw - 1 or y == ch - 1:
                        bleed = True
        if bleed:
            edge_bleed_frames.append(fi)
        areas.append(area)
        detail.append({
            "frame": fi,
            "area": area,
            "half_alpha": half,
            "edge_bleed": bleed,
            "centroid": [round(sx / area, 2), round(sy / area, 2)] if area else None,
        })

    max_area = max(areas) if areas else 0
    peak_frame = (areas.index(max_area) + 1) if max_area else 0
    tail_ratio = round(areas[-1] / max(max_area, 1), 3) if max_area else 0.0
    dissipates_cleanly = tail_ratio <= 0.55

    # Measure loop seam ratio comparing last->first pixel diff vs median adjacent diff.
    seam_ratio = 0.0
    if len(imgs) >= 2:
        def _diff(a: Image.Image, b: Image.Image) -> int:
            ba, bb = a.tobytes(), b.tobytes()
            return sum(1 for i in range(0, len(ba), 4) if ba[i : i + 4] != bb[i : i + 4])
        adj = sorted(_diff(imgs[i], imgs[i + 1]) for i in range(len(imgs) - 1))
        med = adj[len(adj) // 2] if adj else 0
        seam = _diff(imgs[-1], imgs[0])
        seam_ratio = round(seam / max(med, 1), 2)

    warnings: list[str] = []
    if half_alpha_total > 0:
        warnings.append(f"{half_alpha_total} semi-transparent pixels detected")
    if len(unique_colors) > max_colors:
        warnings.append(f"palette size {len(unique_colors)} exceeds max_colors={max_colors}")
    if edge_bleed_frames:
        warnings.append(f"edge bleed on frames {edge_bleed_frames[:10]}")
    if expect_dissipation and not dissipates_cleanly:
        warnings.append(f"final frame area ratio {tail_ratio} > 0.55 (does not dissipate cleanly)")
    if expect_loop and seam_ratio > 2.4:
        warnings.append(f"loop seam ratio {seam_ratio} > 2.4")

    return json.dumps({
        "file": str(p),
        "valid": not warnings,
        "summary": {
            "frames": len(imgs),
            "cell_size": [cw, ch],
            "unique_colors": len(unique_colors),
            "half_alpha_total": half_alpha_total,
            "peak_frame": peak_frame,
            "max_area_px": max_area,
            "tail_area_ratio": tail_ratio,
            "dissipates_cleanly": dissipates_cleanly,
            "edge_bleed_frames": edge_bleed_frames,
            "loop_seam_ratio": seam_ratio,
        },
        "frames_detail": detail,
        "warnings": warnings,
    })


@mcp.tool()
async def export_vfx_strip(filename: str, output_png: str, overwrite: bool = False) -> str:
    """Export a multi-frame VFX .aseprite into a horizontal PNG strip + companion .json metadata."""
    p = Path(filename)
    if not p.is_file():
        return f"File {filename} not found"
    out_p = Path(output_png)
    if out_p.suffix.lower() != ".png":
        raise ValueError("output_png must end with .png")
    hdr = sprite_header(p)
    rendered = render_frames(filename, "", 1, hdr["frames"])
    w, h = hdr["width"], hdr["height"]
    strip = Image.new("RGBA", (w * hdr["frames"], h), (0, 0, 0, 0))
    durations: list[int] = []
    for i in range(1, hdr["frames"] + 1):
        im, dur_ms = rendered[i]
        strip.alpha_composite(im.convert("RGBA"), ((i - 1) * w, 0))
        durations.append(int(dur_ms))
    with staged(out_p, overwrite) as tmp:
        strip.save(tmp, "PNG")
    meta_path = out_p.with_suffix(".json")
    avg_ms = sum(durations) / max(len(durations), 1)
    meta = {
        "image": out_p.name,
        "frames": hdr["frames"],
        "cell_size": [w, h],
        "strip_size": [w * hdr["frames"], h],
        "durations_ms": durations,
        "fps": round(1000.0 / max(avg_ms, 1.0), 2),
        "pivot": [0.5, 0.5],
    }
    with staged(meta_path, overwrite) as mtmp:
        mtmp.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return json.dumps({"png": str(out_p), "json": str(meta_path), **meta})
