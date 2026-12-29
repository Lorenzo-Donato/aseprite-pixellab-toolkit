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
