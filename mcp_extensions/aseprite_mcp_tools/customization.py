"""Character customization head-strip QA and Aseprite packing tools.

Engine-neutral pure-Pillow validator matching Alikhann's 8-direction 56x56 head-layer
convention (448x56 RGBA strip, MID=(28,28), order S/SE/E/NE/N/NW/W/SW).
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

from .. import mcp
from ..core.storage import sprite_header
from .anatomy import _create_layered_aseprite
from .motion import render_frames

DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
MIRROR_PAIRS_8 = ((1, 7, "SE_SW"), (2, 6, "E_W"), (3, 5, "NE_NW"))


def _iou_flipped(img_a: Image.Image, img_b: Image.Image) -> float:
    aa = img_a.convert("RGBA").getchannel("A")
    bb = ImageOps.mirror(img_b.convert("RGBA")).getchannel("A")
    da = aa.tobytes()
    db = bb.tobytes()
    inter = 0
    union = 0
    for va, vb in zip(da, db):
        a_on = va > 0
        b_on = vb > 0
        if a_on or b_on:
            union += 1
            if a_on and b_on:
                inter += 1
    return round(inter / union, 4) if union else 1.0


def _load_head_cells(filename: str, cell_size: int, directions: int) -> tuple[list[Image.Image], str]:
    p = Path(filename)
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {filename}")
    if p.suffix.lower() in (".ase", ".aseprite"):
        hdr = sprite_header(p)
        if int(hdr["width"]) != cell_size or int(hdr["height"]) != cell_size:
            return [], f"ase_size_mismatch:{hdr['width']}x{hdr['height']}!={cell_size}x{cell_size}"
        if int(hdr["frames"]) < directions:
            return [], f"ase_frames_mismatch:{hdr['frames']}<{directions}"
        rendered = render_frames(str(p), None, 1, directions)
        return [rendered[i + 1][0].convert("RGBA") for i in range(directions)], ""
    sheet = Image.open(p).convert("RGBA")
    exp_w, exp_h = cell_size * directions, cell_size
    if sheet.size != (exp_w, exp_h):
        return [], f"strip_size_mismatch:{sheet.width}x{sheet.height}!={exp_w}x{exp_h}"
    return [sheet.crop((i * cell_size, 0, (i + 1) * cell_size, cell_size)) for i in range(directions)], ""


@mcp.tool()
async def audit_head_strip(
    filename: str,
    cell_size: int = 56,
    directions: int = 8,
    check_grayscale: bool = False,
    check_symmetry: bool = False,
    max_colors: int = 24,
) -> str:
    """Validate an 8-direction head customization strip (448x56 PNG or 8-frame 56x56 .aseprite).

    Checks exact dimensions, strict binary alpha (0/255), 2px border safety margin,
    palette budget, optional pure-grayscale tintability (R==G==B), optional mirror IoU,
    and head-center alignment around (cell_size/2, cell_size/2).
    """
    cells, load_err = _load_head_cells(filename, cell_size, directions)
    if load_err:
        return json.dumps({"valid": False, "issues": [load_err], "metrics": {}})

    issues: list[str] = []
    half_alpha = 0
    edge_bleed_dirs: list[int] = []
    non_gray_pixels = 0
    colors: set[tuple[int, int, int]] = set()
    non_empty_dirs = 0
    max_offset = 0.0
    mid = cell_size * 0.5

    for idx, cell in enumerate(cells):
        px = cell.load()
        sx = sy = cnt = 0
        bleed = False
        for y in range(cell_size):
            for x in range(cell_size):
                r, g, b, a = px[x, y]
                if 0 < a < 255:
                    half_alpha += 1
                if a > 0:
                    cnt += 1
                    sx += x
                    sy += y
                    colors.add((r, g, b))
                    if x < 2 or y < 2 or x >= cell_size - 2 or y >= cell_size - 2:
                        bleed = True
                    if check_grayscale and not (r == g == b):
                        non_gray_pixels += 1
        if bleed:
            edge_bleed_dirs.append(idx)
        if cnt > 0:
            non_empty_dirs += 1
            cx, cy = sx / cnt, sy / cnt
            off = ((cx - mid) ** 2 + (cy - mid) ** 2) ** 0.5
            if off > max_offset:
                max_offset = off

    if half_alpha > 0:
        issues.append(f"half_alpha:{half_alpha}")
    if edge_bleed_dirs:
        issues.append(f"edge_bleed_dirs:{edge_bleed_dirs}")
    if non_empty_dirs == 0:
        issues.append("all_directions_empty")
    if len(colors) > max_colors:
        issues.append(f"palette_bloat:{len(colors)}>{max_colors}")
    if check_grayscale and non_gray_pixels > 0:
        issues.append(f"non_grayscale_pixels:{non_gray_pixels}")
    if max_offset > cell_size * 0.34:
        issues.append(f"centroid_off_center:{max_offset:.1f}")

    sym_scores: dict[str, float] = {}
    if check_symmetry and directions == 8:
        for ia, ib, label in MIRROR_PAIRS_8:
            iou = _iou_flipped(cells[ia], cells[ib])
            sym_scores[label] = iou
            if iou < 0.70:
                issues.append(f"asymmetric_{label}:{iou:.3f}<0.700")

    return json.dumps({
        "valid": len(issues) == 0,
        "issues": issues,
        "metrics": {
            "directions": directions,
            "non_empty_dirs": non_empty_dirs,
            "cell_size": cell_size,
            "unique_colors": len(colors),
            "half_alpha_total": half_alpha,
            "edge_bleed_dirs": edge_bleed_dirs,
            "non_grayscale_pixels": non_gray_pixels,
            "max_centroid_offset_px": round(max_offset, 2),
            "mirror_iou": sym_scores,
        },
    })


@mcp.tool()
async def pack_head_strip_to_aseprite(
    input_png: str,
    output_aseprite: str,
    cell_size: int = 56,
    directions: int = 8,
    layer_name: str = "head_part",
    overwrite: bool = False,
) -> str:
    """Slice an 8-direction horizontal head strip PNG (448x56) into a tagged 8-frame .aseprite file."""
    src = Path(input_png)
    if not src.is_file():
        return json.dumps({"ok": False, "error": f"File not found: {input_png}"})
    sheet = Image.open(src).convert("RGBA")
    exp_w, exp_h = cell_size * directions, cell_size
    if sheet.size != (exp_w, exp_h):
        return json.dumps({"ok": False, "error": f"Expected {exp_w}x{exp_h}, got {sheet.width}x{sheet.height}"})

    labels = list(DIRS_8) if directions == 8 else [f"dir_{i + 1}" for i in range(directions)]
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        paths: list[Path] = []
        for i in range(directions):
            cell = sheet.crop((i * cell_size, 0, (i + 1) * cell_size, cell_size))
            fp = tdir / f"d_{i}.png"
            cell.save(fp, "PNG")
            paths.append(fp)
        tags = [(labels[i], i + 1, i + 1) for i in range(directions)]
        _create_layered_aseprite(
            output_aseprite,
            [(layer_name, paths, 255)],
            cell_size,
            cell_size,
            directions,
            tags,
            None,
            overwrite,
        )
    return json.dumps({
        "ok": True,
        "output": str(Path(output_aseprite)),
        "cell_size": cell_size,
        "directions": directions,
        "tags": labels,
        "layer": layer_name,
    })
