"""Alikhann 16+ Blood, Bleed, Poison & Ground-Decal Engine for aseprite-mcp.

Generates crisp dark-fantasy pixel-art gore/status animations and top-down 3/4 floor decals:
  - 8 combat/status VFX strips: arterial_spray, slash_gush, crit_execution, bleed_rupture,
    bleed_drip, poison_splash, poison_bubbles, poison_blood_mix.
  - 4 ground decals: blood_pool, blood_splatter_floor, blood_footprints, poison_puddle.
  - 5 palettes including pure grayscale tintable mode (R==G==B) for Godot runtime modulate.
  - Strictly binary alpha (0 or 255), >= 2px transparent border safety margin,
    and layered .aseprite or horizontal .png strip output (FxAnim-ready).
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

BLOOD_PALETTES: dict[str, dict] = {
    "crimson": {
        "colors": ["#2B0810", "#6E101E", "#B8222E", "#F07670"],
        "outline": "#16060C",
    },
    "venom": {
        "colors": ["#1B3014", "#3F7824", "#7CC83A", "#D8F680"],
        "outline": "#101A0E",
    },
    "grayscale": {
        "colors": ["#4A4A4A", "#868686", "#C2C2C2", "#F0F0F0"],
        "outline": "#1E1E1E",
    },
    "ichor_green": {
        "colors": ["#1F361E", "#3B6438", "#659C5A", "#B2DC9A"],
        "outline": "#101A10",
    },
    "arcane_violet": {
        "colors": ["#220B36", "#4B1E72", "#8646B8", "#D49CF6"],
        "outline": "#100618",
    },
}

EFFECT_TYPES = (
    "arterial_spray",
    "slash_gush",
    "crit_execution",
    "bleed_rupture",
    "bleed_drip",
    "poison_splash",
    "poison_bubbles",
    "poison_blood_mix",
)

DECAL_TYPES = (
    "blood_pool",
    "blood_splatter_floor",
    "blood_footprints",
    "poison_puddle",
)

INTENSITY_SCALE: dict[str, tuple[float, float]] = {
    "light": (0.65, 0.70),
    "medium": (0.85, 0.90),
    "heavy": (1.05, 1.15),
    "brutal": (1.28, 1.40),
}


def _rgba(hx: str) -> tuple[int, int, int, int]:
    r, g, b = rgb(hx)
    return (r, g, b, 255)


def _get_pal(tint_mode: str) -> tuple[list[tuple[int, int, int, int]], tuple[int, int, int, int]]:
    if tint_mode not in BLOOD_PALETTES:
        raise ValueError(f"Unknown tint_mode '{tint_mode}'. Choices: {sorted(BLOOD_PALETTES)}")
    spec = BLOOD_PALETTES[tint_mode]
    return [_rgba(c) for c in spec["colors"]], _rgba(spec["outline"])


def _safe_dot(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, col: tuple[int, int, int, int], w: int, h: int, margin: int = 3) -> None:
    ix, iy = int(round(x)), int(round(y))
    ir = max(0, int(round(r)))
    x0 = max(margin, ix - ir)
    y0 = max(margin, iy - ir)
    x1 = min(w - margin - 1, ix + ir)
    y1 = min(h - margin - 1, iy + ir)
    if x1 < x0 or y1 < y0:
        return
    if ir <= 0:
        draw.point((x0, y0), fill=col)
    else:
        draw.ellipse([x0, y0, x1, y1], fill=col)


def _safe_ell(draw: ImageDraw.ImageDraw, x: float, y: float, rx: float, ry: float, col: tuple[int, int, int, int], w: int, h: int, margin: int = 3) -> None:
    x0 = max(margin, int(round(x - rx)))
    y0 = max(margin, int(round(y - ry)))
    x1 = min(w - margin - 1, int(round(x + rx)))
    y1 = min(h - margin - 1, int(round(y + ry)))
    if x1 < x0 or y1 < y0:
        return
    draw.ellipse([x0, y0, x1, y1], fill=col)


def _safe_line(draw: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float, width: int, col: tuple[int, int, int, int], w: int, h: int) -> None:
    steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 1.6))
    rad = max(0.0, (width - 1) * 0.5)
    for i in range(steps + 1):
        u = i / steps
        _safe_dot(draw, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, rad, col, w, h)


def _build_outline(layers: list[Image.Image], outline_rgba: tuple[int, int, int, int]) -> Image.Image:
    w, h = layers[0].size
    masks = [ly.getchannel("A").load() for ly in layers]
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    op = out.load()

    def _has(xx: int, yy: int) -> bool:
        for m in masks:
            if m[xx, yy] >= 128:
                return True
        return False

    for y in range(2, h - 2):
        for x in range(2, w - 2):
            if _has(x, y):
                continue
            if _has(x - 1, y) or _has(x + 1, y) or _has(x, y - 1) or _has(x, y + 1):
                op[x, y] = outline_rgba
    return out


def _binarize_alpha(im: Image.Image) -> Image.Image:
    a = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    im.putalpha(a)
    return im


def _render_fx_frame(
    effect_type: str,
    f: int,
    total: int,
    w: int,
    h: int,
    pal: list[tuple[int, int, int, int]],
    outline_col: tuple[int, int, int, int],
    angle_deg: float,
    intensity: str,
    tint_mode: str,
    seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    """Return (outline, core, droplets, specular) layers for one frame."""
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    drops = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    spec = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    dd = ImageDraw.Draw(drops)
    sd = ImageDraw.Draw(spec)

    c0, c1, c2, c3 = pal
    rad_scale, cnt_scale = INTENSITY_SCALE.get(intensity, INTENSITY_SCALE["heavy"])
    cx, cy = w * 0.5, h * 0.5
    s = min(w, h) * 0.44
    ang0 = math.radians(angle_deg)
    is_loop = effect_type in ("bleed_drip", "poison_bubbles")
    t = (f / max(total, 1)) if is_loop else (f / max(total - 1, 1))
    rng = random.Random(seed * 733 + 19)

    if effect_type == "arterial_spray":
        # Directional ballistic spray curving downward under gravity
        ox = cx - math.cos(ang0) * s * 0.42
        oy = cy - math.sin(ang0) * s * 0.18
        if t < 0.60:
            jet_len = s * (0.35 + 1.05 * min(1.0, t * 1.45)) * rad_scale
            for k in range(int(3 * cnt_scale)):
                ka = ang0 + rng.uniform(-0.22, 0.22)
                vx = math.cos(ka) * jet_len * (0.75 + 0.12 * k)
                vy = math.sin(ka) * jet_len * (0.75 + 0.12 * k) + (t ** 2) * s * 0.55
                _safe_line(cd, ox, oy, ox + vx * 0.55, oy + vy * 0.35, max(2, int(3 * rad_scale)), c1, w, h)
                _safe_line(cd, ox + vx * 0.15, oy + vy * 0.08, ox + vx * 0.72, oy + vy * 0.52, max(1, int(2 * rad_scale)), c2, w, h)
                _safe_dot(sd, ox + vx * 0.22, oy + vy * 0.12, max(0, 0.7 * rad_scale), c3, w, h)
        # Heavy arcing droplets & coagulated mist
        n_drops = max(8, int(14 * cnt_scale))
        for i in range(n_drops):
            da = ang0 + rng.uniform(-0.62, 0.62)
            spd = rng.uniform(0.38, 1.38) * s * rad_scale
            lt = max(0.0, t - rng.uniform(0.0, 0.18))
            if lt <= 0.0:
                continue
            dx = ox + math.cos(da) * spd * lt * 1.25
            dy = oy + math.sin(da) * spd * lt * 1.25 + (lt ** 1.75) * s * 0.95
            dr = max(0.5, rng.uniform(1.0, 2.9) * rad_scale * (1.0 - 0.52 * lt))
            if t < 0.85 or i % 2 == 0:
                _safe_dot(dd, dx, dy, dr, c0 if i % 4 == 0 else (c1 if i % 2 == 0 else c2), w, h)
                if dr >= 1.4 and t < 0.75:
                    _safe_dot(sd, dx - 0.6, dy - 0.6, 0, c3, w, h)
        # Origin rupture flash on impact frames
        if t < 0.35:
            rr = s * (0.28 - t * 0.45) * rad_scale
            _safe_dot(cd, ox, oy, rr, c2, w, h)
            _safe_dot(sd, ox - 1, oy - 1, rr * 0.45, c3, w, h)

    elif effect_type == "slash_gush":
        # Heavy diagonal blade tear throwing a curved arterial ribbon + flying clots
        arc_start = ang0 - 1.15
        arc_end = ang0 + 0.95
        n_seg = 14
        for i in range(n_seg):
            u = i / (n_seg - 1)
            # Wave advances along the cut and breaks into droplets
            if u < t * 0.72 - 0.25 or u > t * 1.38 + 0.15:
                continue
            a = arc_start + (arc_end - arc_start) * u
            rad = s * (0.58 + 0.24 * t) * rad_scale
            px = cx + math.cos(a) * rad
            py = cy + math.sin(a) * rad * 0.72 + (t ** 1.5) * 4.5
            thick = (1.0 - abs(u - 0.5) * 1.65) * 3.8 * rad_scale
            _safe_dot(cd, px, py, max(0.8, thick), c1 if i % 3 else c0, w, h)
            _safe_dot(cd, px + 0.5, py - 0.5, max(0.5, thick * 0.62), c2, w, h)
            if i % 3 == 1 and t < 0.78:
                _safe_dot(sd, px - 0.5, py - 0.8, 0, c3, w, h)
        for i in range(int(12 * cnt_scale)):
            da = arc_start + rng.uniform(0.0, 2.1)
            spd = rng.uniform(0.55, 1.15) * s * rad_scale
            px = cx + math.cos(da) * spd * (0.45 + t * 0.72)
            py = cy + math.sin(da) * spd * (0.38 + t * 0.62) + (t ** 1.8) * s * 0.55
            dr = max(0.4, rng.uniform(0.8, 2.3) * rad_scale * (1.0 - 0.48 * t))
            _safe_dot(dd, px, py, dr, c1 if i % 2 else c2, w, h)
            if dr >= 1.5 and t < 0.65:
                _safe_dot(sd, px - 0.5, py - 0.5, 0, c3, w, h)

    elif effect_type == "crit_execution":
        # 16+ visceral radial burst: deep crimson core + high-speed arterial spikes + clot spray
        if t < 0.55:
            cr = s * (0.18 + 0.55 * math.sin(min(1.0, t / 0.55) * math.pi * 0.5)) * rad_scale * (1.0 - 0.45 * t)
            _safe_dot(cd, cx, cy, cr, c0, w, h)
            _safe_dot(cd, cx, cy, cr * 0.78, c1, w, h)
            _safe_dot(cd, cx - 1, cy - 1, cr * 0.48, c2, w, h)
            if t < 0.28:
                _safe_dot(sd, cx, cy, cr * 0.30, c3, w, h)
        n_spikes = max(10, int(14 * cnt_scale))
        for i in range(n_spikes):
            sa = (i / n_spikes) * math.pi * 2.0 + rng.uniform(-0.18, 0.18)
            reach = s * rng.uniform(0.55, 1.05) * rad_scale
            r0 = reach * max(0.0, t * 0.75 - 0.15)
            r1 = reach * min(1.05, t * 1.32 + 0.12)
            x0 = cx + math.cos(sa) * r0
            y0 = cy + math.sin(sa) * r0 + (t ** 1.8) * 6.0
            x1 = cx + math.cos(sa) * r1
            y1 = cy + math.sin(sa) * r1 + (t ** 1.8) * 9.0
            if t < 0.72:
                _safe_line(cd, x0, y0, x1, y1, max(1, int(2.6 * rad_scale * (1.0 - 0.5 * t))), c1 if i % 2 else c2, w, h)
                _safe_dot(sd, x1, y1, max(0, 0.8 * (1.0 - t)), c3, w, h)
            else:
                _safe_dot(dd, x1, y1, max(0.5, 1.5 * rad_scale * (1.0 - 0.5 * t)), c0 if i % 3 == 0 else c1, w, h)
        for i in range(int(16 * cnt_scale)):
            sa = rng.uniform(0, math.pi * 2.0)
            dist = s * rng.uniform(0.2, 1.0) * (0.3 + t * 0.78) * rad_scale
            dx = cx + math.cos(sa) * dist
            dy = cy + math.sin(sa) * dist * 0.85 + (t ** 1.7) * 10.0
            dr = max(0.4, rng.uniform(0.7, 2.2) * rad_scale * (1.0 - 0.45 * t))
            _safe_dot(dd, dx, dy, dr, c0 if i % 3 == 0 else (c2 if i % 3 == 1 else c1), w, h)

    elif effect_type == "bleed_rupture":
        # Hemorrhage proc: dark rupture shock-ring + vertical clot geyser + dripping fall
        # Grounded crimson shock ring
        rx = s * (0.28 + 0.72 * t) * rad_scale
        ry = rx * 0.52
        ring_y = cy + s * 0.28
        for i in range(20):
            if t > 0.86 and i % 2 == 0:
                continue
            a = (i / 20.0) * math.pi * 2.0
            _safe_dot(cd, cx + math.cos(a) * rx, ring_y + math.sin(a) * ry, max(0.5, 1.8 * (1.0 - 0.55 * t)), c0 if i % 3 == 0 else c1, w, h)
        # Vertical geyser plume
        for i in range(int(15 * cnt_scale)):
            spread = rng.uniform(-0.48, 0.48)
            spd = rng.uniform(0.75, 1.38) * s * rad_scale
            vx = math.sin(spread) * spd * 0.75
            vy = -math.cos(spread) * spd
            dx = cx + vx * t * 1.15
            dy = (ring_y - 2) + vy * t * 1.35 + (t ** 2) * s * 1.65
            dr = max(0.6, rng.uniform(1.1, 2.8) * rad_scale * (1.0 - 0.38 * t))
            col = c0 if i % 4 == 0 else (c2 if i % 2 == 0 else c1)
            _safe_dot(dd, dx, dy, dr, col, w, h)
            if t < 0.48 and i % 2 == 0:
                _safe_line(cd, cx + vx * max(0, t - 0.16), (ring_y - 2) + vy * max(0, t - 0.16) + max(0, t - 0.16) ** 2 * s * 1.65, dx, dy, 2, c1, w, h)
            if dr >= 1.5 and t < 0.75:
                _safe_dot(sd, dx - 0.6, dy - 0.6, 0, c3, w, h)

    elif effect_type == "bleed_drip":
        # Seamless loop: heavy blood drops swelling, detaching, and falling
        n_streams = max(3, int(4 * cnt_scale))
        for i in range(n_streams):
            phase = (t + i / n_streams) % 1.0
            sx = cx + (i - (n_streams - 1) * 0.5) * (s * 0.36) + rng.uniform(-1.5, 1.5)
            top_y = cy - s * 0.42 + (i % 2) * 4.0
            if phase < 0.36:
                # Forming heavy wet bead
                grow = phase / 0.36
                _safe_dot(cd, sx, top_y + grow * 3.0, 1.2 + grow * 1.9 * rad_scale, c1, w, h)
                _safe_dot(cd, sx, top_y + grow * 3.0, 0.7 + grow * 1.2 * rad_scale, c2, w, h)
                _safe_dot(sd, sx - 0.8, top_y + grow * 2.5, 0, c3, w, h)
            elif phase < 0.88:
                # Falling elongated tear drop
                fp = (phase - 0.36) / 0.52
                fy = top_y + 3.0 + (fp ** 1.65) * s * 1.25
                _safe_line(dd, sx, fy - 3.5, sx, fy, max(1, int(2.2 * rad_scale)), c1, w, h)
                _safe_dot(dd, sx, fy + 0.5, 1.6 * rad_scale, c2, w, h)
                _safe_dot(sd, sx - 0.5, fy, 0, c3, w, h)
            else:
                # Tiny splash tick at bottom
                sp = (phase - 0.88) / 0.12
                by = top_y + 3.0 + s * 1.25
                _safe_dot(dd, sx - sp * 5.0, by - (1.0 - sp) * 2.0, 1.0, c1, w, h)
                _safe_dot(dd, sx + sp * 5.0, by - (1.0 - sp) * 2.0, 1.0, c2, w, h)

    elif effect_type == "poison_splash":
        # Viscous acidic splash + toxic rising vapor ring
        if t < 0.62:
            cr = s * (0.20 + 0.45 * math.sin(min(1.0, t / 0.62) * math.pi)) * rad_scale
            _safe_ell(cd, cx, cy, cr * 1.15, cr * 0.78, c0, w, h)
            _safe_ell(cd, cx, cy - 1, cr * 0.88, cr * 0.58, c1, w, h)
            _safe_dot(cd, cx - 2, cy - 2, cr * 0.42, c2, w, h)
            if t < 0.35:
                _safe_dot(sd, cx - 2, cy - 3, max(0.5, cr * 0.22), c3, w, h)
        # Acid droplets & popping fumes
        for i in range(int(14 * cnt_scale)):
            a = rng.uniform(0, math.pi * 2.0)
            dist = s * rng.uniform(0.32, 1.05) * rad_scale
            px = cx + math.cos(a) * dist * (0.28 + t * 0.85)
            py = cy + math.sin(a) * dist * (0.24 + t * 0.65) - t * 6.0 + (t ** 2) * 14.0
            dr = max(0.5, rng.uniform(1.0, 2.8) * rad_scale * (1.0 - 0.38 * t))
            col = c3 if (i % 5 == 0 and t < 0.7) else (c2 if i % 2 == 0 else c1)
            _safe_dot(dd, px, py, dr, col, w, h)
            if dr >= 1.8:
                _safe_dot(sd, px - 0.6, py - 0.6, 0, c3, w, h)

    elif effect_type == "poison_bubbles":
        # Seamless loop: toxic rising bubbles swelling and popping over an actor
        n_b = max(6, int(8 * cnt_scale))
        for i in range(n_b):
            phase = (t + i / n_b) % 1.0
            bx = cx + math.sin(i * 2.1 + phase * 3.0) * s * 0.55
            by = (cy + s * 0.58) - phase * s * 1.32
            if phase < 0.74:
                br = (1.6 + phase * 3.4) * rad_scale * (0.85 + 0.15 * (i % 3))
                _safe_dot(cd, bx, by, br, c0, w, h)
                _safe_dot(cd, bx, by, max(0.5, br - 1.0), c1 if i % 2 else c2, w, h)
                _safe_dot(sd, bx - br * 0.35, by - br * 0.35, max(0, br * 0.25), c3, w, h)
            else:
                # Bubble pop burst ring
                pp = (phase - 0.74) / 0.26
                pr = (3.8 + pp * 4.5) * rad_scale
                for k in range(6):
                    ka = (k / 6.0) * math.pi * 2.0 + i
                    _safe_dot(dd, bx + math.cos(ka) * pr, by + math.sin(ka) * pr, max(0, 1.3 * (1.0 - pp)), c2 if k % 2 else c3, w, h)

    elif effect_type == "poison_blood_mix":
        # Dual status (Bleed + Poison): arterial crimson spray intertwined with venom streaks
        v_pal = [_rgba(c) for c in BLOOD_PALETTES["venom"]["colors"]]
        c_pal = [_rgba(c) for c in BLOOD_PALETTES["crimson"]["colors"]] if tint_mode != "grayscale" else pal
        if tint_mode == "grayscale":
            v_pal = pal
        if t < 0.52:
            cr = s * (0.34 - t * 0.35) * rad_scale
            _safe_dot(cd, cx, cy, cr, c_pal[1], w, h)
            _safe_dot(cd, cx + 2, cy - 1, cr * 0.65, v_pal[2], w, h)
        for i in range(int(16 * cnt_scale)):
            is_venom = (i % 2 == 1)
            use_p = v_pal if is_venom else c_pal
            a = ang0 + rng.uniform(-1.35, 1.35)
            spd = rng.uniform(0.42, 1.18) * s * rad_scale
            dx = cx + math.cos(a) * spd * (0.25 + t * 0.92)
            dy = cy + math.sin(a) * spd * (0.22 + t * 0.85) + ((-t * 8.0) if is_venom else ((t ** 1.8) * s * 0.65))
            dr = max(0.6, rng.uniform(1.0, 2.7) * rad_scale * (1.0 - 0.42 * t))
            _safe_dot(dd, dx, dy, dr, use_p[2] if i % 3 == 0 else use_p[1], w, h)
            if t < 0.65 and i % 3 == 0:
                _safe_dot(sd, dx - 0.6, dy - 0.6, 0, use_p[3], w, h)

    else:
        raise ValueError(f"Unknown effect_type '{effect_type}'. Choices: {EFFECT_TYPES}")

    outline = _build_outline([core, drops, spec], outline_col)
    return _binarize_alpha(outline), _binarize_alpha(core), _binarize_alpha(drops), _binarize_alpha(spec)


def _render_decal_frame(
    decal_type: str,
    f: int,
    total: int,
    w: int,
    h: int,
    pal: list[tuple[int, int, int, int]],
    outline_col: tuple[int, int, int, int],
    seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Return (edge_layer, body_layer, spec_layer) in 3/4 top-down perspective."""
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    spec = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ed = ImageDraw.Draw(edge)
    bd = ImageDraw.Draw(body)
    sd = ImageDraw.Draw(spec)
    c0, c1, c2, c3 = pal
    cx, cy = w * 0.5, h * 0.52
    t = f / max(total - 1, 1)
    rng = random.Random(seed * 419 + 7)

    if decal_type == "blood_pool":
        # Expanding coagulated puddle with wet rim and specular shine
        grow = 0.42 + 0.58 * (1.0 - (1.0 - t) ** 2)
        rx = min(w * 0.40, 24.0) * grow
        ry = rx * 0.54
        _safe_ell(ed, cx, cy, rx + 1.5, ry + 1.2, outline_col, w, h)
        _safe_ell(bd, cx, cy, rx, ry, c0, w, h)
        _safe_ell(bd, cx - 1, cy - 0.5, rx * 0.80, ry * 0.78, c1, w, h)
        _safe_ell(bd, cx - 2, cy - 1, rx * 0.52, ry * 0.50, c2, w, h)
        # Organic lobe blobs
        for i in range(6):
            la = (i / 6.0) * math.pi * 2.0 + rng.uniform(-0.3, 0.3)
            lr = rng.uniform(0.65, 1.02)
            lx = cx + math.cos(la) * rx * lr
            ly = cy + math.sin(la) * ry * lr
            rr = rng.uniform(2.5, 5.2) * grow
            _safe_ell(ed, lx, ly, rr + 1.2, rr * 0.62 + 1.0, outline_col, w, h)
            _safe_ell(bd, lx, ly, rr, rr * 0.62, c0 if i % 2 else c1, w, h)
        # Wet specular crescent
        _safe_ell(sd, cx - rx * 0.32, cy - ry * 0.25, max(1.0, rx * 0.22), max(0.8, ry * 0.16), c3, w, h)

    elif decal_type == "blood_splatter_floor":
        # Directional fan of stretched crimson streaks & droplets
        n = 10 + int(f * 1.5)
        for i in range(n):
            a = rng.uniform(-0.58, 0.58)
            dist = rng.uniform(0.10, 0.88) * (w * 0.44)
            px = (w * 0.20) + math.cos(a) * dist
            py = cy + math.sin(a) * dist * 0.58
            rx = rng.uniform(1.4, 4.4)
            ry = max(1.0, rx * 0.55)
            _safe_ell(ed, px, py, rx + 1.0, ry + 1.0, outline_col, w, h)
            _safe_ell(bd, px, py, rx, ry, c0 if i % 3 == 0 else (c1 if i % 2 == 0 else c2), w, h)
            if rx >= 2.8:
                _safe_dot(sd, px - 0.8, py - 0.5, 0, c3, w, h)

    elif decal_type == "blood_footprints":
        # Pair of bloody bootprints gradually fading across frames
        steps = 4
        for i in range(steps):
            if i > f + 1:
                continue
            age = max(0.0, (f - i) / max(total, 1))
            fx = (w * 0.20) + i * (w * 0.18)
            fy = cy + (-4.5 if i % 2 == 0 else 4.5)
            col = c0 if age > 0.55 else (c1 if age > 0.25 else c2)
            _safe_ell(ed, fx, fy, 4.5, 2.8, outline_col, w, h)
            _safe_ell(bd, fx, fy, 3.6, 2.0, col, w, h)
            _safe_dot(bd, fx - 4.2, fy, 1.5, c0 if age > 0.4 else c1, w, h)  # heel
            if age < 0.30:
                _safe_dot(sd, fx + 1, fy - 0.6, 0, c3, w, h)

    elif decal_type == "poison_puddle":
        # Corrosive bubbling puddle in seamless loop
        ph = f / max(total, 1)
        rx = min(w * 0.40, 23.0)
        ry = rx * 0.54
        _safe_ell(ed, cx, cy, rx + 1.5, ry + 1.2, outline_col, w, h)
        _safe_ell(bd, cx, cy, rx, ry, c0, w, h)
        _safe_ell(bd, cx, cy - 0.5, rx * 0.82, ry * 0.78, c1, w, h)
        _safe_ell(bd, cx - 1, cy - 1, rx * 0.56, ry * 0.50, c2, w, h)
        # Rising acid bubbles on the puddle surface
        for b in range(5):
            bp = (ph + b / 5.0) % 1.0
            bx = cx + rng.uniform(-rx * 0.58, rx * 0.58)
            by = cy + rng.uniform(-ry * 0.48, ry * 0.48) - bp * 3.0
            br = (1.0 + math.sin(bp * math.pi) * 2.6)
            _safe_dot(bd, bx, by, br, c0, w, h)
            _safe_dot(bd, bx, by, max(0.5, br - 0.8), c2 if b % 2 else c3, w, h)
            _safe_dot(sd, bx - 0.5, by - 0.5, 0, c3, w, h)
    else:
        raise ValueError(f"Unknown decal_type '{decal_type}'. Choices: {DECAL_TYPES}")

    return _binarize_alpha(edge), _binarize_alpha(body), _binarize_alpha(spec)


@mcp.tool()
async def generate_blood_fx(
    filename: str,
    effect_type: str = "arterial_spray",
    width: int = 64,
    height: int = 64,
    frames: int = 8,
    duration_ms: int = 50,
    angle_deg: float = 0.0,
    intensity: str = "heavy",
    tint_mode: str = "crimson",
    seed: int = 42,
    overwrite: bool = False,
) -> str:
    """Generate a 16+ dark-fantasy blood, bleed, or poison VFX strip (.png) or layered .aseprite."""
    if effect_type not in EFFECT_TYPES:
        return json.dumps({"ok": False, "error": f"Invalid effect_type '{effect_type}'. Choices: {EFFECT_TYPES}"})
    pal, outline_col = _get_pal(tint_mode)
    out = Path(filename)
    w, h, n = max(24, int(width)), max(24, int(height)), max(4, int(frames))

    l_out, l_core, l_drop, l_spec = [], [], [], []
    merged_frames = []
    for f in range(n):
        lo, lc, ld, ls = _render_fx_frame(effect_type, f, n, w, h, pal, outline_col, angle_deg, intensity, tint_mode, seed)
        l_out.append(lo)
        l_core.append(lc)
        l_drop.append(ld)
        l_spec.append(ls)
        comp = Image.alpha_composite(lo, lc)
        comp = Image.alpha_composite(comp, ld)
        comp = Image.alpha_composite(comp, ls)
        merged_frames.append(_binarize_alpha(comp))

    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p_o, p_c, p_d, p_s = [], [], [], []
            for f in range(n):
                po, pc, pd, ps = tdir / f"o_{f}.png", tdir / f"c_{f}.png", tdir / f"d_{f}.png", tdir / f"s_{f}.png"
                l_out[f].save(po); l_core[f].save(pc); l_drop[f].save(pd); l_spec[f].save(ps)
                p_o.append(po); p_c.append(pc); p_d.append(pd); p_s.append(ps)
            _create_layered_aseprite(
                str(out),
                [
                    ("fx_outline", p_o, 255),
                    ("fx_core", p_c, 255),
                    ("fx_droplets", p_d, 255),
                    ("fx_specular", p_s, 255),
                ],
                w,
                h,
                n,
                [(effect_type, 1, n)],
                None,
                overwrite,
            )
    else:
        strip = Image.new("RGBA", (w * n, h), (0, 0, 0, 0))
        for f, fm in enumerate(merged_frames):
            strip.alpha_composite(fm, (f * w, 0))
        with staged(out, overwrite) as tmp_out:
            strip.save(tmp_out, "PNG")

    return json.dumps({
        "ok": True,
        "output": str(out),
        "effect_type": effect_type,
        "tint_mode": tint_mode,
        "intensity": intensity,
        "frames": n,
        "cell_size": [w, h],
        "duration_ms": duration_ms,
    })


@mcp.tool()
async def generate_ground_decal(
    filename: str,
    decal_type: str = "blood_pool",
    width: int = 64,
    height: int = 48,
    frames: int = 6,
    seed: int = 42,
    tint_mode: str = "crimson",
    overwrite: bool = False,
) -> str:
    """Generate a top-down 3/4 perspective blood or poison ground decal strip (.png) or layered .aseprite."""
    if decal_type not in DECAL_TYPES:
        return json.dumps({"ok": False, "error": f"Invalid decal_type '{decal_type}'. Choices: {DECAL_TYPES}"})
    pal, outline_col = _get_pal(tint_mode)
    out = Path(filename)
    w, h, n = max(24, int(width)), max(20, int(height)), max(1, int(frames))

    l_edge, l_body, l_spec, merged = [], [], [], []
    for f in range(n):
        le, lb, ls = _render_decal_frame(decal_type, f, n, w, h, pal, outline_col, seed)
        l_edge.append(le)
        l_body.append(lb)
        l_spec.append(ls)
        comp = Image.alpha_composite(le, lb)
        comp = Image.alpha_composite(comp, ls)
        merged.append(_binarize_alpha(comp))

    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p_e, p_b, p_s = [], [], []
            for f in range(n):
                pe, pb, ps = tdir / f"e_{f}.png", tdir / f"b_{f}.png", tdir / f"s_{f}.png"
                l_edge[f].save(pe); l_body[f].save(pb); l_spec[f].save(ps)
                p_e.append(pe); p_b.append(pb); p_s.append(ps)
            _create_layered_aseprite(
                str(out),
                [
                    ("decal_edge", p_e, 255),
                    ("decal_body", p_b, 255),
                    ("decal_specular", p_s, 255),
                ],
                w,
                h,
                n,
                [(decal_type, 1, n)],
                None,
                overwrite,
            )
    else:
        strip = Image.new("RGBA", (w * n, h), (0, 0, 0, 0))
        for f, fm in enumerate(merged):
            strip.alpha_composite(fm, (f * w, 0))
        with staged(out, overwrite) as tmp_out:
            strip.save(tmp_out, "PNG")

    return json.dumps({
        "ok": True,
        "output": str(out),
        "decal_type": decal_type,
        "tint_mode": tint_mode,
        "frames": n,
        "cell_size": [w, h],
    })


@mcp.tool()
async def audit_blood_fx(
    filename: str,
    expected_frames: int = 0,
    cell_width: int = 0,
    cell_height: int = 0,
    check_grayscale: bool = False,
    max_colors: int = 24,
) -> str:
    """Audit a blood/bleed/poison VFX or decal strip for binary alpha, safe borders, palette budget, and grayscale tint compliance."""
    p = Path(filename)
    if not p.is_file():
        return json.dumps({"valid": False, "error": f"File not found: {filename}"})
    with Image.open(p) as raw:
        im = raw.convert("RGBA")
    w, h = im.size
    cw = cell_width if cell_width > 0 else (h if w >= h and w % h == 0 else w)
    ch = cell_height if cell_height > 0 else h
    frames = max(1, w // max(1, cw))

    half_alpha = 0
    edge_bleed_frames: list[int] = []
    empty_frames: list[int] = []
    non_gray_pixels = 0
    unique_rgb: set[tuple[int, int, int]] = set()
    areas: list[int] = []

    for fi in range(frames):
        cell = im.crop((fi * cw, 0, (fi + 1) * cw, ch))
        px = cell.load()
        area = 0
        bleed = False
        for y in range(ch):
            for x in range(cw):
                r, g, b, a = px[x, y]
                if 0 < a < 255:
                    half_alpha += 1
                if a >= 128:
                    area += 1
                    unique_rgb.add((r, g, b))
                    if check_grayscale and not (r == g == b):
                        non_gray_pixels += 1
                    if x == 0 or y == 0 or x == cw - 1 or y == ch - 1:
                        bleed = True
        areas.append(area)
        if bleed:
            edge_bleed_frames.append(fi + 1)
        if area == 0:
            empty_frames.append(fi + 1)

    issues: list[str] = []
    if expected_frames > 0 and frames != expected_frames:
        issues.append(f"Expected {expected_frames} frames, got {frames}")
    if half_alpha > 0:
        issues.append(f"Found {half_alpha} semi-transparent pixels (binary alpha required)")
    if edge_bleed_frames:
        issues.append(f"Edge bleed on frames: {edge_bleed_frames}")
    if len(unique_rgb) > max_colors:
        issues.append(f"Color budget exceeded: {len(unique_rgb)} > {max_colors}")
    if check_grayscale and non_gray_pixels > 0:
        issues.append(f"Non-grayscale pixels in tintable strip: {non_gray_pixels}")
    if sum(areas) == 0:
        issues.append("Completely empty sprite sheet")

    return json.dumps({
        "valid": len(issues) == 0,
        "frames": frames,
        "cell_size": [cw, ch],
        "unique_colors": len(unique_rgb),
        "half_alpha_pixels": half_alpha,
        "non_gray_pixels": non_gray_pixels,
        "edge_bleed_frames": edge_bleed_frames,
        "empty_frames": empty_frames,
        "areas": areas,
        "issues": issues,
    })
