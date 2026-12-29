"""Sprite Anatomy Engine: validates proportions, feet anchors, directional drift, and ancestry silhouettes."""

import json
from pathlib import Path

from . import png_io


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
        heights = []
        feet_offsets = []
        for d in range(min(8, h // cell)):
            frame = png_io.crop(w, h, rgba, idle_col * cell, d * cell, cell, cell)
            bb = png_io.bbox_opaque(cell, cell, frame)
            if bb is None:
                warnings.append(f"{cid}: empty idle frame in dir {dir_names[d]}")
                continue
            bx0, by0, bx1, by1 = bb
            fh = by1 - by0 + 1
            fw = bx1 - bx0 + 1
            feet_dy = by1 - fy
            heights.append(fh)
            feet_offsets.append(feet_dy)
            per_dir[dir_names[d]] = {"w": fw, "h": fh, "bbox": [bx0, by0, bx1, by1], "feet_dy": feet_dy}
        drift = (max(heights) - min(heights)) if heights else 0
        if drift > max_drift:
            warnings.append(f"{cid}: directional idle height drift {drift}px (limit {max_drift}px)")
        bodies[cid] = {
            "cell": cell,
            "avg_height_px": round(sum(heights) / len(heights), 1) if heights else 0.0,
            "height_drift_px": drift,
            "feet_dy_range": [min(feet_offsets), max(feet_offsets)] if feet_offsets else [0, 0],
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
