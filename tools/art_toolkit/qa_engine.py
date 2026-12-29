"""Asset QA Engine: orchestrates all art toolkit engines and produces JSON/Markdown reports + visual diffs."""

import json
from pathlib import Path

from . import anatomy_engine, animation_engine, equipment_engine, palette_engine, pixellab_analyzer, png_io


def diff_sprites(path_a: str | Path, path_b: str | Path) -> dict:
    """Compare two sprites pixel-by-pixel for regression reporting."""
    wa, ha, ra = png_io.read_png(path_a)
    wb, hb, rb = png_io.read_png(path_b)
    if (wa, ha) != (wb, hb):
        return {"same_size": False, "size_a": [wa, ha], "size_b": [wb, hb], "changed_px": wa * ha}
    changed = 0
    for i in range(0, len(ra), 4):
        if ra[i : i + 4] != rb[i : i + 4]:
            changed += 1
    bba = png_io.bbox_opaque(wa, ha, ra)
    bbb = png_io.bbox_opaque(wb, hb, rb)
    return {
        "same_size": True,
        "size": [wa, ha],
        "changed_px": changed,
        "changed_pct": round(changed / max(wa * ha, 1) * 100.0, 2),
        "bbox_a": list(bba) if bba else None,
        "bbox_b": list(bbb) if bbb else None,
    }


def run_qa(root: Path, profile: dict) -> dict:
    anatomy = anatomy_engine.audit_anatomy(root, profile)
    equipment = equipment_engine.audit_equipment(root, profile)
    animation = animation_engine.audit_animations(root)
    palette = palette_engine.audit_palettes(root, profile)
    pixellab = pixellab_analyzer.analyze_manifest(root)
    return {
        "project": profile.get("project", "Unknown"),
        "studio": profile.get("studio", "Stray Byte Studios"),
        "anatomy": anatomy,
        "equipment": equipment,
        "animation": animation,
        "palette": palette,
        "pixellab": pixellab,
    }


def write_reports(report: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    jp = out_dir / "qa_report.json"
    mp = out_dir / "qa_report.md"
    jp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    an = report["anatomy"]
    eq = report["equipment"]
    am = report["animation"]
    pa = report["palette"]
    pl = report["pixellab"]

    lines = [
        f"# {report['project']} — Asset QA Report ({report['studio']})",
        "",
        "## Summary",
        f"- **Anatomy bodies audited:** {an['bodies_audited']} ({an['unique_ancestry_bodies']}/{an['total_ancestries']} unique ancestry silhouettes)",
        f"- **Equipment separation:** {eq['weapons_modular_ok']}/{eq['weapons_total']} weapons modular, {eq['held_sprites_ok']} held sheets, {eq['armor_layers_checked']} armor layers, {eq['ear_variant_sheets_ok']} ear sheets",
        f"- **Missing equipment assets:** {len(eq['missing'])}",
        f"- **Animation bodies checked:** {am['bodies_checked']} ({len(am['warnings'])} out-of-bounds warnings)",
        f"- **Objects palette audit:** {pa['objects_audited']} objects ({len(pa['flagged_objects'])} flagged, {pa['objects_over_target_colors']} above target {pa['target_object_colors']} colors)",
        f"- **PixelLab manifest analyzed (read-only):** {pl['total_entries']} entries",
        "",
        "## Ancestry Anatomy Table",
        "| Body | Cell | Avg Height (px) | Dir Drift (px) | Feet Offset Range |",
        "|---|---|---|---|---|",
    ]
    for cid, meta in an["bodies"].items():
        lines.append(f"| `{cid}` | {meta['cell']} | {meta['avg_height_px']} | {meta['height_drift_px']} | {meta['feet_dy_range']} |")

    lines += ["", "## Floor vs Character Luminance Contrast"]
    lines.append(f"- Floors: {pa['floor_luminance']}")
    lines.append(f"- Characters: {pa['character_luminance']}")

    lines += ["", "## Warnings & Findings"]
    for w in an["warnings"] + eq["missing"] + eq["warnings"] + am["warnings"]:
        lines.append(f"- {w}")
    for fl in pa["flagged_objects"]:
        lines.append(f"- object `{fl['name']}`: {', '.join(fl['findings'])}")
    if not (an["warnings"] or eq["missing"] or am["warnings"] or pa["flagged_objects"]):
        lines.append("- None.")

    lines += [
        "",
        "## PixelLab Manifest Snapshot",
        f"- Kinds: `{pl['kinds']}`",
        f"- Frame counts: `{pl['frame_counts']}`",
        f"- Top prompt phrases: `{pl['top_phrases']}`",
    ]
    mp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return jp, mp
