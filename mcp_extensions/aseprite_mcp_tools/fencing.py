"""HEMA & Monster Hunter-inspired weapon smear, fencing pose sheet, and attack-motion QA tools.

Engine-neutral, strictly binary alpha (0 or 255), layered .aseprite output
with tagged combat phases and 2px border safety margins.
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .. import mcp
from ..core.commands import AsepriteCommand
from ..core.storage import reset_selection, sprite_header, staged
from .anatomy import _create_layered_aseprite
from .motion import render_frames
from .reference import _size, rgb
from .vfx import _add_outline, _dot, _line_px

WEAPON_SMEARS: dict[str, dict] = {
    "longsword":  {"move": "slash",  "palette": ["#4A5872", "#92A8C6", "#D8E4F2", "#FFF6DA"], "arc": 135.0, "thick": 0.16, "rad": 0.78},
    "rapier":     {"move": "thrust", "palette": ["#4C5E78", "#90B4D4", "#D6EEFF", "#FFFFFF"], "arc": 24.0,  "thick": 0.08, "rad": 0.90},
    "sabre":      {"move": "slash",  "palette": ["#584A3A", "#B89458", "#F0CF86", "#FFF7DE"], "arc": 155.0, "thick": 0.14, "rad": 0.76},
    "greatsword": {"move": "cleave", "palette": ["#3C3E52", "#7C82A0", "#C8CFE4", "#FFE9B8"], "arc": 175.0, "thick": 0.23, "rad": 0.84},
    "dane_axe":   {"move": "cleave", "palette": ["#5A382C", "#B0603C", "#EAA25A", "#FFF0C2"], "arc": 145.0, "thick": 0.22, "rad": 0.76},
    "spear":      {"move": "thrust", "palette": ["#465A64", "#88A8B4", "#CAE6EC", "#F6FDFF"], "arc": 18.0,  "thick": 0.09, "rad": 0.92},
    "halberd":    {"move": "cleave", "palette": ["#444A5E", "#8A92AE", "#D2D8EA", "#FFE4A6"], "arc": 162.0, "thick": 0.19, "rad": 0.86},
    "dagger":     {"move": "slash",  "palette": ["#5C2830", "#B04248", "#EB8A7C", "#FFF0E2"], "arc": 95.0,  "thick": 0.11, "rad": 0.56},
    "scythe":     {"move": "hook",   "palette": ["#342646", "#6A4C8C", "#B090D8", "#EFE4FF"], "arc": 165.0, "thick": 0.15, "rad": 0.82},
    "mace":            {"move": "bash",   "palette": ["#4E3C2E", "#9C7248", "#E4AE62", "#FFF4CC"], "arc": 110.0, "thick": 0.24, "rad": 0.62},
    "boxing_jab":      {"move": "thrust", "palette": ["#6A5446", "#C89872", "#F4D4A8", "#FFF9EC"], "arc": 14.0,  "thick": 0.13, "rad": 0.64},
    "boxing_hook":     {"move": "bash",   "palette": ["#6A342C", "#C4623E", "#F4B864", "#FFF6DC"], "arc": 122.0, "thick": 0.20, "rad": 0.58},
    "katana_iai":      {"move": "slash",  "palette": ["#324056", "#80A4C8", "#DCF0FF", "#FFFFFF"], "arc": 152.0, "thick": 0.10, "rad": 0.88},
    "axe_choked_hook": {"move": "hook",   "palette": ["#4E3A32", "#9A6C52", "#DCAC7C", "#FFF0CE"], "arc": 136.0, "thick": 0.18, "rad": 0.66},
}

IMPACT_PRESETS: dict[str, dict] = {
    "wall_clang":  {"palette": ["#6E4C28", "#C88C38", "#FFE084", "#FFFFFF"], "outline": "#1C1414", "rays": 7},
    "boxing_ko":   {"palette": ["#783626", "#D86A36", "#FFCC68", "#FFF8E4"], "outline": "#1A1216", "rays": 8},
    "dagger_crit": {"palette": ["#5C1824", "#B82A38", "#F47E6A", "#FFF2DA"], "outline": "#160A10", "rays": 4},
    "axe_trip":    {"palette": ["#4A423A", "#8E7A64", "#D8B888", "#FFF2CC"], "outline": "#181414", "rays": 5},
}

VALID_MOVES = ("slash", "thrust", "cleave", "hook", "bash")


def _rgba(hex_color: str) -> tuple[int, int, int, int]:
    r, g, b = rgb(hex_color)
    return (r, g, b, 255)


def _render_smear_frame(
    weapon_style: str,
    move_type: str,
    f: int,
    total: int,
    w: int,
    h: int,
    pal: list[tuple[int, int, int, int]],
    outline_rgba: tuple[int, int, int, int] | None,
    arc_deg: float,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Return (outline_layer, trail_layer, edge_layer) for one attack frame."""
    spec = WEAPON_SMEARS[weapon_style]
    trail = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(trail)
    ed = ImageDraw.Draw(edge)
    c0, c1, c2, c3 = pal
    cx, cy = w * 0.5, h * 0.5
    s = min(w, h) * 0.5 - 4.0
    t = f / max(total - 1, 1)
    # 3-phase energy: fast strike peak around t=0.4..0.55, clean dissipation at t=1.0.
    env = math.sin(min(1.0, t) * math.pi)
    r_max = s * spec["rad"]
    base_thick = s * spec["thick"]

    if move_type == "thrust":
        # Linear high-speed extension along +X with narrow wind ribbons and sharp tip flash.
        start_x = cx - r_max * (0.62 - 0.55 * t)
        tip_x = cx - r_max * 0.15 + r_max * (1.05 * min(1.0, t * 1.35))
        if t > 0.72:
            start_x = cx + r_max * (t - 0.62) * 1.3
            tip_x = cx + r_max * 0.90
        steps = 22
        for i in range(steps + 1):
            u = i / steps
            px = start_x + (tip_x - start_x) * u
            th = max(0.0, base_thick * (0.25 + 0.85 * u) * max(0.18, env))
            if t < 0.88:
                _dot(td, px, cy, th, c0 if u < 0.35 else (c1 if u < 0.7 else c2), w, h)
                if u > 0.55:
                    _dot(ed, px, cy, max(0.0, th * 0.42), c3 if u > 0.82 else c2, w, h)
        if 0.25 <= t <= 0.72:
            # Wind speed lines flanking the thrust axis.
            for side in (-1, 1):
                ly = cy + side * max(3.0, base_thick * 1.7)
                _line_px(td, start_x + 2, ly, tip_x - 5, ly, 1, c1 if t > 0.5 else c2, w, h)
            # Diamond tip flash on active frame.
            if 0.32 <= t <= 0.58:
                _dot(ed, tip_x, cy, max(1.0, base_thick * 0.9), c3, w, h)
        elif t >= 0.88:
            # Tiny dissipating tip spark.
            _dot(ed, cx + r_max * 0.82, cy, 0.5, c2, w, h)

    elif move_type == "hook":
        # Inward-pulling reaping crescent (war scythe / hooked blade).
        arc_rad = math.radians(arc_deg)
        a_start = math.pi * 0.65 - t * arc_rad * 0.55
        a_end = a_start - arc_rad * min(1.0, 0.35 + t * 0.95)
        steps = 28
        for i in range(steps + 1):
            u = i / steps
            ang = a_start + (a_end - a_start) * u
            rad = r_max * (1.0 - 0.16 * u)
            th = max(0.0, base_thick * (1.0 - abs(u - 0.82) * 1.8) * (0.3 + 0.9 * env))
            if t < 0.85 or u > 0.65:
                col = c0 if u < 0.32 else (c1 if u < 0.64 else c2)
                _dot(td, cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.82, th, col, w, h)
                if u > 0.72 and t < 0.78:
                    _dot(ed, cx + math.cos(ang) * (rad - 1.5), cy + math.sin(ang) * (rad - 1.5) * 0.82, max(0.0, th * 0.45), c3, w, h)

    elif move_type == "bash":
        # Compact heavy blunt arc + shockwave impact halo on peak frames.
        arc_rad = math.radians(arc_deg)
        a_start = -arc_rad * 0.65 + t * arc_rad * 0.45
        a_end = a_start + arc_rad * (0.4 + 0.6 * min(1.0, t * 1.3))
        steps = 20
        if t < 0.82:
            for i in range(steps + 1):
                u = i / steps
                ang = a_start + (a_end - a_start) * u
                rad = r_max * 0.78
                th = max(0.0, base_thick * (0.35 + 0.75 * u) * max(0.15, env))
                _dot(td, cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * 0.75, th, c0 if u < 0.4 else (c1 if u < 0.72 else c2), w, h)
        if 0.32 <= t <= 0.78:
            hx, hy = cx + r_max * 0.62, cy
            ring_r = s * (0.18 + 0.42 * (t - 0.25))
            for k in range(18):
                a = k * (math.tau / 18.0)
                if k % 2 == 0 or t < 0.6:
                    _dot(ed, hx + math.cos(a) * ring_r, hy + math.sin(a) * ring_r * 0.7, 0.5 if t < 0.6 else 0.0, c3 if t < 0.55 else c2, w, h)
        elif t >= 0.82:
            _dot(ed, cx + r_max * 0.62, cy, 0.5, c1, w, h)

    else:
        # "slash" / "cleave" (and dagger double-cross arc).
        arc_rad = math.radians(arc_deg)
        a_start = -arc_rad * 0.62 + t * arc_rad * 0.68
        a_end = a_start + arc_rad * min(1.0, 0.32 + t * 1.05)
        y_squash = 0.86 if move_type == "cleave" else 0.78
        steps = 30
        if t < 0.90:
            for i in range(steps + 1):
                u = i / steps
                ang = a_start + (a_end - a_start) * u
                rad = r_max * (0.96 if move_type == "cleave" else 0.88)
                th = max(0.0, base_thick * (1.0 - abs(u - 0.78) * 1.85) * (0.28 + 0.95 * env))
                col = c0 if u < 0.28 else (c1 if u < 0.58 else c2)
                _dot(td, cx + math.cos(ang) * rad, cy + math.sin(ang) * rad * y_squash, th, col, w, h)
                if u > 0.70 and t < 0.76:
                    _dot(ed, cx + math.cos(ang) * (rad + 1.0), cy + math.sin(ang) * (rad + 1.0) * y_squash, max(0.0, th * 0.42), c3, w, h)
        else:
            # Crisp vanishing tip spark on final frame.
            _dot(ed, cx + math.cos(a_end) * r_max * 0.86, cy + math.sin(a_end) * r_max * y_squash * 0.86, 0.5, c2, w, h)

        # Dagger signature: secondary tight counter-slash X-glint during active window.
        if weapon_style == "dagger" and 0.25 <= t <= 0.75:
            _line_px(ed, cx - r_max * 0.42, cy + r_max * 0.36, cx + r_max * 0.48, cy - r_max * 0.36, 1, c3, w, h)
        # Greatsword/halberd/dane_axe heavy wind-ripple follow-through.
        if weapon_style in ("greatsword", "halberd", "dane_axe") and 0.35 <= t <= 0.72:
            for k in range(12):
                u = k / 11.0
                ang = a_start + (a_end - a_start) * (0.35 + u * 0.65)
                _dot(td, cx + math.cos(ang) * (r_max + 2.5), cy + math.sin(ang) * (r_max + 2.5) * y_squash, 0.0, c1, w, h)

    outline = _add_outline(trail, edge, outline_rgba)
    return outline, trail, edge


def _save_smear_output(
    output_filename: str,
    tag_name: str,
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
                f0, f1, f2 = td_p / f"s0_{fi}.png", td_p / f"s1_{fi}.png", td_p / f"s2_{fi}.png"
                l0.save(f0, "PNG")
                l1.save(f1, "PNG")
                l2.save(f2, "PNG")
                p0.append(f0)
                p1.append(f1)
                p2.append(f2)
            hex_pal = [f"#{r:02X}{g:02X}{b:02X}" for r, g, b, _ in palette]
            _create_layered_aseprite(
                output_filename,
                [("smear_outline", p0, 255), ("smear_trail", p1, 255), ("smear_edge", p2, 255)],
                width, height, frames, [(tag_name, 1, frames)], hex_pal, overwrite,
            )
        dur_script = (
            "local spr = app.activeSprite\n"
            f"for i = 1, #spr.frames do spr.frames[i].duration = {max(0.01, duration_ms / 1000.0):.4f} end\n"
            "spr:saveAs(spr.filename)\n"
            "print('OK')"
        )
        ok, err = AsepriteCommand.write_sprite(dur_script, output_filename, output_filename, True)
        if not ok:
            raise ValueError(f"Failed setting smear durations: {err}")
        reset_selection(output_filename)
        return {"output": str(out_path), "format": "aseprite", "frames": frames, "cell_size": [width, height], "layers": ["smear_outline", "smear_trail", "smear_edge"], "tag": tag_name, "duration_ms": duration_ms}

    raise ValueError("Output must be .png or .aseprite")


@mcp.tool()
async def generate_weapon_smear(
    output_filename: str,
    weapon_style: str = "longsword",
    move_type: str = "",
    width: int = 64,
    height: int = 64,
    frames: int = 6,
    arc_degrees: float = 0.0,
    palette: list[str] | None = None,
    outline_color: str = "#180F22",
    duration_ms: int = 50,
    overwrite: bool = False,
) -> str:
    """Generate a weapon-identity pixel-art smear arc or thrust (.aseprite or horizontal .png strip).

    Styles (Monster Hunter / HEMA inspired): longsword, rapier, sabre, greatsword,
    dane_axe, spear, halberd, dagger, scythe, mace.
    """
    _size(width, height)
    if weapon_style not in WEAPON_SMEARS:
        raise ValueError(f"Unknown weapon_style '{weapon_style}'. Choices: {sorted(WEAPON_SMEARS)}")
    if not 3 <= frames <= 16:
        raise ValueError("frames must be 3-16")
    spec = WEAPON_SMEARS[weapon_style]
    mt = (move_type.strip().lower() or spec["move"])
    if mt not in VALID_MOVES:
        raise ValueError(f"Unknown move_type '{mt}'. Choices: {list(VALID_MOVES)}")
    arc = float(arc_degrees) if arc_degrees > 0 else float(spec["arc"])
    pal_hex = palette if palette is not None else spec["palette"]
    pal = [_rgba(c) for c in pal_hex]
    while len(pal) < 4:
        pal.append(pal[-1])
    pal = pal[:4]
    outline_rgba = _rgba(outline_color) if outline_color.strip() else None
    triples = [_render_smear_frame(weapon_style, mt, f, frames, width, height, pal, outline_rgba, arc) for f in range(frames)]
    full_pal = ([outline_rgba] if outline_rgba else []) + pal
    info = _save_smear_output(output_filename, f"{weapon_style}_{mt}", triples, width, height, duration_ms, full_pal, overwrite)
    info["weapon_style"] = weapon_style
    info["move_type"] = mt
    info["arc_degrees"] = arc
    return json.dumps(info)


@mcp.tool()
async def audit_attack_motion(
    filename: str,
    cell_width: int = 0,
    cell_height: int = 0,
    attack_type: str = "slash",
    max_colors: int = 24,
) -> str:
    """Audit an attack smear/animation strip for alpha hygiene, 3-phase arc, edge bleed, and centroid linearity."""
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

    colors: set[tuple[int, int, int]] = set()
    half_alpha = 0
    bleed_frames: list[int] = []
    areas: list[int] = []
    centroids: list[tuple[float, float]] = []

    for fi, im in enumerate(imgs, start=1):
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
                    colors.add((r, g, b))
                    if a < 255:
                        half_alpha += 1
                    if x == 0 or y == 0 or x == cw - 1 or y == ch - 1:
                        bleed = True
        if bleed:
            bleed_frames.append(fi)
        areas.append(area)
        if area:
            centroids.append((sx / area, sy / area))

    max_area = max(areas) if areas else 0
    peak_frame = (areas.index(max_area) + 1) if max_area else 0
    tail_ratio = round(areas[-1] / max(max_area, 1), 3) if max_area else 0.0
    total_path = 0.0
    for a, b in zip(centroids, centroids[1:]):
        total_path += math.hypot(b[0] - a[0], b[1] - a[1])
    direct = math.hypot(centroids[-1][0] - centroids[0][0], centroids[-1][1] - centroids[0][1]) if len(centroids) >= 2 else 0.0
    linearity = round(direct / max(total_path, 1e-6), 3) if total_path > 0.5 else 1.0

    warnings: list[str] = []
    if half_alpha > 0:
        warnings.append(f"{half_alpha} semi-transparent pixels detected")
    if len(colors) > max_colors:
        warnings.append(f"palette size {len(colors)} exceeds max_colors={max_colors}")
    if bleed_frames:
        warnings.append(f"edge bleed on frames {bleed_frames[:10]}")
    if attack_type == "thrust" and len(centroids) >= 3 and linearity < 0.55:
        warnings.append(f"thrust centroid linearity {linearity} < 0.55 (too curved)")
    if max_area > 0 and tail_ratio > 0.65:
        warnings.append(f"tail area ratio {tail_ratio} > 0.65 (weak follow-through dissipation)")

    return json.dumps({
        "file": str(p),
        "attack_type": attack_type,
        "valid": not warnings,
        "summary": {
            "frames": len(imgs),
            "cell_size": [cw, ch],
            "unique_colors": len(colors),
            "half_alpha_total": half_alpha,
            "peak_frame": peak_frame,
            "max_area_px": max_area,
            "tail_area_ratio": tail_ratio,
            "total_path_px": round(total_path, 2),
            "linearity_ratio": linearity,
            "edge_bleed_frames": bleed_frames,
        },
        "warnings": warnings,
    })


@mcp.tool()
async def create_fencing_pose_sheet(
    output_filename: str,
    weapon_family: str = "longsword",
    width: int = 80,
    height: int = 80,
    frames: int = 6,
    feet_y: int = 64,
    overwrite: bool = False,
) -> str:
    """Create a layered .aseprite fencing template with tagged combat phases and stance/arc guides."""
    _size(width, height)
    if weapon_family not in WEAPON_SMEARS:
        raise ValueError(f"Unknown weapon_family '{weapon_family}'. Choices: {sorted(WEAPON_SMEARS)}")
    if not 3 <= frames <= 12:
        raise ValueError("frames must be 3-12")
    phase_names = (
        ["guard", "anticipation", "strike", "impact", "follow_through", "recovery"]
        if frames == 6 else [f"phase_{i + 1}" for i in range(frames)]
    )
    spec = WEAPON_SMEARS[weapon_family]
    cx = width // 2
    cyan = (88, 224, 224, 255)
    gold = (242, 198, 92, 255)
    rose = (224, 112, 132, 255)

    with tempfile.TemporaryDirectory() as td:
        guide_paths: list[Path] = []
        for fi in range(frames):
            im = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            # Ground baseline + lead-foot lunge progression.
            d.line([(cx - 18, feet_y), (cx + 22, feet_y)], fill=gold)
            lunge = int(round(math.sin((fi / max(frames - 1, 1)) * math.pi) * (10 if spec["move"] == "thrust" else 6)))
            d.line([(cx + lunge, feet_y - 3), (cx + lunge, feet_y + 1)], fill=cyan)
            # Weapon centerline / arc guide.
            if spec["move"] == "thrust":
                d.line([(cx - 4, feet_y - 26), (cx + 24 + lunge // 2, feet_y - 26)], fill=rose)
            else:
                d.arc([cx - 24, feet_y - 48, cx + 26, feet_y - 4], start=-110, end=50, fill=rose)
            gp = Path(td) / f"g_{fi}.png"
            im.save(gp, "PNG")
            guide_paths.append(gp)

        layers = [
            ("guide_stance", guide_paths, 255),
            ("body", [], 255),
            ("weapon_arc", [], 255),
            ("smear_fx", [], 255),
        ]
        tags = [(pname, i + 1, i + 1) for i, pname in enumerate(phase_names)]
        _create_layered_aseprite(output_filename, layers, width, height, frames, tags, None, overwrite)

    return json.dumps({
        "output": str(Path(output_filename)),
        "weapon_family": weapon_family,
        "move_type": spec["move"],
        "size": [width, height],
        "frames": frames,
        "tags": phase_names,
        "layers": [l[0] for l in layers],
    })


def _render_impact_frame(
    impact_type: str,
    f: int,
    total: int,
    w: int,
    h: int,
    rng_seed: int,
) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Render one strictly binary-alpha impact frame: (outline, core, sparks)."""
    import random

    spec = IMPACT_PRESETS[impact_type]
    c0, c1, c2, c3 = [_rgba(c) for c in spec["palette"]]
    out_col = _rgba(spec["outline"])
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sparks = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    sd = ImageDraw.Draw(sparks)
    cx, cy = w * 0.5, h * 0.5
    s = min(w, h) * 0.5 - 4.0
    t = f / max(total - 1, 1)
    rng = random.Random(rng_seed * 97 + 13)

    # Peak punch right near frame 1..2, clean dissipation at final frame.
    if impact_type == "wall_clang":
        # Directional metallic bounce star + ricochet streaks back toward (-X).
        if t < 0.72:
            env = math.sin(min(1.0, (t + 0.12)) * math.pi)
            star_r = s * (0.28 + 0.42 * env)
            for k in range(spec["rays"]):
                ang = math.pi * 0.55 + (k / max(1, spec["rays"] - 1)) * math.pi * 0.90
                _line_px(cd, cx + 2, cy, cx + 2 + math.cos(ang) * star_r, cy + math.sin(ang) * star_r, 1, c2 if k % 2 == 0 else c1, w, h)
            _dot(cd, cx + 2, cy, max(1.0, s * 0.16 * env), c3, w, h)
        for k in range(9):
            ang = math.pi * 0.45 + rng.random() * math.pi * 1.10
            dist = s * (0.18 + t * (0.48 + 0.36 * rng.random()))
            px = cx + 2 + math.cos(ang) * dist
            py = cy + math.sin(ang) * dist + (t * t) * s * 0.28  # gravity droop on hot sparks!
            if 2 <= px < w - 2 and 2 <= py < h - 2 and (t < 0.92 or k < 2):
                _dot(sd, px, py, 0.8 if t < 0.6 else 0.3, c3 if k % 3 == 0 else (c2 if t < 0.65 else c0), w, h)

    elif impact_type == "boxing_ko":
        # Heavy radial shockwave ring + starburst + punch dust.
        if t < 0.65:
            env = math.sin(min(1.0, (t + 0.15) * 1.15) * math.pi)
            _dot(cd, cx, cy, max(1.0, s * 0.30 * env), c2, w, h)
            _dot(cd, cx, cy, max(0.5, s * 0.16 * env), c3, w, h)
            for k in range(spec["rays"]):
                ang = (k / spec["rays"]) * math.tau + 0.2
                r_len = s * (0.34 + 0.42 * env)
                _line_px(cd, cx, cy, cx + math.cos(ang) * r_len, cy + math.sin(ang) * r_len, 1, c3 if k % 2 == 0 else c1, w, h)
        ring_r = s * (0.20 + t * 0.66)
        if t < 0.88:
            steps = 20
            for i in range(steps):
                if t > 0.65 and i % 2 == 1:
                    continue
                ang = (i / steps) * math.tau
                _dot(sd, cx + math.cos(ang) * ring_r, cy + math.sin(ang) * ring_r, 0.7 if t < 0.55 else 0.3, c1 if t > 0.5 else c2, w, h)
        else:
            _dot(sd, cx + s * 0.3, cy - s * 0.1, 0.3, c0, w, h)

    elif impact_type == "dagger_crit":
        # Razor-sharp crimson/gold cross-flash + fast piercing droplets.
        if t < 0.68:
            env = math.sin(min(1.0, t + 0.18) * math.pi)
            rx = s * (0.45 + 0.40 * env)
            ry = s * (0.28 + 0.30 * env)
            _line_px(cd, cx - rx, cy, cx + rx, cy, 1, c3 if t < 0.4 else c2, w, h)
            _line_px(cd, cx, cy - ry, cx, cy + ry, 1, c2 if t < 0.4 else c1, w, h)
            _dot(cd, cx, cy, max(0.8, s * 0.14 * env), c3, w, h)
        for k in range(7):
            ang = (-0.55 + rng.random() * 1.10)
            dist = s * (0.14 + t * (0.50 + 0.34 * rng.random()))
            px = cx + math.cos(ang) * dist
            py = cy + math.sin(ang) * dist + t * t * s * 0.22
            if 2 <= px < w - 2 and 2 <= py < h - 2 and (t < 0.90 or k < 2):
                _dot(sd, px, py, 0.8 if t < 0.55 else 0.3, c1 if k % 2 == 0 else c0, w, h)

    else:  # axe_trip
        # Low ground-level crescent scrape + dust puffs + iron hook spark.
        base_y = cy + s * 0.34
        if t < 0.78:
            env = math.sin(min(1.0, t + 0.15) * math.pi)
            span = s * (0.35 + 0.45 * env)
            for i in range(14):
                u = i / 13
                px = cx - span + u * span * 2.0
                py = base_y - math.sin(u * math.pi) * s * 0.22
                _dot(cd, px, py, max(0.5, s * 0.10 * env), c2 if 0.3 < u < 0.7 else c1, w, h)
        for k in range(6):
            px = cx - s * 0.55 + k * s * 0.22 + rng.uniform(-2, 2)
            py = base_y - t * s * (0.28 + 0.22 * rng.random())
            if 2 <= px < w - 2 and 2 <= py < h - 2 and (t < 0.92 or k < 2):
                _dot(sd, px, py, 0.9 if t < 0.5 else 0.4, c0 if k % 2 == 0 else c2, w, h)

    outline = _add_outline(core, sparks, out_col)
    # Enforce 2px transparent border safety margin on all layers.
    for im in (outline, core, sparks):
        px = im.load()
        for y in range(h):
            for x in range(w):
                if x < 2 or y < 2 or x >= w - 2 or y >= h - 2:
                    px[x, y] = (0, 0, 0, 0)
    return outline, core, sparks


@mcp.tool()
async def generate_impact_fx(
    output_filename: str,
    impact_type: str = "wall_clang",
    width: int = 48,
    height: int = 48,
    frames: int = 6,
    duration_ms: int = 55,
    seed: int = 7,
    overwrite: bool = False,
) -> str:
    """Generate a binary-alpha combat impact VFX (.aseprite layered or horizontal .png strip).

    impact_type choices: wall_clang (Dark Souls wall bounce sparks), boxing_ko (heavy KO ring),
    dagger_crit (point-blank piercing cross-flash), axe_trip (low bearded-axe leg pull dust).
    """
    _size(width, height)
    key = (impact_type or "").strip().lower()
    if key not in IMPACT_PRESETS:
        raise ValueError(f"Unknown impact_type '{impact_type}'. Choices: {sorted(IMPACT_PRESETS)}")
    if not 3 <= frames <= 12:
        raise ValueError("frames must be 3-12")

    out = Path(output_filename)
    outs, cores, spks = [], [], []
    for fi in range(frames):
        ol, cr, sp = _render_impact_frame(key, fi, frames, width, height, seed)
        outs.append(ol)
        cores.append(cr)
        spks.append(sp)

    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            p_out, p_core, p_spk = [], [], []
            for fi in range(frames):
                fo = tdir / f"ol_{fi}.png"
                fc = tdir / f"cr_{fi}.png"
                fs = tdir / f"sp_{fi}.png"
                outs[fi].save(fo)
                cores[fi].save(fc)
                spks[fi].save(fs)
                p_out.append(fo)
                p_core.append(fc)
                p_spk.append(fs)
            layers = [
                ("fx_outline", p_out, 255),
                ("fx_core", p_core, 255),
                ("fx_sparks", p_spk, 255),
            ]
            _create_layered_aseprite(
                output_filename, layers, width, height, frames,
                [(key, 1, frames)], IMPACT_PRESETS[key]["palette"] + [IMPACT_PRESETS[key]["outline"]], overwrite,
            )
    else:
        sheet = Image.new("RGBA", (width * frames, height), (0, 0, 0, 0))
        for fi in range(frames):
            comp = Image.alpha_composite(Image.alpha_composite(outs[fi], cores[fi]), spks[fi])
            sheet.paste(comp, (fi * width, 0))
        with staged(out, overwrite) as tmp_out:
            sheet.save(tmp_out, "PNG")

    return json.dumps({
        "output": str(out),
        "impact_type": key,
        "frames": frames,
        "size": [width, height],
        "duration_ms": duration_ms,
        "layers": ["fx_outline", "fx_core", "fx_sparks"] if out.suffix.lower() in (".ase", ".aseprite") else ["merged_strip"],
    })
