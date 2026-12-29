"""Deterministic, idempotent sprite refinements for Alikhann (Stray Byte Studios).

Commands:
  python -m tools.art_toolkit.refine_sprites isok-f    # Normalize isok_f N/SW overshoot (drift 4px -> 3px, feet_dy <= 3)
  python -m tools.art_toolkit.refine_sprites chapel    # Darken Chapel floor (luma ~85.7 -> ~61) for character contrast
  python -m tools.art_toolkit.refine_sprites bodies    # Generate bespoke elfo, anao, halfling body sheets (skin0..3)
  python -m tools.art_toolkit.refine_sprites all       # Run all three refinements
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
CHARS = ROOT / "assets/characters"
CELL = 80
COLS = 110
INK = (22, 16, 22, 255)


def _luma_rgb(arr: np.ndarray) -> float:
    rgb = arr[..., :3].astype(float)
    if arr.shape[-1] == 4:
        m = arr[..., 3] > 0
        rgb = rgb[m]
    else:
        rgb = rgb.reshape(-1, 3)
    if len(rgb) == 0:
        return 0.0
    return float((0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]).mean())


def _is_skin(a: np.ndarray) -> np.ndarray:
    r, g, b = (a[..., i].astype(int) for i in range(3))
    return (a[..., 3] > 0) & (r > g + 14) & (g >= b - 6) & (r > 46) & (r - b > 22)


def _is_outline(a: np.ndarray) -> np.ndarray:
    return (a[..., 3] > 0) & (a[..., :3].max(-1) < 48)


def _is_blue_trim(a: np.ndarray) -> np.ndarray:
    r, g, b = (a[..., i].astype(int) for i in range(3))
    return (a[..., 3] > 0) & (b > r + 18)


def _anim_map() -> dict[str, tuple[int, int]]:
    rig = json.loads((ROOT / "data/rig.json").read_text(encoding="utf-8"))
    spec = rig["chars"]["human"]
    return {k: (int(v[0]), int(v[1])) for k, v in spec["anims"].items()}


def _non_rigid_cols(anims: dict[str, tuple[int, int]]) -> set[int]:
    out: set[int] = set()
    for name, (start, count) in anims.items():
        if name in ("roll", "death"):
            continue
        if start >= COLS:
            continue
        out.update(range(start, min(start + count, COLS)))
    return out


def refine_isok_f() -> dict:
    """Trim 1px ear-tip overshoot in N (d=4, y=12) and 1px foot overshoot in SW (d=7, y=68)."""
    summary = {"files": [], "n_cols_trimmed": 0, "sw_cols_trimmed": 0}
    target_dir = CHARS / "isok_f"
    for p in sorted(target_dir.glob("skin*.png")):
        if p.stem.endswith("_2m"):
            continue
        im = Image.open(p).convert("RGBA")
        a = np.array(im)
        n_cols = a.shape[1] // CELL
        n_cnt = 0
        sw_cnt = 0

        # N (d=4): flatten 2px-tall ear tip (y=12) into 1px crisp outline on y=13
        y_n = 4 * CELL
        for c in range(n_cols):
            cell = a[y_n : y_n + CELL, c * CELL : (c + 1) * CELL]
            top_xs = np.nonzero(cell[12, :, 3] > 0)[0]
            if len(top_xs) > 0:
                for x in top_xs:
                    cell[13, x] = cell[12, x]
                    cell[12, x] = (0, 0, 0, 0)
                n_cnt += 1

        # SW (d=7): raise lone bottom foot pixels (y=68) up to y=67 cleanly
        y_sw = 7 * CELL
        for c in range(n_cols):
            cell = a[y_sw : y_sw + CELL, c * CELL : (c + 1) * CELL]
            bot_xs = np.nonzero(cell[68, :, 3] > 0)[0]
            if len(bot_xs) > 0:
                for x in bot_xs:
                    if cell[67, x, 3] == 0:
                        cell[67, x] = cell[68, x]
                    else:
                        # Preserve clean bottom outline if existing pixel is inner foot highlight
                        lum = int(cell[67, x, :3].sum())
                        if lum > 260:
                            cell[67, x] = INK
                    cell[68, x] = (0, 0, 0, 0)
                sw_cnt += 1

        Image.fromarray(a).save(p)
        summary["files"].append(p.name)
        if p.name == "skin0.png":
            summary["n_cols_trimmed"] = n_cnt
            summary["sw_cols_trimmed"] = sw_cnt
    return summary


def refine_chapel_floor() -> dict:
    """Darken Chapel floor from ~85.7 luma to ~61 luma, preserving cool slate mood and warm inlay."""
    src_p = ROOT / "art_src/tex_floor_chapel.png"
    dst_p = ROOT / "assets/tiles/floor_chapel.png"

    a = np.array(Image.open(src_p).convert("RGBA"))
    before = _luma_rgb(a)

    # Idempotency guard: if already in target range (56..66), do not darken again
    if 56.0 <= before <= 66.0:
        return {"skipped": True, "before_luma": round(before, 2), "after_luma": round(before, 2)}

    out = a.copy()
    rgb = a[..., :3].astype(float)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # Keep warm gold mosaic accents slightly brighter for visual landmarks
    inlay = (r > b + 12) & (r > 90)
    scale = np.where(inlay, 0.80, 0.70)[..., None]
    dark = np.clip(np.round(rgb * scale), 0, 255).astype(np.uint8)
    # Slight cool slate push on non-inlay stone for flooded chapel mood
    dark[..., 2] = np.where(inlay, dark[..., 2], np.clip(dark[..., 2].astype(int) + 2, 0, 255).astype(np.uint8))
    out[..., :3] = dark
    out[..., 3] = 255

    after = _luma_rgb(out)
    Image.fromarray(out).save(src_p)
    Image.fromarray(out[..., :3]).save(dst_p)
    return {
        "skipped": False,
        "before_luma": round(before, 2),
        "after_luma": round(after, 2),
        "unique_colors": int(len(np.unique(out[..., :3].reshape(-1, 3), axis=0))),
    }


def _recolor_cloth_and_skin(
    a: np.ndarray,
    cloth_ramp: list[tuple[int, int, int]],
    trim_color: tuple[int, int, int],
    skin_mul: tuple[float, float, float],
) -> np.ndarray:
    """Recolor human undergarment cloth, blue trim, and subtle skin tone nuance."""
    o = a.copy()
    on = o[..., 3] > 0
    outline = _is_outline(o)
    skin = _is_skin(o)
    blue = _is_blue_trim(o)
    cloth = on & ~outline & ~skin & ~blue

    # Skin nuance (keeps binary alpha and outline untouched)
    if skin.any():
        s_rgb = o[skin, :3].astype(float) * np.array(skin_mul)
        o[skin, :3] = np.clip(np.round(s_rgb), 0, 255).astype(np.uint8)

    # Undergarment cloth mapped across 3 luminance tones
    if cloth.any():
        lum = o[cloth, :3].astype(float) @ [0.2126, 0.7152, 0.0722]
        idx = np.where(lum < 66, 0, np.where(lum < 90, 1, 2))
        o[cloth, :3] = np.array(cloth_ramp, np.uint8)[idx]

    # Blue trim replaced with ancestry accent color
    if blue.any():
        lum = o[blue, :3].astype(float) @ [0.2126, 0.7152, 0.0722]
        shade = np.clip(lum / max(float(lum.mean()), 1.0), 0.75, 1.25)[..., None]
        o[blue, :3] = np.clip(np.round(np.array(trim_color) * shade), 0, 255).astype(np.uint8)
    return o


def _torso_run(row_on: np.ndarray, center: int = 40) -> tuple[int, int] | None:
    """Return [left, right] inclusive span of the contiguous run covering center (or nearest)."""
    if not row_on.any():
        return None
    if row_on[center]:
        l = r = center
    else:
        xs = np.nonzero(row_on)[0]
        mid = xs[np.argmin(np.abs(xs - center))]
        if abs(int(mid) - center) > 4:
            return None
        l = r = int(mid)
    while l > 0 and row_on[l - 1]:
        l -= 1
    while r < len(row_on) - 1 and row_on[r + 1]:
        r += 1
    return (l, r)


def _shape_elfo_cell(cell: np.ndarray) -> np.ndarray:
    """Taper waist/midriff flanks (y=39..43) subtly inward while preserving outline."""
    o = cell.copy()
    on = o[..., 3] > 0
    for y in range(39, 44):
        span = _torso_run(on[y])
        if span is None:
            continue
        l, r = span
        # Only taper wide central torso spans (leaves arms and side profile clean)
        if r - l + 1 >= 10:
            if not on[y, l - 1] and not on[y, r + 1]:
                o[y, l] = (0, 0, 0, 0)
                o[y, l + 1] = INK
                o[y, r] = (0, 0, 0, 0)
                o[y, r - 1] = INK
    return o


def _shape_anao_cell(cell: np.ndarray) -> np.ndarray:
    """Broaden dwarven torso/shoulder silhouette (+1px each side on y=33..45) cleanly."""
    o = cell.copy()
    on = o[..., 3] > 0
    for y in range(33, 46):
        span = _torso_run(on[y])
        if span is None:
            continue
        l, r = span
        if r - l + 1 < 8 or l <= 2 or r >= CELL - 3:
            continue
        # Only widen outward where empty neighbor exists (keeps arm separation crisp)
        if not on[y, l - 1] and not on[y, l - 2]:
            inner = o[y, l + 1] if o[y, l + 1, 3] > 0 else o[y, l]
            o[y, l] = inner
            o[y, l - 1] = INK
        if not on[y, r + 1] and not on[y, r + 2]:
            inner = o[y, r - 1] if o[y, r - 1, 3] > 0 else o[y, r]
            o[y, r] = inner
            o[y, r + 1] = INK
    return o


def _shape_halfling_cell(cell: np.ndarray) -> np.ndarray:
    """Give halflings subtle nimble shoulders (y=34..36) and warm barefoot tufted feet (y>=61)."""
    o = cell.copy()
    on = o[..., 3] > 0
    # Soften extreme shoulder tips when torso is wide
    for y in (34, 35):
        span = _torso_run(on[y])
        if span is not None and span[1] - span[0] + 1 >= 12:
            l, r = span
            if not on[y - 1, l]:
                o[y, l] = (0, 0, 0, 0)
                o[y, l + 1] = INK
            if not on[y - 1, r]:
                o[y, r] = (0, 0, 0, 0)
                o[y, r - 1] = INK
    # Characteristic warm barefoot sole shading on lower foot pixels
    outline = _is_outline(o)
    foot_band = np.zeros_like(on)
    foot_band[61:69, :] = True
    feet_inner = on & ~outline & foot_band
    if feet_inner.any():
        # Subtle warm-tan / russet top-of-foot hair tuft accent on upper foot row pixels
        f_rgb = o[feet_inner, :3].astype(float) * np.array([1.03, 0.90, 0.78])
        o[feet_inner, :3] = np.clip(np.round(f_rgb), 0, 255).astype(np.uint8)
    return o


def _clean_orphans_cell(cell: np.ndarray) -> np.ndarray:
    """Ensure strictly binary alpha and remove any accidental isolated 1px debris."""
    o = cell.copy()
    o[..., 3] = np.where(o[..., 3] > 127, 255, 0)
    o[o[..., 3] == 0] = 0
    on = o[..., 3] > 0
    if not on.any():
        return o
    lab, n = ndimage.label(on, np.ones((3, 3)))
    if n > 1:
        sizes = ndimage.sum(on, lab, range(1, n + 1))
        for i, sz in enumerate(sizes):
            if sz == 1:
                o[lab == i + 1] = 0
    return o


SPECS = {
    "elfo": {
        "cloth_ramp": [(44, 58, 48), (62, 82, 66), (86, 108, 86)],  # forest sage
        "trim_color": (168, 138, 80),                              # tarnished gold
        "skin_mul": (1.02, 1.01, 1.05),                            # cool luminous
        "shape_fn": _shape_elfo_cell,
    },
    "anao": {
        "cloth_ramp": [(52, 38, 32), (76, 56, 44), (102, 76, 58)],  # umber forge-leather
        "trim_color": (156, 112, 64),                               # hammered bronze
        "skin_mul": (1.05, 0.96, 0.92),                             # warm ruddy
        "shape_fn": _shape_anao_cell,
    },
    "halfling": {
        "cloth_ramp": [(58, 52, 36), (86, 76, 52), (114, 102, 72)],  # rustic moss-ochre
        "trim_color": (176, 160, 126),                               # hemp cream
        "skin_mul": (1.03, 0.99, 0.95),                              # sun-kissed pastoral
        "shape_fn": _shape_halfling_cell,
    },
}


def generate_bespoke_bodies() -> dict:
    """Create bespoke skin0..3.png sheets for elfo, anao, halfling (m and f)."""
    anims = _anim_map()
    active_cols = _non_rigid_cols(anims)
    created = []
    for sp, cfg in SPECS.items():
        for sex in ("", "_f"):
            src_dir = CHARS / f"human{sex}"
            dst_dir = CHARS / f"{sp}{sex}"
            dst_dir.mkdir(parents=True, exist_ok=True)
            for idx in range(4):
                src_p = src_dir / f"skin{idx}.png"
                dst_p = dst_dir / f"skin{idx}.png"
                if not src_p.exists():
                    continue
                base = np.array(Image.open(src_p).convert("RGBA"))
                out = _recolor_cloth_and_skin(base, cfg["cloth_ramp"], cfg["trim_color"], cfg["skin_mul"])
                n_cols = out.shape[1] // CELL
                for d in range(8):
                    for c in range(n_cols):
                        if c not in active_cols:
                            continue
                        box = np.s_[d * CELL : (d + 1) * CELL, c * CELL : (c + 1) * CELL]
                        shaped = cfg["shape_fn"](out[box])
                        out[box] = _clean_orphans_cell(shaped)
                Image.fromarray(out).save(dst_p)
                created.append(f"{sp}{sex}/skin{idx}.png")
    return {"created_count": len(created), "files": created}


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    cmd = args[0] if args else "all"
    res = {}
    if cmd in ("isok-f", "all"):
        res["isok_f"] = refine_isok_f()
    if cmd in ("chapel", "all"):
        res["chapel"] = refine_chapel_floor()
    if cmd in ("bodies", "all"):
        res["bodies"] = generate_bespoke_bodies()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
