"""CLI entry point for the Stray Byte Studios Art Toolkit."""

import json
import sys
from pathlib import Path

from . import (
    anatomy_engine,
    animation_engine,
    aseprite_cli,
    equipment_engine,
    palette_engine,
    pixellab_analyzer,
    preview_lab,
    qa_engine,
)


def archery_qa(root: Path) -> dict:
    """Validate archery sheets across all species, 8 directions, 12 poses, binary alpha, and archery.json sync."""
    from . import png_io
    actors = json.loads((root / "data/actors.json").read_text(encoding="utf-8"))
    arch = json.loads((root / "data/archery.json").read_text(encoding="utf-8"))
    sockets = arch["sockets"]
    missing: list[str] = []
    warnings: list[str] = []
    checked = 0
    species_ok = 0

    for sp_id, sp in actors["species"].items():
        base_char = str(sp["char"])
        ok_sp = True
        for sex in ("", "_f"):
            rel = f"assets/archery/{base_char}{sex}/skin0.png"
            p = root / rel
            if not p.exists():
                missing.append(rel)
                ok_sp = False
        if ok_sp:
            species_ok += 1

    for src in sorted((root / "assets/characters").glob("*/*_2m.png")):
        rel = f"{src.parent.name}/{src.name.replace('_2m.png', '.png')}"
        ap = root / "assets/archery" / rel
        if not ap.exists():
            missing.append(f"assets/archery/{rel}")
            continue
        w, h, rgba = png_io.read_png(ap)
        if (w, h) != (960, 640):
            warnings.append(f"{rel}: expected 960x640, got {w}x{h}")
        half_alpha = sum(1 for i in range(3, len(rgba), 4) if 0 < rgba[i] < 255)
        if half_alpha:
            warnings.append(f"{rel}: {half_alpha} semi-transparent pixels")
        checked += 1

    if len(sockets) != 8 or any(len(row) != 12 for row in sockets):
        warnings.append("data/archery.json sockets must be 8x12")

    return {
        "species_covered": species_ok,
        "species_total": len(actors["species"]),
        "layers_checked": checked,
        "socket_dirs": len(sockets),
        "socket_frames": len(sockets[0]) if sockets else 0,
        "missing": missing,
        "warnings": warnings,
    }


def load_profile(profile_name: str = "alikhann") -> dict:
    p = Path(__file__).parent / "profiles" / f"{profile_name}.json"
    return json.loads(p.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    cmd = args[0] if args else "report"
    root = Path(__file__).resolve().parent.parent.parent
    profile = load_profile("alikhann")
    out_dir = root / "docs/art_reports"

    if cmd == "archery":
        from .archery import bake
        print(f"{bake(root)} archery sheets")
    elif cmd == "roll-specks":
        from .roll_specks import clean
        print(f"{clean(root)} pixels moved")
    elif cmd == "throw":
        from .archery import bake
        from .companion_outfit import RELEASE, THROW, THROW_MS
        print(f"{bake(root, THROW, 'throw', {'release': RELEASE, 'ms': THROW_MS})} throw sheets")
    elif cmd == "archery-aseprite":
        from .archery import aseprite_preview
        dest = Path(args[1]) if len(args) > 1 else root / "builds/arco/arquearia.aseprite"
        aseprite_preview(root, dest)
        print(dest)
    elif cmd == "archery-qa":
        print(json.dumps(archery_qa(root), ensure_ascii=False, indent=2))
    elif cmd == "combat-frames":
        aseprite_cli.combat_frames(root)
    elif cmd == "companion-outfit":
        from .companion_outfit import build_all
        print(json.dumps(build_all(root), ensure_ascii=False, indent=2))
    elif cmd in ("cat-template", "cat-export", "inn-portraits"):
        import subprocess
        exe = aseprite_cli.find_aseprite()
        if not exe:
            raise RuntimeError("Aseprite ausente")
        if cmd == "cat-template" and (root / "art_src/aseprite/cat_folk.aseprite").exists() and "--force" not in args:
            raise FileExistsError("Use cat-export para preservar retoques ou cat-template --force para recriar.")
        lua = "cat_folk.lua" if cmd == "cat-template" else "cat_export.lua"
        if cmd == "inn-portraits":
            if (root / "art_src/aseprite/rostos_trov.aseprite").exists() and "--force" not in args:
                raise FileExistsError("Use inn-portraits --force para recriar a partir dos sprites.")
            lua = "inn_portraits.lua"
        subprocess.run([exe, "-b", "--script-param", "root=" + root.as_posix(),
                        "--script", str(Path(__file__).with_name(lua))], check=True)
    elif cmd == "isok-helm":
        from .isok_helm import build_isok_helm
        print(json.dumps(build_isok_helm(root), ensure_ascii=False, indent=2))
    elif cmd == "aseprite-inspect" and len(args) >= 2:
        print(json.dumps(aseprite_cli.inspect_file(Path(args[1])), ensure_ascii=False, indent=2))
    elif cmd == "aseprite-export" and len(args) >= 3:
        print(json.dumps(aseprite_cli.export_spritesheet(Path(args[1]), Path(args[2])), ensure_ascii=False, indent=2))
    elif cmd == "aseprite-template" and len(args) >= 3:
        print(json.dumps(aseprite_cli.create_template(Path(args[2]), kind=args[1]), ensure_ascii=False, indent=2))
    elif cmd == "anatomy-template" and len(args) >= 2:
        arch = args[2] if len(args) >= 3 else "average_adult"
        skin = args[3] if len(args) >= 4 else "mst_05"
        print(json.dumps(aseprite_cli.create_anatomy_template(Path(args[1]), archetype=arch, skin_ramp=skin), ensure_ascii=False, indent=2))
    elif cmd == "fetch-refs":
        from . import reference_library
        cap = int(args[1]) if len(args) >= 2 else None
        print(json.dumps(reference_library.fetch_references(root, per_category_cap=cap), ensure_ascii=False, indent=2))
    elif cmd == "fetch-fechtbuch":
        from . import reference_library
        cat = reference_library.fetch_fechtbuch(root)
        print(json.dumps({"total_plates": cat["total_plates"], "category_counts": cat["category_counts"]}, ensure_ascii=False, indent=2))
    elif cmd == "fetch-martial-refs":
        from . import reference_library
        cat = reference_library.fetch_martial_refs(root, per_category_cap=6)
        print(json.dumps({"total_plates": cat["total_plates"], "category_counts": cat["category_counts"]}, ensure_ascii=False, indent=2))
    elif cmd == "fetch-dwarf-refs":
        from . import reference_library
        cat = reference_library.fetch_dwarf_refs(root, per_category_cap=6)
        print(json.dumps({"total_plates": cat["total_plates"], "category_counts": cat["category_counts"]}, ensure_ascii=False, indent=2))
    elif cmd == "dwarf-craft-qa":
        from . import dwarf_craft_engine
        rep = dwarf_craft_engine.run_dwarf_overhaul(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "beards": rep["counts"]["beards"],
            "faces": rep["counts"]["faces"],
            "archetypes": rep["counts"]["archetypes"],
            "mcp_ok": rep["mcp_ok"],
            "body_scores": rep["body_scores"],
            "measured_shoulders_px": rep["measured_shoulders_px"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "blood-qa":
        from . import blood_engine
        rep = blood_engine.run_blood_engine(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "counts": rep["counts"],
            "mcp_ok": rep["mcp_ok"],
            "audits_total": rep["audits_total"],
            "audits_failed": len(rep["audits_failed"]),
            "actor_blood_colors": rep["actor_blood_colors"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "blood-export" and len(args) >= 2:
        from . import blood_engine
        print(json.dumps(blood_engine.export_blood_pack_to_fx(root, Path(args[1])), ensure_ascii=False, indent=2))
    elif cmd == "hair-qa":
        from . import hair_engine
        rep = hair_engine.run_hair_overhaul(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "counts": rep["counts"],
            "averages": rep["averages"],
            "mcp_ok": rep["mcp_ok"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "hair-export" and len(args) >= 2:
        from . import hair_engine
        print(json.dumps(hair_engine.export_hair_overhaul(root, Path(args[1])), ensure_ascii=False, indent=2))
    elif cmd == "fetch-cavalry-refs":
        from . import reference_library
        cat = reference_library.fetch_cavalry_refs(root, per_category_cap=6)
        print(json.dumps({"total_plates": cat["total_plates"], "category_counts": cat["category_counts"]}, ensure_ascii=False, indent=2))
    elif cmd == "cavalry-qa":
        from . import cavalry_engine
        rep = cavalry_engine.run_cavalry_qa(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "counts": rep["counts"],
            "mcp_ok": rep["mcp_ok"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "cavalry-export" and len(args) >= 2:
        from . import cavalry_engine
        print(json.dumps(cavalry_engine.export_cavalry_pack(root, Path(args[1])), ensure_ascii=False, indent=2))
    elif cmd == "weather-qa":
        from . import weather_engine
        rep = weather_engine.run_weather_engine(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "counts": rep["counts"],
            "mcp_ok": rep["mcp_ok"],
            "audits_total": rep["audits_total"],
            "audits_failed": len(rep["audits_failed"]),
            "weather_json_issues": rep["weather_json_issues"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "weather-export":
        from . import weather_engine
        dest = Path(args[1]) if len(args) >= 2 else None
        print(json.dumps(weather_engine.export_weather_pack(root, dest), ensure_ascii=False, indent=2))
    elif cmd == "environment-qa":
        from . import environment_engine
        rep = environment_engine.run_environment_engine(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "counts": rep["counts"],
            "mcp_ok": rep["mcp_ok"],
            "audits_total": rep["audits_total"],
            "audits_failed": len(rep["audits_failed"]),
            "json_issues": rep["json_issues"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "environment-export":
        from . import environment_engine
        print(json.dumps(environment_engine.export_environment_pack(root), ensure_ascii=False, indent=2))
    elif cmd == "nitpick-qa":
        from . import nitpick_refinement_engine
        rep = nitpick_refinement_engine.run_nitpick_refinement(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "ok": rep["ok"],
            "landmarks": rep["landmarks_count"],
            "refined": rep["refined_count"],
            "avg_before": rep["avg_before_score"],
            "avg_after": rep["avg_after_score"],
            "avg_delta": rep["avg_delta"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "nitpick-export":
        from . import nitpick_refinement_engine
        print(json.dumps(nitpick_refinement_engine.export_nitpick_pack(root), ensure_ascii=False, indent=2))
    elif cmd == "cutscene-qa":
        from . import cutscene_pose_engine
        rep = cutscene_pose_engine.run_cutscene_pose_engine(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "ok": rep["ok"],
            "counts": rep["counts"],
            "avg_pose_silhouette_score": rep["avg_pose_silhouette_score"],
            "poses_all_valid": rep["poses_all_valid"],
            "sequence_score": rep["sequence_qa"].get("sequence_score", 0.0),
            "sequence_valid": rep["sequence_qa"].get("valid", False),
            "live_cine_ok": rep["live_cine_ok"],
            "scripts_issues": len(rep["scripts_qa"].get("issues", [])),
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "fetch-dragon-refs":
        from . import reference_library
        cap = int(args[1]) if len(args) >= 2 else 10
        cat = reference_library.fetch_dragon_refs(root, per_category_cap=cap)
        print(json.dumps({"total_plates": cat["total_plates"], "category_counts": cat["category_counts"]}, ensure_ascii=False, indent=2))
    elif cmd == "dragon-qa":
        from . import dragon_engine
        rep = dragon_engine.run_dragon_engine(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "ok": rep["ok"],
            "counts": rep["counts"],
            "avg_dragon_score": rep["avg_dragon_score"],
            "archetypes_all_valid": rep["archetypes_all_valid"],
            "references": rep["references"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "fencing-qa":
        from . import fencing_engine
        rep = fencing_engine.run_fencing_qa(root, out_dir=out_dir)
        print(json.dumps({
            "status": rep["status"],
            "guards": rep["guards_count"],
            "archetypes": rep["archetypes_count"],
            "distinctness": rep["distinctness"],
            "kinetic_issues": len(rep["kinetic_issues"]),
            "arc_issues": len(rep["arc_issues"]),
            "weight_inversions": len(rep["weight_tempo"]["inversions"]),
            "held_flagged": len(rep["held_sprite_parity"]["flagged"]),
            "smears_invalid": rep["smears_invalid"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "animatic-qa":
        from . import animatic_engine
        run_bl = "--skip-blender" not in args
        rep = animatic_engine.run_animatic_pipeline(root, out_dir=out_dir, run_blender=run_bl)
        print(json.dumps({
            "video_refs": rep["video_refs_count"],
            "acting_scenes": rep["acting_scenes"],
            "existing_cine_summary": rep["existing_cine_audit"]["summary"],
            "blender_ran": rep["blender_bridge"]["ran_blender"],
            "pixellab_api_calls": rep["pixellab_offline_bridge"]["api_calls_made"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "blender-pixel-demo":
        from . import animatic_engine
        rep = animatic_engine.run_blender_pixel_bridge(root, out_dir=out_dir, run_blender=True, frames=8)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    elif cmd == "combat-physics-qa":
        from . import combat_physics_engine
        rep = combat_physics_engine.run_combat_physics_qa(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "weapon_profiles": rep["weapon_profiles"],
            "knife_video_refs": rep["knife_video_refs"],
            "boxing_moves": rep["boxing_moves"],
            "quiver_blocked_empty": rep["archery"]["quiver_test"]["blocked_when_empty"],
            "spell_spam_blocked": rep["spell_economy"]["spam_blocked"],
            "mcp_ok": rep["mcp_studies"].get("ok", False),
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "customization-qa":
        from . import customization_engine
        rep = customization_engine.run_customization_pipeline(root, out_dir=out_dir, run_mcp="--skip-mcp" not in args)
        print(json.dumps({
            "counts": rep["counts"],
            "mcp_ok": rep["mcp_ok"],
            "failed_audits": len(rep["failed_audits"]),
            "failed_detail": rep["failed_audits"],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "customization-export" and len(args) >= 2:
        from . import customization_engine
        print(json.dumps(customization_engine.export_pack_to_head_dir(root, Path(args[1])), ensure_ascii=False, indent=2))
    elif cmd == "chaos-arena":
        from . import chaos_arena_engine
        rep = chaos_arena_engine.run_chaos_arena(root, out_dir=out_dir, encode_video="--no-video" not in args)
        print(json.dumps({
            "roster_count": rep["roster_count"],
            "species_covered": rep["species_covered"],
            "duels": rep["duels_count"],
            "frames": rep["total_video_frames"],
            "duration_s": rep["duration_s"],
            "lighting_ok": rep["lighting_study"].get("ok", False),
            "mp4_ok": rep["video_mp4"].get("ok", False),
            "mp4_bytes": rep["video_mp4"].get("bytes", 0),
            "gif_bytes": rep["video_gif"].get("bytes", 0),
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "study-refs":
        from . import reference_library
        print(json.dumps(reference_library.generate_pixel_studies(root), ensure_ascii=False, indent=2))
    elif cmd == "proportions":
        from . import proportions
        print(json.dumps(proportions.summary_dict(root), ensure_ascii=False, indent=2))
    elif cmd == "vfx":
        from . import vfx_engine
        rep = vfx_engine.run_vfx_pipeline(root, out_dir=out_dir)
        print(json.dumps({
            "live_sheets": rep["live_audit"]["total_sheets"],
            "live_half_alpha": rep["live_audit"]["half_alpha_sheets"],
            "studies_ok": rep["studies_ok"],
            "studies_count": rep["studies_count"],
            "studies_invalid": [s["preset"] for s in rep["studies"] if not s["valid"]],
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "vfx-clean":
        from . import vfx_engine
        rep = vfx_engine.clean_legacy_vfx(root, out_dir=out_dir)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    elif cmd == "symmetry-diag":
        from . import vfx_engine
        rep = vfx_engine.render_symmetry_diagnostic(root, out_dir / "symmetry_diagnostic.png")
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    elif cmd == "chaos":
        from . import chaos_monkey
        seed = 42
        rounds = 120
        for i, a in enumerate(args[1:]):
            if a == "--seed" and i + 2 < len(args):
                seed = int(args[i + 2])
            elif a == "--rounds" and i + 2 < len(args):
                rounds = int(args[i + 2])
        rep = chaos_monkey.run_chaos(root, out_dir=out_dir, seed=seed, rounds=rounds)
        print(json.dumps({
            "seed": rep["seed"],
            "rounds": rep["rounds"],
            "status": rep["status"],
            "monkeys": {k: {"passed": v["passed"], "checks": v["checks"], "issues": len(v["issues"])} for k, v in rep["monkeys"].items()},
            "outputs": rep["outputs"],
        }, ensure_ascii=False, indent=2))
    elif cmd == "anatomy":
        print(json.dumps(anatomy_engine.audit_anatomy(root, profile), ensure_ascii=False, indent=2))
    elif cmd == "equipment":
        print(json.dumps(equipment_engine.audit_equipment(root, profile), ensure_ascii=False, indent=2))
    elif cmd == "animation":
        print(json.dumps(animation_engine.audit_animations(root), ensure_ascii=False, indent=2))
    elif cmd == "palette":
        print(json.dumps(palette_engine.audit_palettes(root, profile), ensure_ascii=False, indent=2))
    elif cmd == "pixellab":
        print(json.dumps(pixellab_analyzer.analyze_manifest(root), ensure_ascii=False, indent=2))
    elif cmd == "aseprite":
        print(json.dumps(aseprite_cli.inventory_sources(root), ensure_ascii=False, indent=2))
    elif cmd == "preview":
        sp, hp = preview_lab.generate_preview(root, out_dir)
        print(f"Generated preview: {sp}\nGenerated lab HTML: {hp}")
    elif cmd in ("qa", "report"):
        rep = qa_engine.run_qa(root, profile)
        jp, mp = qa_engine.write_reports(rep, out_dir)
        sp, hp = preview_lab.generate_preview(root, out_dir)
        print(f"QA JSON: {jp}\nQA MD: {mp}\nPreview PNG: {sp}\nPreview HTML: {hp}")
    else:
        print(f"Unknown command: {cmd}")
        return 1
    return 0
