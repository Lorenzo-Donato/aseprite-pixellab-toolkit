"""Alikhann Dragon & Great Beast Engine (`tools/art_toolkit`).

Produces (isolated from live game production assets):
  - 8 iconic 8-direction x 4-frame dragon & great beast packs (`160x160` cells, ~128px bodies)
    in `art_src/aseprite/dragon_pack/` (both `.png` grids and editable multi-layer `.aseprite`).
  - 4 key boss animation packs (`western_dragon_fly`, `western_dragon_breath`, `wyvern_fly`,
    `drake_roar`, `long_chinese_breath`) showcasing flight, roar, and elemental Bayer breath cones.
  - 8 procedural scale/hide pattern x 8 color theme matrix samples.
  - 5 visual QA deliverables in `docs/art_reports/`:
      * dragon_archetypes_catalog_sheet.png
      * dragon_patterns_themes_sheet.png
      * dragon_scale_comparison_sheet.png (1:1 pixel scale beside Alikhann 80px human & dwarf!)
      * dragon_animations_sheet.png
      * dragon_boss_demo.gif
  - Structured report: `docs/art_reports/dragon_qa.json`.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

CELL = 160
BODY_PX = 128
DIR_NAMES = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")

# (stem, archetype, animation, theme, pattern, seed, export_aseprite)
ARCHETYPE_PACK_SPECS: list[tuple[str, str, str, str, str, int, bool]] = [
    ("dragon_western_ember", "western_dragon", "idle", "ember", "imbricate", 11, True),
    ("dragon_wyvern_storm", "wyvern", "idle", "storm", "feather_scale", 22, True),
    ("dragon_drake_ash", "drake", "idle", "ash", "ridged_plate", 33, True),
    ("dragon_lindworm_swamp", "lindworm", "idle", "swamp", "spotted_leopard", 44, True),
    ("dragon_amphiptere_frost", "amphiptere", "idle", "frost", "feather_scale", 55, True),
    ("dragon_long_jade", "long_chinese", "idle", "jade", "carp_81", 66, True),
    ("dragon_ryu_storm", "ryu_japanese", "idle", "storm", "marbled_storm", 77, True),
    ("dragon_yong_gold", "yong_korean", "idle", "imperial_gold", "stripe_tiger", 88, True),
]

ANIM_DEMO_SPECS: list[tuple[str, str, str, str, str, int]] = [
    ("anim_western_fly", "western_dragon", "fly", "ember", "imbricate", 11),
    ("anim_western_breath", "western_dragon", "breath", "ember", "ember_cracks", 12),
    ("anim_wyvern_fly", "wyvern", "fly", "storm", "feather_scale", 22),
    ("anim_drake_roar", "drake", "roar", "ash", "ridged_plate", 33),
    ("anim_long_breath", "long_chinese", "breath", "jade", "carp_81", 66),
    ("anim_amphiptere_breath", "amphiptere", "breath", "frost", "feather_scale", 55),
]

PATTERN_THEME_SPECS: list[tuple[str, str, str, str]] = [
    ("imbricate", "ember", "western_dragon", "Escamas imbricadas · Brasa"),
    ("ridged_plate", "ash", "drake", "Placas blindadas · Cinza"),
    ("carp_81", "jade", "long_chinese", "81 escamas de carpa · Jade"),
    ("feather_scale", "frost", "amphiptere", "Escama emplumada · Gelo"),
    ("stripe_tiger", "imperial_gold", "yong_korean", "Listras de tigre · Ouro Imperial"),
    ("spotted_leopard", "swamp", "lindworm", "Rosetas de leopardo · Pântano"),
    ("marbled_storm", "storm", "ryu_japanese", "Marmorizado · Tempestade"),
    ("ember_cracks", "verdant", "western_dragon", "Fendas incandescentes · Verdejante"),
]


def _ui_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    cands = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for fp in cands:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except OSError:
                pass
    return ImageFont.load_default()


def _run_mcp_batch(tasks: list[dict]) -> list[dict]:
    script = """
import asyncio, json, sys
from aseprite_mcp.tools import dragon

async def main():
    tasks = json.loads(sys.stdin.read())
    out = []
    for t in tasks:
        fn = getattr(dragon, t["tool"])
        res = await fn(**t["args"])
        out.append(json.loads(res))
    print("__JSON_OUT__" + json.dumps(out))

asyncio.run(main())
"""
    proc = subprocess.run(
        [str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script],
        input=json.dumps(tasks),
        capture_output=True,
        text=True,
        timeout=300,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"aseprite-mcp dragon batch failed: {proc.stderr[-800:]}")
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__JSON_OUT__"):
            return json.loads(line[len("__JSON_OUT__"):])
    raise RuntimeError(f"Missing JSON output from dragon batch: {proc.stdout[-400:]}")


def _audit_reference_library(root: Path) -> dict:
    cat_p = root / "art_src/references/catalog.json"
    if not cat_p.is_file():
        return {"present": False, "counts": {}, "total_dragon_refs": 0}
    cat = json.loads(cat_p.read_text(encoding="utf-8"))
    cc = cat.get("category_counts", {})
    sub = {k: int(cc.get(k, 0)) for k in ("dragon_western", "dragon_eastern", "big_beast_anatomy")}
    return {"present": True, "counts": sub, "total_dragon_refs": sum(sub.values()), "total_catalog_plates": cat.get("total_plates", 0)}


def _generate_packs(pack_dir: Path) -> tuple[dict, dict, dict, dict, dict]:
    arch_dir = pack_dir / "archetypes"
    anim_dir = pack_dir / "animations"
    pat_dir = pack_dir / "patterns"
    for d in (arch_dir, anim_dir, pat_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Catalog + 8 archetypes (.png + .aseprite)
    tasks: list[dict] = [{"tool": "list_dragon_catalog", "args": {}}]
    for stem, arch, anim, theme, pat, seed, mk_ase in ARCHETYPE_PACK_SPECS:
        tasks.append({
            "tool": "generate_dragon_sprite",
            "args": {
                "output_filename": str(arch_dir / f"{stem}.png"),
                "archetype": arch, "animation": anim, "theme": theme, "pattern": pat,
                "seed": seed, "frames": 4, "directions": 8, "cell": CELL, "body_px": BODY_PX, "overwrite": True,
            },
        })
        if mk_ase:
            tasks.append({
                "tool": "generate_dragon_sprite",
                "args": {
                    "output_filename": str(arch_dir / f"{stem}.aseprite"),
                    "archetype": arch, "animation": anim, "theme": theme, "pattern": pat,
                    "seed": seed, "frames": 4, "directions": 8, "cell": CELL, "body_px": BODY_PX, "overwrite": True,
                },
            })
    res1 = _run_mcp_batch(tasks)
    catalog = res1[0]
    arch_gen: dict[str, dict] = {}
    audit_tasks: list[dict] = []
    idx = 1
    for stem, arch, _anim, _theme, _pat, _seed, mk_ase in ARCHETYPE_PACK_SPECS:
        gen_r = res1[idx]
        idx += 2 if mk_ase else 1
        arch_gen[stem] = gen_r
        audit_tasks.append({
            "tool": "audit_dragon_sprite",
            "args": {
                "filename": str(arch_dir / f"{stem}.png"),
                "archetype": arch, "metadata_json": json.dumps(gen_r),
                "cell": CELL, "expected_dirs": 8, "max_body_px": 132,
            },
        })
    aud_res = _run_mcp_batch(audit_tasks)
    arch_audits = {ARCHETYPE_PACK_SPECS[i][0]: aud_res[i] for i in range(len(ARCHETYPE_PACK_SPECS))}

    # 2. Animation demos (SE direction full frame strip)
    anim_tasks: list[dict] = []
    for stem, arch, anim, theme, pat, seed in ANIM_DEMO_SPECS:
        anim_tasks.append({
            "tool": "generate_dragon_sprite",
            "args": {
                "output_filename": str(anim_dir / f"{stem}.png"),
                "archetype": arch, "animation": anim, "theme": theme, "pattern": pat,
                "seed": seed, "only_dir": "SE", "cell": CELL, "body_px": BODY_PX, "overwrite": True,
            },
        })
    anim_res = _run_mcp_batch(anim_tasks)
    anim_gen = {ANIM_DEMO_SPECS[i][0]: anim_res[i] for i in range(len(ANIM_DEMO_SPECS))}

    # 3. 8 patterns x 8 themes samples (E direction, 1 frame)
    pat_tasks: list[dict] = []
    for idx_p, (pat, theme, arch, _lbl) in enumerate(PATTERN_THEME_SPECS):
        pat_tasks.append({
            "tool": "generate_dragon_sprite",
            "args": {
                "output_filename": str(pat_dir / f"pat_{pat}_{theme}.png"),
                "archetype": arch, "animation": "idle", "theme": theme, "pattern": pat,
                "seed": 100 + idx_p, "frames": 1, "only_dir": "E", "cell": CELL, "body_px": BODY_PX, "overwrite": True,
            },
        })
    pat_res = _run_mcp_batch(pat_tasks)
    pat_gen = {f"{PATTERN_THEME_SPECS[i][0]}_{PATTERN_THEME_SPECS[i][1]}": pat_res[i] for i in range(len(PATTERN_THEME_SPECS))}
    return catalog, arch_gen, arch_audits, anim_gen, pat_gen


def _render_archetypes_sheet(pack_dir: Path, arch_gen: dict, arch_audits: dict, out_path: Path) -> None:
    arch_dir = pack_dir / "archetypes"
    cols, rows = 2, 4
    card_w, card_h = 668, 214
    pad, header_h = 14, 60
    cw = pad + cols * (card_w + pad)
    ch = header_h + rows * (card_h + pad) + pad
    canvas = Image.new("RGBA", (cw, ch), (14, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_t = _ui_font(20, bold=True)
    f_s = _ui_font(12)
    f_l = _ui_font(13, bold=True)
    f_m = _ui_font(10)

    dr.text((pad, 10), "Alikhann — Dragon & Great Beast Engine (8 Arquétipos × 8 Direções · 160×160 / ~128px)", fill=(240, 198, 112, 255), font=f_t)
    dr.text((pad, 36), "Taxonomia ocidental (hexápode, wyvern, drake, lindworm, amphiptere) + oriental (Long 5g, Ryu 3g, Yong 4g) · amostras S / SE / E / N", fill=(176, 188, 210, 255), font=f_s)

    for idx, (stem, arch, _anim, theme, pat, _seed, _ase) in enumerate(ARCHETYPE_PACK_SPECS):
        ox = pad + (idx % cols) * (card_w + pad)
        oy = header_h + (idx // cols) * (card_h + pad)
        dr.rectangle([ox, oy, ox + card_w - 1, oy + card_h - 1], fill=(24, 24, 34, 255), outline=(66, 74, 96, 255))

        gen = arch_gen.get(stem, {})
        aud = arch_audits.get(stem, {})
        ok = bool(aud.get("valid", False))
        sc = aud.get("dragon_score", 0.0)
        m = aud.get("metrics", {})
        bcol = (44, 134, 84, 255) if ok else (174, 52, 52, 255)

        dr.text((ox + 12, oy + 8), f"{arch}  ·  {theme} / {pat}", fill=(244, 236, 218, 255), font=f_l)
        dr.text((ox + 12, oy + 27), f"cultura: {gen.get('culture', '?')} · patas: {gen.get('legs', '?')} · asas: {gen.get('wings', '?')} · garras: {gen.get('claws', '?')} · ext: {m.get('max_extent_px', '?')}px · {m.get('unique_colors', '?')} cores", fill=(162, 176, 200, 255), font=f_m)
        dr.rectangle([ox + card_w - 114, oy + 10, ox + card_w - 12, oy + 31], fill=bcol)
        dr.text((ox + card_w - 104, oy + 14), f"{'PASS' if ok else 'WARN'} · {sc:.0f}", fill=(245, 250, 245, 255), font=f_m)

        png = arch_dir / f"{stem}.png"
        if png.is_file():
            with Image.open(png) as raw:
                sheet = raw.convert("RGBA")
            for k, d_idx in enumerate((0, 1, 2, 4)):
                cell = sheet.crop((0, d_idx * CELL, CELL, (d_idx + 1) * CELL))
                px0 = ox + 12 + k * 162
                py0 = oy + 46
                dr.rectangle([px0, py0, px0 + 158, py0 + 158], fill=(38, 42, 54, 255), outline=(56, 62, 82, 255))
                canvas.alpha_composite(cell.crop((1, 1, 159, 159)), (px0 + 1, py0 + 1))
                dr.text((px0 + 5, py0 + 4), DIR_NAMES[d_idx], fill=(214, 224, 240, 255), font=f_m)

    canvas.save(out_path, "PNG")


def _render_patterns_sheet(pack_dir: Path, out_path: Path) -> None:
    pat_dir = pack_dir / "patterns"
    cols, rows = 4, 2
    card_w, card_h = 200, 214
    pad, header_h = 14, 58
    cw = pad + cols * (card_w + pad)
    ch = header_h + rows * (card_h + pad) + pad
    canvas = Image.new("RGBA", (cw, ch), (14, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_t = _ui_font(19, bold=True)
    f_s = _ui_font(12)
    f_l = _ui_font(11, bold=True)
    f_m = _ui_font(10)

    dr.text((pad, 10), "Alikhann — Matriz de 8 Padrões de Escama/Couro × 8 Paletas Elementais", fill=(240, 198, 112, 255), font=f_t)
    dr.text((pad, 34), "Geração procedural com alfa binário 0/255, sombreamento 4 tons e contorno sem costura", fill=(176, 188, 210, 255), font=f_s)

    for idx, (pat, theme, arch, label) in enumerate(PATTERN_THEME_SPECS):
        ox = pad + (idx % cols) * (card_w + pad)
        oy = header_h + (idx // cols) * (card_h + pad)
        dr.rectangle([ox, oy, ox + card_w - 1, oy + card_h - 1], fill=(24, 24, 34, 255), outline=(66, 74, 96, 255))
        dr.rectangle([ox + 20, oy + 10, ox + 180, oy + 170], fill=(38, 42, 54, 255), outline=(56, 62, 82, 255))
        p = pat_dir / f"pat_{pat}_{theme}.png"
        if p.is_file():
            with Image.open(p) as raw:
                canvas.alpha_composite(raw.convert("RGBA"), (ox + 20, oy + 10))
        dr.text((ox + 10, oy + 176), f"{pat} ({theme})", fill=(242, 234, 216, 255), font=f_l)
        dr.text((ox + 10, oy + 193), label, fill=(162, 176, 200, 255), font=f_m)

    canvas.save(out_path, "PNG")


def _tile_floor(canvas: Image.Image, tile_path: Path, box: tuple[int, int, int, int], fallback: tuple[int, int, int]) -> None:
    x0, y0, x1, y1 = box
    if tile_path.is_file():
        with Image.open(tile_path) as raw:
            tile = raw.convert("RGBA")
        for y in range(y0, y1, tile.height):
            for x in range(x0, x1, tile.width):
                crop = tile.crop((0, 0, min(tile.width, x1 - x), min(tile.height, y1 - y)))
                canvas.alpha_composite(crop, (x, y))
    else:
        ImageDraw.Draw(canvas).rectangle([x0, y0, x1 - 1, y1 - 1], fill=(*fallback, 255))


def _load_hero_80(root: Path, rel: str) -> Image.Image | None:
    p = root / rel
    if not p.is_file():
        return None
    with Image.open(p) as raw:
        im = raw.convert("RGBA")
    if im.width >= 80 and im.height >= 80:
        return im.crop((0, 0, 80, 80))
    return im


def _render_scale_comparison(root: Path, pack_dir: Path, out_path: Path) -> None:
    arch_dir = pack_dir / "archetypes"
    w, h = 820, 310
    canvas = Image.new("RGBA", (w, h), (14, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_t = _ui_font(17, bold=True)
    f_s = _ui_font(12)
    f_l = _ui_font(11, bold=True)

    dr.text((14, 10), "Alikhann — Comparativo de Escala 1:1 (Heróis 80×80 vs Feras/Dragões 160×160 ~128px)", fill=(240, 198, 112, 255), font=f_t)
    dr.text((14, 34), "Proporção real em pixels sobre o piso de Trov — mesma câmera top-down 3/4 (PITCH = 20°)", fill=(176, 188, 210, 255), font=f_s)

    arena = (14, 58, w - 14, h - 42)
    _tile_floor(canvas, root / "art_src/tex_floor_trove.png", arena, (42, 46, 56))
    canvas.alpha_composite(Image.new("RGBA", (arena[2] - arena[0], arena[3] - arena[1]), (14, 16, 26, 72)), (arena[0], arena[1]))
    dr.rectangle([arena[0], arena[1], arena[2] - 1, arena[3] - 1], outline=(76, 86, 110, 255))

    gy = arena[3] - 32
    dr.line([(arena[0] + 10, gy), (arena[2] - 10, gy)], fill=(120, 140, 176, 160))

    human = _load_hero_80(root, "assets/characters/human/skin0.png")
    human_armor = _load_hero_80(root, "assets/characters/human/iron.png")
    dwarf = _load_hero_80(root, "art_src/aseprite/dwarf_overhaul/bodies/anao_heroico_m.png")
    if human is not None:
        if human_armor is not None:
            human.alpha_composite(human_armor)
        canvas.alpha_composite(human, (34, gy - 64))
        dr.text((34, arena[3] + 8), "Humano 80px", fill=(214, 224, 240, 255), font=f_l)
    if dwarf is not None:
        canvas.alpha_composite(dwarf, (118, gy - 64))
        dr.text((124, arena[3] + 8), "Anão 80px", fill=(214, 224, 240, 255), font=f_l)

    lineup = [
        ("dragon_drake_ash", 214, "Drake ~122px"),
        ("dragon_western_ember", 408, "Dragão Ocidental ~128px"),
        ("dragon_long_jade", 612, "Long Oriental ~125px"),
    ]
    for stem, xpos, lbl in lineup:
        p = arch_dir / f"{stem}.png"
        if p.is_file():
            with Image.open(p) as raw:
                cell = raw.convert("RGBA").crop((0, CELL, CELL, CELL * 2))
            canvas.alpha_composite(cell, (xpos, gy - 120))
            dr.text((xpos + 12, arena[3] + 8), lbl, fill=(244, 214, 134, 255), font=f_l)

    canvas.save(out_path, "PNG")


def _render_animations_sheet(pack_dir: Path, out_path: Path) -> None:
    anim_dir = pack_dir / "animations"
    pad, header_h, row_h = 14, 58, 174
    max_cols = 6
    left_w = 200
    cw = left_w + max_cols * (CELL + 4) + pad
    ch = header_h + len(ANIM_DEMO_SPECS) * (row_h + 6) + pad
    canvas = Image.new("RGBA", (cw, ch), (14, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_t = _ui_font(19, bold=True)
    f_s = _ui_font(12)
    f_l = _ui_font(12, bold=True)
    f_m = _ui_font(10)

    dr.text((pad, 10), "Alikhann — Animações de Feras & Dragões (Voo, Rugido & Baforadas Elementais Bayer 4×4)", fill=(240, 198, 112, 255), font=f_t)
    dr.text((pad, 34), "Direção SE · Fogo (ember), Relâmpago/Água (jade), Gelo (frost), Voo batido (fly) e Rugido (roar)", fill=(176, 188, 210, 255), font=f_s)

    for r_idx, (stem, arch, anim, theme, pat, _seed) in enumerate(ANIM_DEMO_SPECS):
        oy = header_h + r_idx * (row_h + 6)
        dr.rectangle([pad, oy, cw - pad, oy + row_h - 1], fill=(24, 24, 34, 255), outline=(62, 70, 92, 255))
        dr.text((pad + 10, oy + 18), f"{arch}", fill=(244, 236, 218, 255), font=f_l)
        dr.text((pad + 10, oy + 38), f"anim: {anim}", fill=(240, 198, 112, 255), font=f_l)
        dr.text((pad + 10, oy + 60), f"tema: {theme}", fill=(166, 180, 204, 255), font=f_m)
        dr.text((pad + 10, oy + 76), f"padrão: {pat}", fill=(166, 180, 204, 255), font=f_m)

        p = anim_dir / f"{stem}.png"
        if not p.is_file():
            continue
        with Image.open(p) as raw:
            strip = raw.convert("RGBA")
        nf = strip.width // CELL
        for fi in range(min(nf, max_cols)):
            cx0 = left_w + fi * (CELL + 4)
            cy0 = oy + 7
            dr.rectangle([cx0, cy0, cx0 + CELL - 1, cy0 + CELL - 1], fill=(38, 42, 54, 255), outline=(56, 62, 82, 255))
            canvas.alpha_composite(strip.crop((fi * CELL, 0, (fi + 1) * CELL, CELL)), (cx0, cy0))
            dr.text((cx0 + 4, cy0 + 3), f"f{fi + 1}", fill=(224, 232, 248, 255), font=f_m)

    canvas.save(out_path, "PNG")


def _render_boss_demo_gif(pack_dir: Path, out_path: Path) -> None:
    anim_dir = pack_dir / "animations"
    clips = [
        ("anim_western_breath", "Dragão Ocidental · Baforada de Fogo"),
        ("anim_long_breath", "Long Oriental · Tempestade de Jade"),
        ("anim_wyvern_fly", "Wyvern · Voo de Tempestade"),
        ("anim_drake_roar", "Drake Blindado · Rugido"),
    ]
    f_l = _ui_font(15, bold=True)
    frames: list[Image.Image] = []
    for stem, title in clips:
        p = anim_dir / f"{stem}.png"
        if not p.is_file():
            continue
        with Image.open(p) as raw:
            strip = raw.convert("RGBA")
        nf = strip.width // CELL
        for fi in range(nf):
            cell = strip.crop((fi * CELL, 0, (fi + 1) * CELL, CELL))
            fr = Image.new("RGBA", (CELL * 2, CELL * 2 + 34), (24, 26, 38, 255))
            fr.alpha_composite(cell.resize((CELL * 2, CELL * 2), Image.Resampling.NEAREST), (0, 34))
            dr = ImageDraw.Draw(fr)
            dr.rectangle([0, 0, CELL * 2 - 1, 33], fill=(14, 14, 22, 255))
            dr.text((10, 8), title, fill=(242, 214, 134, 255), font=f_l)
            frames.append(fr)
    if frames:
        frames[0].save(out_path, format="GIF", save_all=True, append_images=frames[1:], duration=140, loop=0, disposal=2)


def run_dragon_engine(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    pack_dir = root / "art_src/aseprite/dragon_pack"
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)

    refs_qa = _audit_reference_library(root)
    if run_mcp:
        catalog, arch_gen, arch_audits, anim_gen, pat_gen = _generate_packs(pack_dir)
    else:
        catalog, arch_gen, arch_audits, anim_gen, pat_gen = {}, {}, {}, {}, {}

    cat_p = out / "dragon_archetypes_catalog_sheet.png"
    pat_p = out / "dragon_patterns_themes_sheet.png"
    scale_p = out / "dragon_scale_comparison_sheet.png"
    anim_p = out / "dragon_animations_sheet.png"
    gif_p = out / "dragon_boss_demo.gif"

    if arch_audits:
        _render_archetypes_sheet(pack_dir, arch_gen, arch_audits, cat_p)
        _render_patterns_sheet(pack_dir, pat_p)
        _render_scale_comparison(root, pack_dir, scale_p)
        _render_animations_sheet(pack_dir, anim_p)
        _render_boss_demo_gif(pack_dir, gif_p)

    scores = [v.get("dragon_score", 0.0) for v in arch_audits.values()]
    avg_score = round(sum(scores) / len(scores), 2) if scores else 0.0
    all_valid = all(v.get("valid", False) for v in arch_audits.values()) if arch_audits else False

    report = {
        "ok": all_valid and refs_qa.get("total_dragon_refs", 0) >= 24,
        "counts": {
            "archetypes": len(ARCHETYPE_PACK_SPECS),
            "animations_demo": len(ANIM_DEMO_SPECS),
            "patterns_themes": len(PATTERN_THEME_SPECS),
            "references": refs_qa.get("total_dragon_refs", 0),
        },
        "avg_dragon_score": avg_score,
        "archetypes_all_valid": all_valid,
        "references": refs_qa,
        "archetype_audits": {
            k: {
                "valid": v.get("valid"),
                "score": v.get("dragon_score"),
                "issues": v.get("issues", []),
                "metrics": v.get("metrics", {}),
            }
            for k, v in arch_audits.items()
        },
        "outputs": {
            "archetypes_catalog": str(cat_p.relative_to(root)).replace("\\", "/"),
            "patterns_themes": str(pat_p.relative_to(root)).replace("\\", "/"),
            "scale_comparison": str(scale_p.relative_to(root)).replace("\\", "/"),
            "animations_sheet": str(anim_p.relative_to(root)).replace("\\", "/"),
            "boss_demo_gif": str(gif_p.relative_to(root)).replace("\\", "/"),
        },
    }
    qa_json = out / "dragon_qa.json"
    qa_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["outputs"]["qa_json"] = str(qa_json.relative_to(root)).replace("\\", "/")
    return report
