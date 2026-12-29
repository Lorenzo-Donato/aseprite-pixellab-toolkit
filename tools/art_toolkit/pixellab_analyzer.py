"""PixelLab Observation & Pattern Analyzer (strictly read-only over local manifest.jsonl)."""

import collections
import json
from pathlib import Path

KEY_PHRASES = [
    "empty hands",
    "empty fists",
    "empty relaxed hands",
    "no weapon",
    "no helmet",
    "no cape",
    "no text",
    "no ground",
    "lying perfectly horizontal",
    "handle on the left, pointing to the right",
    "muted dark fantasy",
    "top-down three-quarter",
    "single isolated",
    "dark-steel",
    "aged bronze",
]


def analyze_manifest(root: Path) -> dict:
    manifest = root / "art_src/manifest.jsonl"
    if not manifest.exists():
        return {"total_entries": 0, "kinds": {}, "sizes": {}, "frame_counts": {}, "top_phrases": {}}

    kinds = collections.Counter()
    sizes = collections.Counter()
    frames = collections.Counter()
    phrases = collections.Counter()
    states_with_src = 0
    total = 0

    for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        total += 1
        kind = str(d.get("kind", "unknown"))
        kinds[kind] += 1
        if "size" in d and isinstance(d["size"], list) and len(d["size"]) == 2:
            sizes[f"{d['size'][0]}x{d['size'][1]}"] += 1
        if "frames" in d:
            frames[str(d["frames"])] += 1
        if kind == "character_state" and d.get("src"):
            states_with_src += 1
        prompt = str(d.get("prompt", "")).lower()
        for ph in KEY_PHRASES:
            if ph in prompt:
                phrases[ph] += 1

    return {
        "total_entries": total,
        "kinds": dict(kinds.most_common()),
        "character_states_chained_from_anchor": states_with_src,
        "top_sizes": dict(sizes.most_common(12)),
        "frame_counts": dict(frames.most_common()),
        "top_phrases": dict(phrases.most_common()),
    }
