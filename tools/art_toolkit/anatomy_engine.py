"""Sprite Anatomy Engine: validates proportions, feet anchors, 8-dir mirror symmetry, and ancestry silhouettes."""
from __future__ import annotations

import json
from pathlib import Path

from . import png_io, proportions

_MIRROR_PAIRS_8 = ((2, 6, "E_W"), (1, 7, "SE_SW"), (3, 5, "NE_NW"))


def _opaque_area(w: int, h: int, rgba: bytes | bytearray) -> int:
    return sum(1 for i in range(3, len(rgba), 4) if rgba[i] > 0)


def _flipped_iou(cell: int, rgba_a: bytes | bytearray, rgba_b: bytes | bytearray) -> float:
    bba = png_io.bbox_opaque(cell, cell, rgba_a)
    bbb = png_io.bbox_opaque(cell, cell, rgba_b)
    if bba is None or bbb is None:
        return 0.0
    aw, ah = bba[2] - bba[0] + 1, bba[3] - bba[1] + 1
    bw, bh = bbb[2] - bbb[0] + 1, bbb[3] - bbb[1] + 1
    tw, th = max(aw, bw), max(ah, bh)
    pa = set()
    pb = set()
    ox_a, oy_a = (tw - aw) // 2, th - ah
    ox_b, oy_b = (tw - bw) // 2, th - bh
    for y in range(bba[1], bba[3] + 1):
        for x in range(bba[0], bba[2] + 1):
            if rgba_a[(y * cell + x) * 4 + 3] > 0:
                pa.add((ox_a + (x - bba[0]), oy_a + (y - bba[1])))
    for y in range(bbb[1], bbb[3] + 1):
        for x in range(bbb[0], bbb[2] + 1):
            if rgba_b[(y * cell + x) * 4 + 3] > 0:
                fx = bw - 1 - (x - bbb[0])
                pb.add((ox_b + fx, oy_b + (y - bbb[1])))
    union = len(pa | pb)
    return round(len(pa & pb) / union, 4) if union else 0.0


def audit_anatomy(root: Path, profile: dict) -> dict:
    rig = json.loads((root / "data/rig.json").read_text(encoding="utf-8"))
    chars_dir = root / "assets/characters"
    max_drift = int(profile.get("max_height_drift_px", 4))
    dir_names = profile.get("direction_names", [str(i) for i in range(8)])

    bodies = {}
    warnings = []
    for cid in ("human", "human_f", "isok", "isok_f", "goblin", "goblin_f", "amurrun", "amurrun_f", "elfo", "elfo_f", "anao", "anao_f", "halfling", "halfling_f"):
        skin_path = chars_dir / cid / "skin0.png"
        if not skin_path.exists() or cid not in rig["chars"]:
            warnings.append(f"missing body or rig entry: {cid}")
            continue
        spec = rig["chars"][cid]
        while isinstance(spec, str):
            spec = rig["chars"][spec]
        cell = int(spec["cell"])
        fy = int(spec["fy"])
        idle_col = int(spec["anims"]["idle"][0])
        w, h, rgba = png_io.read_png(skin_path)
        per_dir = {}
        frames_by_dir = {}
        heights = []
        feet_offsets = []
        areas = []
        for d in range(min(8, h // cell)):
            frame = png_io.crop(w, h, rgba, idle_col * cell, d * cell, cell, cell)
            frames_by_dir[d] = frame
            bb = png_io.bbox_opaque(cell, cell, frame)
            if bb is None:
                warnings.append(f"{cid}: empty idle frame in dir {dir_names[d]}")
                continue
            bx0, by0, bx1, by1 = bb
            fh = by1 - by0 + 1
            fw = bx1 - bx0 + 1
            feet_dy = by1 - fy
            area = _opaque_area(cell, cell, frame)
            heights.append(fh)
            feet_offsets.append(feet_dy)
            areas.append(area)
            per_dir[dir_names[d]] = {"w": fw, "h": fh, "bbox": [bx0, by0, bx1, by1], "feet_dy": feet_dy, "area": area}
        drift = (max(heights) - min(heights)) if heights else 0
        if drift > max_drift:
            warnings.append(f"{cid}: directional idle height drift {drift}px (limit {max_drift}px)")
        max_area = max(areas) if areas else 0
        min_area = min(areas) if areas else 0
        mass_var_pct = round((max_area - min_area) / max_area * 100.0, 2) if max_area else 0.0

        mirror_pairs = []
        for ia, ib, pname in _MIRROR_PAIRS_8:
            if ia in frames_by_dir and ib in frames_by_dir:
                da = per_dir.get(dir_names[ia])
                db = per_dir.get(dir_names[ib])
                if da and db:
                    mirror_pairs.append({
                        "pair": pname,
                        "width_delta_px": abs(da["w"] - db["w"]),
                        "height_delta_px": abs(da["h"] - db["h"]),
                        "area_delta_pct": round(abs(da["area"] - db["area"]) / max(da["area"], db["area"], 1) * 100.0, 2),
                        "flipped_iou": _flipped_iou(cell, frames_by_dir[ia], frames_by_dir[ib]),
                    })

        prop_bands = {}
        for d_idx, key in ((0, "S"), (2, "E"), (4, "N")):
            if d_idx in frames_by_dir:
                prop_bands[key] = proportions.measure_frame_anatomy(cell, cell, frames_by_dir[d_idx], fy)

        bodies[cid] = {
            "cell": cell,
            "avg_height_px": round(sum(heights) / len(heights), 1) if heights else 0.0,
            "height_drift_px": drift,
            "feet_dy_range": [min(feet_offsets), max(feet_offsets)] if feet_offsets else [0, 0],
            "mass_variance_pct": mass_var_pct,
            "mirror_pairs": mirror_pairs,
            "proportion_bands": prop_bands,
            "directions": per_dir,
        }

    ancestries = {}
    unique_count = 0
    for sp_id, meta in profile.get("ancestries", {}).items():
        if meta.get("unique_body"):
            unique_count += 1
        ancestries[sp_id] = {
            "body": meta.get("body"),
            "unique_body": bool(meta.get("unique_body")),
            "default_height": int(meta.get("default_height", 0)),
            "default_build": int(meta.get("default_build", 0)),
            "ears": meta.get("ears"),
            "tail": bool(meta.get("tail")),
            "silhouette": meta.get("silhouette", ""),
        }

    return {
        "bodies_audited": len(bodies),
        "unique_ancestry_bodies": unique_count,
        "total_ancestries": len(ancestries),
        "bodies": bodies,
        "ancestries": ancestries,
        "warnings": warnings,
    }
