"""Anatomy, proportion, 8-direction coherence, and reference-to-study tools.

Engine-neutral diagnostics and layered template builders built on top of PIL
and Aseprite batch scripting. Every output file uses staged atomic publishing.
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .. import mcp
from ..core.commands import AsepriteCommand, lua_escape
from ..core.region import parse_region
from ..core.storage import reset_selection, sprite_header, staged
from .motion import _clip, render_frames
from .reference import _clean, _load, _match, _palette, _remove, _save, _size, rgb

_DIRS_8 = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
_MIRROR_PAIRS_8 = ((2, 6, "E_W"), (1, 7, "SE_SW"), (3, 5, "NE_NW"))
_BANDS = (
    ("head_band", 0.00, 0.22),
    ("shoulder_band", 0.22, 0.40),
    ("waist_band", 0.40, 0.58),
    ("hip_band", 0.58, 0.74),
    ("legs_band", 0.74, 1.00),
)


def _dir_labels(count: int) -> list[str]:
    if count == 8:
        return list(_DIRS_8)
    return [f"dir_{i + 1}" for i in range(count)]


def _luma(r: int, g: int, b: int) -> float:
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _mask_metrics(img: Image.Image) -> dict:
    rgba = img.convert("RGBA")
    alpha = rgba.getchannel("A")
    w, h = rgba.size
    hist = alpha.histogram()
    half_alpha = sum(hist[1:255])
    bbox = alpha.getbbox()
    if bbox is None:
        return {
            "empty": True,
            "bbox": None,
            "width": 0,
            "height": 0,
            "feet_y": None,
            "area": 0,
            "centroid": None,
            "half_alpha_pixels": half_alpha,
        }
    px = rgba.load()
    sx = sy = area = 0
    for y in range(bbox[1], bbox[3]):
        for x in range(bbox[0], bbox[2]):
            if px[x, y][3] > 0:
                sx += x
                sy += y
                area += 1
    return {
        "empty": False,
        "bbox": [bbox[0], bbox[1], bbox[2] - bbox[0], bbox[3] - bbox[1]],
        "width": bbox[2] - bbox[0],
        "height": bbox[3] - bbox[1],
        "feet_y": bbox[3] - 1,
        "area": area,
        "centroid": [round(sx / area, 2), round(sy / area, 2)],
        "half_alpha_pixels": half_alpha,
    }


def _silhouette_iou_flipped(img_a: Image.Image, img_b: Image.Image) -> float:
    """Compute IoU between silhouette A and horizontally flipped silhouette B, aligned by bbox center-bottom."""
    aa = img_a.convert("RGBA").getchannel("A")
    bb = ImageOps.mirror(img_b.convert("RGBA")).getchannel("A")
    ba, bbb = aa.getbbox(), bb.getbbox()
    if ba is None or bbb is None:
        return 0.0
    ca = aa.crop(ba).point(lambda v: 1 if v > 0 else 0)
    cb = bb.crop(bbb).point(lambda v: 1 if v > 0 else 0)
    tw = max(ca.width, cb.width)
    th = max(ca.height, cb.height)
    pa = Image.new("L", (tw, th), 0)
    pb = Image.new("L", (tw, th), 0)
    pa.paste(ca, ((tw - ca.width) // 2, th - ca.height))
    pb.paste(cb, ((tw - cb.width) // 2, th - cb.height))
    da = pa.tobytes()
    db = pb.tobytes()
    inter = 0
    union = 0
    for va, vb in zip(da, db):
        if va or vb:
            union += 1
            if va and vb:
                inter += 1
    return round(inter / union, 4) if union else 0.0


def _load_frame_image(filename: str, frame_index: int, layer_name: str) -> Image.Image:
    p = Path(filename)
    if not p.is_file():
        raise FileNotFoundError(f"File {filename} not found")
    if p.suffix.lower() in (".ase", ".aseprite"):
        header = sprite_header(p)
        if not 1 <= frame_index <= header["frames"]:
            raise ValueError(f"Frame {frame_index} out of range (sprite has {header['frames']} frames)")
        frames = render_frames(filename, layer_name, frame_index, frame_index)
        return frames[frame_index][0].convert("RGBA")
    return _load(filename)


def _auto_remove_paper_bg(image: Image.Image, tolerance: int = 36) -> Image.Image:
    """Remove light paper/margin background connected to image borders."""
    rgba = image.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    avg_r = sum(c[0] for c in corners) // 4
    avg_g = sum(c[1] for c in corners) // 4
    avg_b = sum(c[2] for c in corners) // 4
    hex_col = f"#{avg_r:02X}{avg_g:02X}{avg_b:02X}"
    return _remove(rgba, hex_col, tolerance, connected=True)


def _draw_guide_overlay(
    draw: ImageDraw.ImageDraw,
    width: int,
    height: int,
    figure_height: int,
    feet_y: int,
    head_ratio: float,
    shoulder_width: int,
    hip_width: int,
) -> None:
    cx = width // 2
    crown_y = max(0, feet_y - figure_height)
    chin_y = min(height - 1, crown_y + max(2, round(figure_height * head_ratio)))
    shoulder_y = min(height - 1, chin_y + max(1, round(figure_height * 0.04)))
    waist_y = min(height - 1, crown_y + round(figure_height * 0.44))
    hip_y = min(height - 1, crown_y + round(figure_height * 0.56))
    knee_y = min(height - 1, crown_y + round(figure_height * 0.78))

    cyan = (88, 224, 224, 255)
    gold = (242, 198, 92, 255)
    rose = (224, 112, 132, 255)
    soft = (160, 178, 210, 255)

    # Vertical center plumb line
    for y in range(crown_y, min(height, feet_y + 1)):
        if y % 2 == 0:
            draw.point((cx, y), fill=soft)

    # Ground / feet baseline
    gx0, gx1 = max(0, cx - max(10, shoulder_width)), min(width - 1, cx + max(10, shoulder_width))
    draw.line([(gx0, feet_y), (gx1, feet_y)], fill=gold)

    # Crown & chin ticks
    draw.line([(max(0, cx - 5), crown_y), (min(width - 1, cx + 5), crown_y)], fill=cyan)
    draw.line([(max(0, cx - 4), chin_y), (min(width - 1, cx + 4), chin_y)], fill=cyan)

    # Shoulder, waist, hip, knee markers
    sh_half = max(1, shoulder_width // 2)
    hip_half = max(1, hip_width // 2)
    waist_half = max(1, int(round((shoulder_width + hip_width) * 0.22)))
    draw.line([(max(0, cx - sh_half), shoulder_y), (min(width - 1, cx + sh_half), shoulder_y)], fill=rose)
    draw.line([(max(0, cx - waist_half), waist_y), (min(width - 1, cx + waist_half), waist_y)], fill=soft)
    draw.line([(max(0, cx - hip_half), hip_y), (min(width - 1, cx + hip_half), hip_y)], fill=cyan)
    draw.line([(max(0, cx - 4), knee_y), (min(width - 1, cx + 4), knee_y)], fill=soft)


def _create_layered_aseprite(
    output_filename: str,
    layer_images: list[tuple[str, list[Path], int]],
    width: int,
    height: int,
    frames: int,
    tags: list[tuple[str, int, int]] | None,
    palette: list[str] | None,
    overwrite: bool,
) -> None:
    """Build a multi-layer, multi-frame .aseprite file from PNG cel files via staged save."""
    target = Path(output_filename)
    if target.suffix.lower() not in (".ase", ".aseprite"):
        raise ValueError("Output must be .ase or .aseprite")
    if palette is not None:
        pal_rgbs = [rgb(c) for c in palette]
    else:
        pal_rgbs = []

    with staged(target, overwrite) as out_path:
        lines = [
            f"local spr = Sprite({width}, {height}, ColorMode.RGB)",
        ]
        if pal_rgbs:
            lines.append(f"local pal = Palette({len(pal_rgbs) + 1})")
            lines.append("pal:setColor(0, Color{r=0,g=0,b=0,a=0})")
            for idx, (r, g, b) in enumerate(pal_rgbs, start=1):
                lines.append(f"pal:setColor({idx}, Color{{r={r},g={g},b={b},a=255}})")
            lines.append("spr:setPalette(pal)")
        for _ in range(max(0, frames - 1)):
            lines.append("spr:newFrame()")
        for li, (lname, img_paths, opacity) in enumerate(layer_images):
            esc = lua_escape(lname)
            if li == 0:
                lines.append(f'local lyr = spr.layers[1]; lyr.name = "{esc}"')
            else:
                lines.append(f'local lyr = spr:newLayer(); lyr.name = "{esc}"')
            lines.append(f"lyr.opacity = {int(max(0, min(255, opacity)))}")
            for fi, ip in enumerate(img_paths, start=1):
                if ip is not None and Path(ip).is_file():
                    esc_p = lua_escape(str(Path(ip).resolve()).replace("\\", "/"))
                    lines.append(f'local im = Image{{fromFile="{esc_p}"}}')
                    lines.append(f"spr:newCel(lyr, spr.frames[{fi}], im, Point(0, 0))")
        if tags:
            for tname, f0, f1 in tags:
                lines.append(f'local t = spr:newTag({f0}, {f1}); t.name = "{lua_escape(tname)}"')
        esc_out = lua_escape(str(out_path).replace("\\", "/"))
        lines.append(f'spr:saveAs("{esc_out}")')
        lines.append('print("OK")')
        ok, reason = AsepriteCommand._checked("\n".join(lines), None)
        if not ok:
            raise ValueError(f"Failed to build Aseprite file: {reason}")
    reset_selection(output_filename)


@mcp.tool()
async def check_direction_coherence(
    filename: str,
    directions: int = 8,
    layer_name: str = "",
    tag: str = "",
    cell_width: int = 0,
    cell_height: int = 0,
    max_height_drift_px: int = 3,
    max_feet_drift_px: int = 2,
    max_mirror_delta_pct: float = 18.0,
    min_mirror_iou: float = 0.72,
    max_mass_variance_pct: float = 38.0,
) -> str:
    """Measure height, feet anchor, mass variance, and L/R mirror symmetry across directions.

    Supports either multi-frame directional sprites (one frame per direction,
    optionally scoped by `tag`) OR grid spritesheets (set `cell_width` and
    `cell_height` to slice `directions` rows from column 0 of frame 1).
    """
    p = Path(filename)
    if not p.is_file():
        return f"File {filename} not found"
    if not 2 <= directions <= 16:
        raise ValueError("directions must be 2-16")
    if (cell_width > 0) != (cell_height > 0):
        raise ValueError("Provide both cell_width and cell_height, or neither")
    if max_height_drift_px < 0 or max_feet_drift_px < 0:
        raise ValueError("Drift thresholds must be >= 0")

    labels = _dir_labels(directions)
    imgs: list[Image.Image] = []

    if cell_width > 0 and cell_height > 0:
        sheet = _load_frame_image(filename, 1, layer_name)
        if sheet.width < cell_width or sheet.height < cell_height * directions:
            raise ValueError(
                f"Sheet ({sheet.width}x{sheet.height}) is smaller than "
                f"{cell_width}x{cell_height * directions} for {directions} direction rows"
            )
        for d in range(directions):
            imgs.append(sheet.crop((0, d * cell_height, cell_width, (d + 1) * cell_height)))
    else:
        if p.suffix.lower() not in (".ase", ".aseprite"):
            raise ValueError("Provide cell_width/cell_height for PNG spritesheets")
        start, end, _ = await _clip(filename, tag)
        count = end - start + 1
        if count < directions:
            raise ValueError(f"Clip has {count} frames, fewer than directions={directions}")
        rendered = render_frames(filename, layer_name, start, start + directions - 1)
        imgs = [rendered[start + d][0].convert("RGBA") for d in range(directions)]

    dir_reports = []
    heights, feet_ys, areas = [], [], []
    warnings: list[str] = []
    half_alpha_total = 0

    for idx, (label, im) in enumerate(zip(labels, imgs)):
        m = _mask_metrics(im)
        m["dir"] = label
        m["index"] = idx
        dir_reports.append(m)
        half_alpha_total += m["half_alpha_pixels"]
        if m["empty"]:
            warnings.append(f"{label}: empty direction frame")
        else:
            heights.append(m["height"])
            feet_ys.append(m["feet_y"])
            areas.append(m["area"])
            if m["half_alpha_pixels"] > 0:
                warnings.append(f"{label}: {m['half_alpha_pixels']} semi-transparent pixels")

    height_drift = (max(heights) - min(heights)) if heights else 0
    feet_drift = (max(feet_ys) - min(feet_ys)) if feet_ys else 0
    max_area = max(areas) if areas else 0
    min_area = min(areas) if areas else 0
    mass_variance_pct = round((max_area - min_area) / max_area * 100.0, 2) if max_area else 0.0

    if height_drift > max_height_drift_px:
        warnings.append(f"height drift {height_drift}px exceeds limit {max_height_drift_px}px")
    if feet_drift > max_feet_drift_px:
        warnings.append(f"feet baseline drift {feet_drift}px exceeds limit {max_feet_drift_px}px")
    if mass_variance_pct > max_mass_variance_pct:
        warnings.append(f"mass variance {mass_variance_pct}% exceeds limit {max_mass_variance_pct}%")

    mirror_pairs = []
    if directions == 8:
        for ia, ib, pair_name in _MIRROR_PAIRS_8:
            ma, mb = dir_reports[ia], dir_reports[ib]
            if ma["empty"] or mb["empty"]:
                mirror_pairs.append({"pair": pair_name, "valid": False, "iou": 0.0})
                warnings.append(f"{pair_name}: missing silhouette in mirror pair")
                continue
            area_delta_pct = round(abs(ma["area"] - mb["area"]) / max(ma["area"], mb["area"], 1) * 100.0, 2)
            iou = _silhouette_iou_flipped(imgs[ia], imgs[ib])
            entry = {
                "pair": pair_name,
                "width_delta_px": abs(ma["width"] - mb["width"]),
                "height_delta_px": abs(ma["height"] - mb["height"]),
                "area_delta_pct": area_delta_pct,
                "flipped_iou": iou,
                "valid": area_delta_pct <= max_mirror_delta_pct and iou >= min_mirror_iou,
            }
            mirror_pairs.append(entry)
            if area_delta_pct > max_mirror_delta_pct:
                warnings.append(
                    f"{pair_name}: mirror area delta {area_delta_pct}% exceeds {max_mirror_delta_pct}%"
                )
            if iou < min_mirror_iou:
                warnings.append(
                    f"{pair_name}: mirror silhouette IoU {iou} below {min_mirror_iou}"
                )

    return json.dumps({
        "file": str(p),
        "coherent": not warnings,
        "summary": {
            "directions": directions,
            "avg_height_px": round(sum(heights) / len(heights), 2) if heights else 0.0,
            "height_drift_px": height_drift,
            "feet_drift_px": feet_drift,
            "feet_y_range": [min(feet_ys), max(feet_ys)] if feet_ys else [],
            "mass_variance_pct": mass_variance_pct,
            "half_alpha_total": half_alpha_total,
        },
        "mirror_pairs": mirror_pairs,
        "directions": dir_reports,
        "warnings": warnings,
    })


@mcp.tool()
async def analyze_anatomy_proportions(
    filename: str,
    frame_index: int = 1,
    layer_name: str = "",
    region: str = "",
) -> str:
    """Measure silhouette proportion bands, stance, L-doubles, alpha hygiene, and shading bias."""
    if not Path(filename).is_file():
        return f"File {filename} not found"
    rect = parse_region(region)
    if isinstance(rect, str):
        return rect

    img = _load_frame_image(filename, frame_index, layer_name)
    if rect is not None:
        rx, ry, rw, rh = rect
        img = img.crop((max(0, rx), max(0, ry), min(img.width, rx + rw), min(img.height, ry + rh)))

    alpha = img.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        return json.dumps({"empty": True, "notes": ["No opaque pixels found in target frame/region"]})

    x0, y0, x1, y1 = bbox
    fig_w = x1 - x0
    fig_h = y1 - y0
    px = img.load()
    hist = alpha.histogram()
    half_alpha = sum(hist[1:255])

    opaque = 0
    row_widths: list[int] = []
    for y in range(y0, y1):
        xs = [x for x in range(x0, x1) if px[x, y][3] > 0]
        if xs:
            opaque += len(xs)
            row_widths.append(xs[-1] - xs[0] + 1)
        else:
            row_widths.append(0)

    bands = {}
    for bname, f0, f1 in _BANDS:
        i0 = int(math.floor(f0 * fig_h))
        i1 = max(i0 + 1, int(math.ceil(f1 * fig_h)))
        sl = row_widths[i0:min(fig_h, i1)]
        bands[bname] = {
            "max_width_px": max(sl) if sl else 0,
            "avg_width_px": round(sum(sl) / len(sl), 2) if sl else 0.0,
        }

    head_w = bands["head_band"]["max_width_px"]
    sh_w = bands["shoulder_band"]["max_width_px"]
    waist_w = bands["waist_band"]["avg_width_px"]
    hip_w = bands["hip_band"]["max_width_px"]
    feet_span = row_widths[-1] if row_widths else 0

    # Detect 1px contour L-doubles (classic jagged pixel-art staircase artifact).
    mask = [[1 if px[x, y][3] > 0 else 0 for x in range(x0, x1)] for y in range(y0, y1)]
    boundary = set()
    for y in range(fig_h):
        for x in range(fig_w):
            if not mask[y][x]:
                continue
            if (
                x == 0 or y == 0 or x == fig_w - 1 or y == fig_h - 1
                or not mask[y - 1][x] or not mask[y + 1][x]
                or not mask[y][x - 1] or not mask[y][x + 1]
            ):
                boundary.add((x, y))
    l_doubles = 0
    for x, y in boundary:
        # 1px outer-corner double where orthogonal neighbors exist along contour and diagonal is empty.
        for dx, dy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            if (x + dx, y) in boundary and (x, y + dy) in boundary and (x + dx, y + dy) not in boundary:
                if 0 <= x + dx < fig_w and 0 <= y + dy < fig_h and not mask[y + dy][x + dx]:
                    l_doubles += 1

    # Compare top-left vs bottom-right opaque luminance to detect flat/pillow shading.
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    tl_lum, br_lum, edge_lum, center_lum = [], [], [], []
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            lm = _luma(r, g, b)
            if x < cx and y < cy:
                tl_lum.append(lm)
            elif x >= cx and y >= cy:
                br_lum.append(lm)
            dist = math.hypot((x - cx) / max(fig_w / 2.0, 1.0), (y - cy) / max(fig_h / 2.0, 1.0))
            if dist < 0.45:
                center_lum.append(lm)
            elif dist > 0.78:
                edge_lum.append(lm)

    tl_avg = sum(tl_lum) / len(tl_lum) if tl_lum else 0.0
    br_avg = sum(br_lum) / len(br_lum) if br_lum else 0.0
    light_bias = round(tl_avg - br_avg, 2)
    center_avg = sum(center_lum) / len(center_lum) if center_lum else 0.0
    edge_avg = sum(edge_lum) / len(edge_lum) if edge_lum else 0.0
    pillow_risk = bool(center_lum and edge_lum and (center_avg - edge_avg) > 38.0 and abs(light_bias) < 4.0)

    notes = []
    if half_alpha > 0:
        notes.append(f"{half_alpha} semi-transparent pixels detected; convert to binary alpha.")
    if pillow_risk:
        notes.append("High pillow-shading risk: center is much brighter than edges with weak top-left bias.")
    if light_bias < -12.0:
        notes.append(f"Bottom-right appears brighter than top-left (bias={light_bias}); verify global light direction.")

    return json.dumps({
        "empty": False,
        "bbox": [x0, y0, fig_w, fig_h],
        "height_px": fig_h,
        "width_px": fig_w,
        "aspect_ratio": round(fig_h / max(fig_w, 1), 2),
        "solidity": round(opaque / max(fig_w * fig_h, 1), 3),
        "half_alpha_pixels": half_alpha,
        "feet_stance_width_px": feet_span,
        "bands": bands,
        "ratios": {
            "shoulder_to_hip": round(sh_w / max(hip_w, 1), 2),
            "shoulder_to_waist": round(sh_w / max(waist_w, 1), 2),
            "head_width_to_shoulder": round(head_w / max(sh_w, 1), 2),
        },
        "l_double_count": l_doubles,
        "shading": {
            "top_left_luma": round(tl_avg, 2),
            "bottom_right_luma": round(br_avg, 2),
            "top_left_bias": light_bias,
            "pillow_shading_risk": pillow_risk,
        },
        "notes": notes,
    })


@mcp.tool()
async def create_anatomy_template(
    output_filename: str,
    width: int = 80,
    height: int = 80,
    directions: int = 8,
    figure_height: int = 50,
    feet_y: int = 64,
    head_ratio: float = 0.22,
    shoulder_width: int = 14,
    hip_width: int = 10,
    palette: list[str] | None = None,
    overwrite: bool = False,
) -> str:
    """Create a layered .aseprite anatomy guide template across 1-16 directions."""
    _size(width, height)
    if not 1 <= directions <= 16:
        raise ValueError("directions must be 1-16")
    if not 8 <= figure_height <= height:
        raise ValueError("figure_height must fit within canvas height")
    if not 1 <= feet_y < height:
        raise ValueError("feet_y must be inside canvas height")
    if not 0.08 <= head_ratio <= 0.45:
        raise ValueError("head_ratio must be 0.08-0.45")

    labels = _dir_labels(directions)
    with tempfile.TemporaryDirectory() as tmp:
        guide_png = Path(tmp) / "guide.png"
        guide = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(guide)
        _draw_guide_overlay(draw, width, height, figure_height, feet_y, head_ratio, shoulder_width, hip_width)
        guide.save(guide_png, "PNG")

        layers = [
            ("guide_anatomy", [guide_png] * directions, 255),
            ("silhouette", [], 255),
            ("body", [], 255),
            ("clothing", [], 255),
            ("head", [], 255),
            ("detail", [], 255),
        ]
        tags = [(label, i + 1, i + 1) for i, label in enumerate(labels)]
        _create_layered_aseprite(output_filename, layers, width, height, directions, tags, palette, overwrite)

    return json.dumps({
        "output": str(Path(output_filename)),
        "size": [width, height],
        "directions": directions,
        "tags": labels,
        "layers": [l[0] for l in layers],
        "figure_height": figure_height,
        "feet_y": feet_y,
    })


@mcp.tool()
async def convert_reference_to_study(
    filename: str,
    output_filename: str,
    width: int = 80,
    height: int = 80,
    figure_height: int = 50,
    feet_y: int = 64,
    colors: int = 12,
    background: str = "",
    tolerance: int = 24,
    palette: list[str] | None = None,
    add_guides: bool = True,
    overwrite: bool = False,
) -> str:
    """Convert a still anatomy/gesture reference into a pixel-art study sprite or layered .aseprite.

    Pass `background="auto"` for light-paper scans/engravings, a `#RRGGBB` hex
    color for chroma removal, or `""` to keep existing transparency.
    """
    _size(width, height)
    if not 8 <= figure_height <= height:
        raise ValueError("figure_height must fit within canvas height")
    if not 1 <= feet_y < height:
        raise ValueError("feet_y must be inside canvas height")

    src = _load(filename)
    if background.strip().lower() == "auto":
        src = _auto_remove_paper_bg(src, tolerance=tolerance)
    elif background.strip():
        src = _remove(src, background.strip(), tolerance=tolerance, connected=True)

    bbox = src.getchannel("A").getbbox()
    if bbox is None:
        raise ValueError("No foreground pixels left after background removal")
    cropped = src.crop(bbox)
    cw, ch = cropped.size
    max_w = max(4, width - 4)
    scale = min(figure_height / max(ch, 1), max_w / max(cw, 1))
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))

    resized = cropped.resize((nw, nh), Image.Resampling.BOX)
    resized = _clean(resized, 96, False)
    target_pal = _palette(resized, colors) if palette is None else [rgb(c) for c in palette]
    quantized = _match(resized, target_pal)

    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    dx = (width - nw) // 2
    dy = max(0, min(height - nh, feet_y - nh + 1))
    canvas.alpha_composite(quantized, (dx, dy))

    out_path = Path(output_filename)
    if out_path.suffix.lower() == ".png":
        return _save(canvas, filename, output_filename, overwrite)
    if out_path.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as tmp:
            ref_png = Path(tmp) / "ref.png"
            canvas.save(ref_png, "PNG")
            layers = [("reference_study", [ref_png], 255)]
            if add_guides:
                guide_png = Path(tmp) / "guide.png"
                g = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                _draw_guide_overlay(
                    ImageDraw.Draw(g),
                    width,
                    height,
                    nh,
                    dy + nh - 1,
                    0.22,
                    max(6, nw // 2),
                    max(4, nw // 3),
                )
                g.save(guide_png, "PNG")
                layers.append(("guide_anatomy", [guide_png], 150))
            layers.append(("draw", [], 255))
            _create_layered_aseprite(
                output_filename,
                layers,
                width,
                height,
                1,
                [("study", 1, 1)],
                palette,
                overwrite,
            )
        return json.dumps({
            "output": str(out_path),
            "width": width,
            "height": height,
            "subject_size": [nw, nh],
            "placed_at": [dx, dy],
            "colors": len(target_pal),
            "guides": add_guides,
        })
    raise ValueError("Output must be .png or .aseprite")
