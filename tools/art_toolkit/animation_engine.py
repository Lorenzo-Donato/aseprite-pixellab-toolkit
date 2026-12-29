"""Animation Pipeline Engine: validates animation tags, frame ranges, and centroid continuity."""

import json
from pathlib import Path

from . import png_io


def _centroid(w: int, h: int, rgba: bytes | bytearray) -> tuple[float, float] | None:
    sx = sy = n = 0
    for y in range(h):
        row = y * w * 4
        for x in range(w):
            if rgba[row + x * 4 + 3] > 0:
                sx += x
                sy += y
                n += 1
    if n == 0:
        return None
    return (sx / n, sy / n)


def audit_animations(root: Path) -> dict:
    rig = json.loads((root / "data/rig.json").read_text(encoding="utf-8"))
    summary = {}
    warnings = []
    grip_x = 8800

    for cid in ("human", "human_f", "isok", "isok_f", "goblin", "goblin_f", "amurrun", "amurrun_f", "elfo", "elfo_f", "anao", "anao_f", "halfling", "halfling_f"):
        if cid not in rig["chars"]:
            continue
        spec = rig["chars"][cid]
        while isinstance(spec, str):
            spec = rig["chars"][spec]
        cell = int(spec["cell"])
        skin_p = root / f"assets/characters/{cid}/skin0.png"
        skin_2m_p = root / f"assets/characters/{cid}/skin0_2m.png"
        if not skin_p.exists():
            continue
        w, h, rgba = png_io.read_png(skin_p)
        w2, h2, rgba2 = png_io.read_png(skin_2m_p) if skin_2m_p.exists() else (0, 0, bytearray())
        anims = spec["anims"]
        jumps = []
        missing_frames = []

        for aname, (start, count) in anims.items():
            start_px = int(start) * cell
            end_px = (int(start) + int(count)) * cell
            use_2m = start_px >= grip_x
            sw, sh, sbuf = (w2, h2, rgba2) if use_2m else (w, h, rgba)
            off_col = grip_x if use_2m else 0
            if end_px - off_col > sw:
                missing_frames.append(f"{aname} ({end_px - off_col} > {sw})")
                continue
            prev_c = None
            for f in range(int(count)):
                sub = png_io.crop(sw, sh, sbuf, (int(start) + f) * cell - off_col, 0, cell, cell)
                c = _centroid(cell, cell, sub)
                if prev_c is not None and c is not None:
                    delta = ((c[0] - prev_c[0]) ** 2 + (c[1] - prev_c[1]) ** 2) ** 0.5
                    if delta > 14.0 and aname not in ("roll", "death"):
                        jumps.append({"anim": aname, "frame": f, "delta_px": round(delta, 1)})
                prev_c = c

        summary[cid] = {
            "tags_count": len(anims),
            "missing_ranges": missing_frames,
            "large_centroid_jumps": jumps,
        }
        for mf in missing_frames:
            warnings.append(f"{cid}: frame out of bounds {mf}")

    return {
        "bodies_checked": len(summary),
        "bodies": summary,
        "warnings": warnings,
    }
