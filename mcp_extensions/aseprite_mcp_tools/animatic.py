"""Pixel-art cinematography, storyboard, Blender-to-Aseprite pixelization, and film QA tools.

Engine-neutral pure-Pillow implementation matching Alikhann's CineScreen format
(320x180 default, 8-column strips, temporally-locked palette, fixed screen-space
Bayer 4x4 dithering, and crisp 20px letterbox safe zones).
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .. import mcp
from ..core.commands import AsepriteCommand, lua_escape
from ..core.storage import reset_selection, sprite_header, staged
from .motion import render_frames
from .reference import rgb

# Normalized Bayer 4x4 matrix shifted to [-0.47, +0.47] matching fixed screen-space film dithering.
_BAYER_4X4 = (
    (0 / 16 - 0.47, 8 / 16 - 0.47, 2 / 16 - 0.47, 10 / 16 - 0.47),
    (12 / 16 - 0.47, 4 / 16 - 0.47, 14 / 16 - 0.47, 6 / 16 - 0.47),
    (3 / 16 - 0.47, 11 / 16 - 0.47, 1 / 16 - 0.47, 9 / 16 - 0.47),
    (15 / 16 - 0.47, 7 / 16 - 0.47, 13 / 16 - 0.47, 5 / 16 - 0.47),
)


def _clamp_u8(val: float) -> int:
    if val <= 0.0:
        return 0
    if val >= 255.0:
        return 255
    return int(val + 0.5)


def _luma_mean(img: Image.Image) -> float:
    gray = img.convert("L")
    hist = gray.histogram()
    total = sum(hist)
    if total == 0:
        return 0.0
    return sum(i * c for i, c in enumerate(hist)) / total


def _luma_variance(gray: Image.Image) -> float:
    hist = gray.histogram()
    total = sum(hist)
    if total == 0:
        return 0.0
    mean = sum(i * c for i, c in enumerate(hist)) / total
    return sum(((i - mean) ** 2) * c for i, c in enumerate(hist)) / total


def _build_palette_image(palette_hex: list[str]) -> tuple[Image.Image, list[str]]:
    cleaned: list[str] = []
    flat: list[int] = []
    for h in palette_hex:
        r, g, b = rgb(h)
        hx = f"#{r:02x}{g:02x}{b:02x}"
        if hx not in cleaned:
            cleaned.append(hx)
            flat.extend([r, g, b])
    if not cleaned:
        raise ValueError("palette must contain at least one valid hex color")
    # Pad palette image to 256 RGB entries as Pillow requires for mode 'P'.
    while len(flat) < 768:
        flat.extend(flat[-3:])
    pal_img = Image.new("P", (1, 1))
    pal_img.putpalette(flat[:768])
    return pal_img, cleaned


def _quantize_frame(
    img: Image.Image,
    pal_img: Image.Image,
    dither: str,
    dither_strength: float,
) -> Image.Image:
    rgb_img = img.convert("RGB")
    if dither == "bayer" and dither_strength > 0.0:
        w, h = rgb_img.size
        src = rgb_img.tobytes()
        out = bytearray(len(src))
        # Precompute flat row offsets for speed at 320x180.
        for y in range(h):
            brow = _BAYER_4X4[y & 3]
            row_off = y * w * 3
            for x in range(w):
                bias = brow[x & 3] * dither_strength
                idx = row_off + x * 3
                out[idx] = _clamp_u8(src[idx] + bias)
                out[idx + 1] = _clamp_u8(src[idx + 1] + bias)
                out[idx + 2] = _clamp_u8(src[idx + 2] + bias)
        rgb_img = Image.frombytes("RGB", (w, h), bytes(out))
    return rgb_img.quantize(palette=pal_img, dither=Image.Dither.NONE)


def _palette_hex_from_p(pal_img: Image.Image, max_colors: int) -> list[str]:
    raw = pal_img.getpalette() or []
    out: list[str] = []
    count = min(max_colors, len(raw) // 3)
    for i in range(count):
        hx = f"#{raw[i * 3]:02x}{raw[i * 3 + 1]:02x}{raw[i * 3 + 2]:02x}"
        if hx not in out:
            out.append(hx)
    return out


def _unique_colors_across(frames: list[Image.Image], limit: int = 2048) -> int:
    seen: set[tuple[int, int, int]] = set()
    for fr in frames:
        rgb_fr = fr.convert("RGB")
        cols = rgb_fr.getcolors(maxcolors=limit + 1)
        if cols is None:
            return limit + 1
        for _, col in cols:
            seen.add(col)
            if len(seen) > limit:
                return limit + 1
    return len(seen)


def _import_png_layers_to_aseprite(
    output_path: Path,
    layer_frames: list[tuple[str, list[Path]]],
    width: int,
    height: int,
    durations_ms: list[int],
    tags: list[dict] | None = None,
    palette_hex: list[str] | None = None,
    overwrite: bool = False,
) -> None:
    """Create a multi-layer, multi-frame .aseprite from PNG images via staged Aseprite Lua."""
    if not layer_frames or not layer_frames[0][1]:
        raise ValueError("At least one layer and frame are required")
    n_frames = len(durations_ms)
    with staged(output_path, overwrite) as out_path:
        lines = [
            f"local spr = Sprite({width}, {height}, ColorMode.RGB)",
        ]
        if palette_hex:
            lines.append(f"local pal = Palette({len(palette_hex)})")
            for idx, hx in enumerate(palette_hex):
                r, g, b = rgb(hx)
                lines.append(f"pal:setColor({idx}, Color{{r={r},g={g},b={b},a=255}})")
            lines.append("spr:setPalette(pal)")
        for _ in range(max(0, n_frames - 1)):
            lines.append("spr:newEmptyFrame()")
        for f_idx, dur in enumerate(durations_ms):
            lines.append(f"spr.frames[{f_idx + 1}].duration = {max(10, int(dur)) / 1000.0}")
        for l_idx, (lname, paths) in enumerate(layer_frames):
            esc_name = lua_escape(lname)
            if l_idx == 0:
                lines.append(f'local lyr = spr.layers[1]; lyr.name = "{esc_name}"')
            else:
                lines.append(f'local lyr = spr:newLayer(); lyr.name = "{esc_name}"')
            for f_idx, p in enumerate(paths):
                if p is None:
                    continue
                esc_p = lua_escape(str(Path(p).resolve()).replace("\\", "/"))
                lines.append(f'local img = Image{{fromFile="{esc_p}"}}')
                lines.append(f"spr:newCel(lyr, spr.frames[{f_idx + 1}], img, Point(0, 0))")
        if tags:
            for tg in tags:
                tname = lua_escape(str(tg["name"]))
                lines.append(f'local t = spr:newTag({int(tg["from"])}, {int(tg["to"])}); t.name = "{tname}"')
        esc_out = lua_escape(str(out_path).replace("\\", "/"))
        lines.append(f'spr:saveAs("{esc_out}")')
        lines.append('print("OK")')
        ok, err = AsepriteCommand._checked("\n".join(lines), None)
        if not ok:
            raise RuntimeError(f"Aseprite write failed: {err}")
    reset_selection(str(output_path))


def _draw_camera_guides(width: int, height: int, letterbox_px: int) -> Image.Image:
    """Crisp opaque 1px rule-of-thirds + letterbox framing overlay (zero half-alpha)."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    bar_col = (12, 10, 16, 255)
    line_col = (196, 158, 86, 255)
    grid_col = (74, 82, 104, 255)
    if letterbox_px > 0:
        lb = min(letterbox_px, height // 4)
        draw.rectangle([0, 0, width - 1, lb - 1], fill=bar_col)
        draw.rectangle([0, height - lb, width - 1, height - 1], fill=bar_col)
        draw.line([(0, lb), (width - 1, lb)], fill=line_col)
        draw.line([(0, height - lb - 1), (width - 1, height - lb - 1)], fill=line_col)
    else:
        lb = 0
    safe_h = height - 2 * lb
    for frac in (1 / 3, 2 / 3):
        gx = int(round(width * frac))
        gy = lb + int(round(safe_h * frac))
        for y in range(lb + 1, height - lb - 1, 4):
            draw.point((gx, y), fill=grid_col)
        for x in range(0, width, 4):
            draw.point((x, gy), fill=grid_col)
    # Center crosshair (5px)
    cx, cy = width // 2, height // 2
    draw.line([(cx - 3, cy), (cx + 3, cy)], fill=line_col)
    draw.line([(cx, cy - 3), (cx, cy + 3)], fill=line_col)
    return img


def _render_shot_placeholder(width: int, height: int, letterbox_px: int, shot: dict, frame_in_shot: int, total_in_shot: int) -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    bg_hex = str(shot.get("bg", "#141c30"))
    mid_hex = str(shot.get("mid", "#243048"))
    actor_hex = str(shot.get("actor", "#c8b48e"))
    fx_hex = str(shot.get("fx", "#5ff0e6"))
    br, bg, bb = rgb(bg_hex)
    mr, mg, mb = rgb(mid_hex)
    ar, ag, ab = rgb(actor_hex)
    fr, fg, fb = rgb(fx_hex)

    bg_far = Image.new("RGBA", (width, height), (br, bg, bb, 255))
    bg_mid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    actors = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fx = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    dm = ImageDraw.Draw(bg_mid)
    horizon = height // 2 + 12
    dm.rectangle([0, horizon, width - 1, height - 1], fill=(mr, mg, mb, 255))
    # Subtle integer parallax marker moving across shot frames.
    pan = int(round((frame_in_shot / max(1, total_in_shot - 1)) * 12)) if total_in_shot > 1 else 0
    for px in range(20, width - 20, 48):
        x0 = (px - pan) % width
        dm.rectangle([x0, horizon - 18, min(width - 1, x0 + 18), horizon], fill=(max(0, mr - 10), max(0, mg - 10), max(0, mb - 8), 255))

    da = ImageDraw.Draw(actors)
    ax = width // 2 - 14 + pan
    foot_y = height - letterbox_px - 22
    # Crisp actor silhouette block with head & shoulders for storyboard staging.
    da.rectangle([ax - 6, foot_y - 34, ax + 6, foot_y], fill=(ar, ag, ab, 255))
    da.rectangle([ax - 4, foot_y - 44, ax + 4, foot_y - 35], fill=(ar, ag, ab, 255))

    df = ImageDraw.Draw(fx)
    pulse = 2 + (frame_in_shot % 3)
    df.rectangle([ax + 12 - pulse, foot_y - 26 - pulse, ax + 12 + pulse, foot_y - 26 + pulse], fill=(fr, fg, fb, 255))

    return bg_far, bg_mid, actors, fx


def _pack_strip_image(frames: list[Image.Image], cols: int, mode: str = "RGBA", pal_img: Image.Image | None = None) -> Image.Image:
    w, h = frames[0].size
    cols = max(1, int(cols))
    rows = -(-len(frames) // cols)
    if mode == "P" and pal_img is not None:
        sheet = Image.new("P", (w * cols, h * rows))
        sheet.putpalette(pal_img.getpalette())
    else:
        sheet = Image.new("RGBA", (w * cols, h * rows), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        sheet.paste(fr, ((i % cols) * w, (i // cols) * h))
    return sheet


def _load_film_frames(filename: str, expected_w: int, expected_h: int, strip_cols: int, frame_count: int) -> tuple[list[Image.Image], int, int, str]:
    p = Path(filename)
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {filename}")
    if p.suffix.lower() in (".ase", ".aseprite"):
        hdr = sprite_header(p)
        rendered = render_frames(str(p), None, 1, hdr["frames"])
        frames = [rendered[i][0].convert("RGBA") for i in sorted(rendered.keys())]
        return frames, int(hdr["width"]), int(hdr["height"]), "aseprite"
    sheet = Image.open(p).convert("RGBA")
    sw, sh = sheet.size
    if sw % expected_w != 0 or sh % expected_h != 0:
        return [sheet], sw, sh, "strip_mismatch"
    cols = min(strip_cols, sw // expected_w) if strip_cols > 0 else sw // expected_w
    rows = sh // expected_h
    max_cells = cols * rows
    n = frame_count if 0 < frame_count <= max_cells else max_cells
    frames = []
    for i in range(n):
        x0 = (i % cols) * expected_w
        y0 = (i // cols) * expected_h
        cell = sheet.crop((x0, y0, x0 + expected_w, y0 + expected_h))
        if frame_count <= 0 and cell.getchannel("A").getbbox() is None and i > 0:
            break
        frames.append(cell)
    return frames, expected_w, expected_h, "strip"


@mcp.tool()
async def create_animatic_storyboard(
    output_filename: str,
    shots: list[dict],
    width: int = 320,
    height: int = 180,
    fps: int = 8,
    letterbox_px: int = 20,
    palette: list[str] | None = None,
    overwrite: bool = False,
) -> str:
    """Create a multi-layer pixel-art cutscene storyboard .aseprite with shot tags and safe-zone guides.

    Layers: bg_far, bg_mid, actors, fx_overlay, camera_guides (opaque 1px guides, zero half-alpha).
    Each shot dict supports: name, frames (int), duration_ms (optional int), bg/mid/actor/fx hex colors.
    """
    if not shots:
        return json.dumps({"ok": False, "error": "shots list must not be empty"})
    out = Path(output_filename)
    if out.exists() and not overwrite:
        return json.dumps({"ok": False, "error": f"{output_filename} exists; pass overwrite=true"})
    out.parent.mkdir(parents=True, exist_ok=True)
    default_ms = max(16, int(round(1000 / max(1, fps))))

    layer_names = ("bg_far", "bg_mid", "actors", "fx_overlay", "camera_guides")
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        guide_img = _draw_camera_guides(width, height, letterbox_px)
        guide_path = tdir / "guide.png"
        guide_img.save(guide_path)

        layer_paths: dict[str, list[Path]] = {ln: [] for ln in layer_names}
        durations_ms: list[int] = []
        tags: list[dict] = []
        cursor = 1
        for s_idx, shot in enumerate(shots):
            n_fr = max(1, int(shot.get("frames", 4)))
            dur = max(16, int(shot.get("duration_ms", default_ms)))
            name = str(shot.get("name", f"shot_{s_idx + 1}"))
            tags.append({"name": name, "from": cursor, "to": cursor + n_fr - 1})
            for i in range(n_fr):
                bf, bm, ac, fx = _render_shot_placeholder(width, height, letterbox_px, shot, i, n_fr)
                for lname, im in (("bg_far", bf), ("bg_mid", bm), ("actors", ac), ("fx_overlay", fx)):
                    fp = tdir / f"{lname}_{cursor + i:03d}.png"
                    im.save(fp)
                    layer_paths[lname].append(fp)
                layer_paths["camera_guides"].append(guide_path)
                durations_ms.append(dur)
            cursor += n_fr

        _import_png_layers_to_aseprite(
            out,
            [(ln, layer_paths[ln]) for ln in layer_names],
            width,
            height,
            durations_ms,
            tags=tags,
            palette_hex=palette,
            overwrite=overwrite,
        )

    return json.dumps({
        "ok": True,
        "output": str(out),
        "width": width,
        "height": height,
        "frames": len(durations_ms),
        "layers": list(layer_names),
        "tags": [t["name"] for t in tags],
        "letterbox_px": letterbox_px,
    }, indent=2)


@mcp.tool()
async def pixelize_render_sequence(
    input_dir: str,
    output_filename: str,
    width: int = 320,
    height: int = 180,
    palette: list[str] | None = None,
    colors: int = 40,
    dither: str = "bayer",
    dither_strength: float = 9.0,
    fps: int = 8,
    cols: int = 8,
    export_strip: str = "",
    overwrite: bool = False,
) -> str:
    """Convert a Blender 3D PNG sequence into a pixel-perfect editable .aseprite clip (and optional CineScreen strip).

    Uses ONE temporally-locked palette across all frames to eliminate color boiling,
    BOX downscaling (or NEAREST on exact/upscale) to avoid blurry mixels, and fixed
    screen-space Bayer 4x4 ordered dithering.
    """
    src_dir = Path(input_dir)
    if not src_dir.is_dir():
        return json.dumps({"ok": False, "error": f"input_dir not found: {input_dir}"})
    files = sorted(src_dir.glob("*.png"))
    if not files:
        return json.dumps({"ok": False, "error": f"No PNG frames found in {input_dir}"})
    out = Path(output_filename)
    if out.exists() and not overwrite:
        return json.dumps({"ok": False, "error": f"{output_filename} exists; pass overwrite=true"})
    out.parent.mkdir(parents=True, exist_ok=True)

    resized: list[Image.Image] = []
    for p in files:
        im = Image.open(p).convert("RGB")
        if im.size != (width, height):
            resample = Image.Resampling.BOX if (im.width > width or im.height > height) else Image.Resampling.NEAREST
            im = im.resize((width, height), resample)
        resized.append(im)

    if palette:
        pal_img, pal_hex = _build_palette_image(palette)
    else:
        step = max(1, len(resized) // 8)
        samples = resized[::step]
        mosaic = Image.new("RGB", (width, height * len(samples)))
        for idx, sm in enumerate(samples):
            mosaic.paste(sm, (0, idx * height))
        q = mosaic.quantize(colors=max(2, min(256, int(colors))), method=Image.Quantize.MEDIANCUT, kmeans=3, dither=Image.Dither.NONE)
        pal_hex = _palette_hex_from_p(q, max(2, min(256, int(colors))))
        pal_img = q

    dither_mode = (dither or "bayer").strip().lower()
    qframes = [_quantize_frame(fr, pal_img, dither_mode, float(dither_strength)) for fr in resized]
    dur_ms = max(16, int(round(1000 / max(1, fps))))

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        png_paths: list[Path] = []
        for idx, qf in enumerate(qframes):
            fp = tdir / f"f_{idx:03d}.png"
            qf.convert("RGBA").save(fp)
            png_paths.append(fp)
        _import_png_layers_to_aseprite(
            out,
            [("render_pixel", png_paths)],
            width,
            height,
            [dur_ms] * len(qframes),
            tags=[{"name": out.stem, "from": 1, "to": len(qframes)}],
            palette_hex=pal_hex,
            overwrite=overwrite,
        )

    strip_out = ""
    if export_strip:
        sp = Path(export_strip)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sheet = _pack_strip_image(qframes, cols=cols, mode="P", pal_img=pal_img)
        sheet.save(sp)
        strip_out = str(sp)

    return json.dumps({
        "ok": True,
        "frames": len(qframes),
        "width": width,
        "height": height,
        "unique_colors": _unique_colors_across(qframes),
        "palette_hex": pal_hex,
        "dither": dither_mode,
        "fps": fps,
        "output_aseprite": str(out),
        "output_strip": strip_out,
    }, indent=2)


@mcp.tool()
async def audit_animatic_film(
    filename: str,
    expected_width: int = 320,
    expected_height: int = 180,
    max_colors: int = 48,
    safe_letterbox_px: int = 20,
    max_cut_luma_jump: float = 105.0,
    strip_cols: int = 8,
    frame_count: int = 0,
) -> str:
    """Audit a pixel-art cutscene (.aseprite or 8-column .png strip) for cinematic and pixel-perfect QA.

    Validates exact cell size, global palette budget, temporal pixel-boil stability,
    letterbox safe-zone contrast share, cut-to-cut luminance jump, and motion activity.
    """
    frames, cw, ch, source_kind = _load_film_frames(filename, expected_width, expected_height, strip_cols, frame_count)
    issues: list[str] = []

    if source_kind == "strip_mismatch" or cw != expected_width or ch != expected_height:
        issues.append(f"cell_size_mismatch:{cw}x{ch}!={expected_width}x{expected_height}")

    unique_colors = _unique_colors_across(frames)
    if unique_colors > max_colors:
        issues.append(f"palette_bloat:{unique_colors}>{max_colors}")

    # Temporal stability / pixel-boil rate (fraction of pixels jumping sharply in consecutive frames).
    boil_rates: list[float] = []
    lumas = [_luma_mean(fr) for fr in frames]
    luma_jumps = [abs(lumas[i] - lumas[i - 1]) for i in range(1, len(lumas))]
    identical_frames = 0
    for i in range(1, len(frames)):
        g0 = frames[i - 1].convert("L").tobytes()
        g1 = frames[i].convert("L").tobytes()
        if g0 == g1:
            identical_frames += 1
            boil_rates.append(0.0)
            continue
        jumps = 0
        total = max(1, len(g0))
        # Sample stride 2 for fast accurate boil estimation across 320x180.
        step = 2 if total > 20000 else 1
        sampled = 0
        for idx in range(0, total, step):
            sampled += 1
            if abs(g1[idx] - g0[idx]) > 42:
                jumps += 1
        boil_rates.append(jumps / max(1, sampled))

    mean_boil = sum(boil_rates) / len(boil_rates) if boil_rates else 0.0
    max_jump = max(luma_jumps) if luma_jumps else 0.0
    if max_jump > max_cut_luma_jump:
        issues.append(f"cut_luma_jump:{max_jump:.1f}>{max_cut_luma_jump:.1f}")
    if mean_boil > 0.35:
        issues.append(f"temporal_boil:{mean_boil:.3f}>0.350")
    if len(frames) > 1 and identical_frames == len(frames) - 1:
        issues.append("static_sequence:all_frames_identical")

    # Safe-zone framing share: ensure letterbox bars don't steal the focal contrast.
    safe_shares: list[float] = []
    lb = max(0, min(safe_letterbox_px, ch // 4))
    for fr in frames:
        gray = fr.convert("L")
        full_var = _luma_variance(gray)
        if full_var < 1e-3 or lb == 0:
            safe_shares.append(1.0)
            continue
        safe_crop = gray.crop((0, lb, cw, ch - lb))
        safe_var = _luma_variance(safe_crop)
        # Share weighted by safe area proportion clamped to [0, 1].
        area_ratio = (ch - 2 * lb) / max(1, ch)
        share = min(1.0, (safe_var * area_ratio) / max(1e-3, full_var))
        safe_shares.append(share)
    mean_safe_share = sum(safe_shares) / len(safe_shares) if safe_shares else 1.0
    if lb > 0 and mean_safe_share < 0.55:
        issues.append(f"letterbox_clips_subject:{mean_safe_share:.3f}<0.550")

    return json.dumps({
        "valid": len(issues) == 0,
        "source": source_kind,
        "issues": issues,
        "metrics": {
            "frames": len(frames),
            "cell_width": cw,
            "cell_height": ch,
            "unique_colors": unique_colors,
            "max_colors": max_colors,
            "mean_luma": round(sum(lumas) / len(lumas), 2) if lumas else 0.0,
            "max_cut_luma_jump": round(max_jump, 2),
            "mean_boil_rate": round(mean_boil, 4),
            "safe_zone_contrast_share": round(mean_safe_share, 4),
            "identical_transitions": identical_frames,
        },
    }, indent=2)


@mcp.tool()
async def export_cine_strip(
    filename: str,
    output_png: str,
    cols: int = 8,
    fps: int = 8,
    y_offset: int = 0,
    overwrite: bool = False,
) -> str:
    """Export an .aseprite cutscene clip to an 8-column CineScreen-compatible PNG strip + quadros.json entry."""
    src = Path(filename)
    if not src.is_file():
        return json.dumps({"ok": False, "error": f"File not found: {filename}"})
    out = Path(output_png)
    if out.exists() and not overwrite:
        return json.dumps({"ok": False, "error": f"{output_png} exists; pass overwrite=true"})
    out.parent.mkdir(parents=True, exist_ok=True)
    hdr = sprite_header(src)
    rendered = render_frames(str(src), None, 1, hdr["frames"])
    frames = [rendered[i][0].convert("RGBA") for i in sorted(rendered.keys())]
    sheet = _pack_strip_image(frames, cols=cols, mode="RGBA")
    sheet.save(out)
    return json.dumps({
        "ok": True,
        "output_png": str(out),
        "sheet_size": [sheet.width, sheet.height],
        "quadros_entry": {
            src.stem: {"n": len(frames), "fps": int(fps), "y": int(y_offset)},
        },
    }, indent=2)
