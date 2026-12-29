"""Palette & Pixel Quality Engine: non-destructive pixel art auditing (report-only)."""

from pathlib import Path

from . import png_io


def _luma(r: int, g: int, b: int) -> float:
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def avg_luminance(path: str | Path) -> float:
    w, h, rgba = png_io.read_png(path)
    tot = 0.0
    n = 0
    for i in range(0, len(rgba), 4):
        if rgba[i + 3] > 0:
            tot += _luma(rgba[i], rgba[i + 1], rgba[i + 2])
            n += 1
    return round(tot / max(n, 1), 1)


def inspect_sprite(path: Path, profile: dict, is_object: bool = True) -> dict:
    """Inspect a sprite without modifying it."""
    name = path.stem
    w, h, rgba = png_io.read_png(path)
    half_alpha = 0
    colors = set()
    cyan_px = 0
    opaque_px = 0
    lum_sum = 0.0
    mask = bytearray(w * h)

    for y in range(h):
        row = y * w * 4
        mrow = y * w
        for x in range(w):
            i = row + x * 4
            r, g, b, a = rgba[i], rgba[i + 1], rgba[i + 2], rgba[i + 3]
            if a > 0:
                opaque_px += 1
                mask[mrow + x] = 1
                colors.add((r, g, b))
                lum_sum += _luma(r, g, b)
                if a < 255:
                    half_alpha += 1
                mx = max(r, g, b)
                mn = min(r, g, b)
                if mx > 90 and (mx - mn) > mx * 0.3 and g > r * 1.3 and b > r * 1.3 and abs(g - b) < mx * 0.22:
                    cyan_px += 1

    orphans = 0
    for y in range(h):
        for x in range(w):
            if not mask[y * w + x]:
                continue
            neighbors = 0
            for dy in (-1, 0, 1):
                ny = y + dy
                if ny < 0 or ny >= h:
                    continue
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx = x + dx
                    if 0 <= nx < w and mask[ny * w + nx]:
                        neighbors += 1
            if neighbors == 0:
                orphans += 1

    findings = []
    if half_alpha > 0:
        findings.append(f"half_alpha:{half_alpha}")
    specks_ok = set(profile.get("specks_whitelist", []))
    if is_object and orphans > 0 and name not in specks_ok:
        findings.append(f"orphan_pixels:{orphans}")
    max_col = int(profile.get("max_object_colors", 90))
    if is_object and len(colors) > max_col:
        findings.append(f"high_colors:{len(colors)}")
    mana_ok = set(profile.get("mana_cyan_whitelist", []))
    if is_object and name not in mana_ok and opaque_px > 0 and cyan_px > opaque_px * 0.05:
        findings.append(f"cyan_outside_mana:{cyan_px}")
    tall_min = profile.get("tall_objects", {}).get(name)
    if is_object and tall_min is not None:
        bb = png_io.bbox_opaque(w, h, rgba)
        if bb is None or (bb[3] - bb[1] + 1) < int(tall_min):
            findings.append(f"below_person_scale_min:{tall_min}")

    return {
        "name": name,
        "size": [w, h],
        "opaque_px": opaque_px,
        "colors": len(colors),
        "half_alpha": half_alpha,
        "orphan_pixels": orphans,
        "cyan_px": cyan_px,
        "avg_luma": round(lum_sum / max(opaque_px, 1), 1),
        "findings": findings,
    }


def audit_palettes(root: Path, profile: dict) -> dict:
    objs_dir = root / "assets/objects"
    floors = {}
    for fname in ("tex_floor_trove.png", "tex_floor_sewer.png", "tex_floor_chapel.png"):
        fp = root / "art_src" / fname
        if fp.exists():
            floors[fname] = avg_luminance(fp)

    items = []
    flagged = []
    target_col = int(profile.get("target_object_colors", 36))
    over_target = 0
    for p in sorted(objs_dir.glob("*.png")):
        res = inspect_sprite(p, profile, is_object=True)
        items.append(res)
        if res["colors"] > target_col:
            over_target += 1
        if res["findings"]:
            flagged.append({"name": res["name"], "findings": res["findings"]})

    char_luma = {}
    for cid in ("human", "isok", "goblin", "amurrun", "elfo", "anao", "halfling"):
        cp = root / f"assets/characters/{cid}/skin0.png"
        if cp.exists():
            char_luma[cid] = avg_luminance(cp)

    return {
        "objects_audited": len(items),
        "objects_over_target_colors": over_target,
        "target_object_colors": target_col,
        "flagged_objects": flagged,
        "floor_luminance": floors,
        "character_luminance": char_luma,
    }
