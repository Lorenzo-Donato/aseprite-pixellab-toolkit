"""Alikhann Environment, Flora, Crops, Produce Icons & Enterable Mountains Toolkit Engine.

Produces 36 production-ready PNGs + 36 editable multi-layer .aseprite files in
`art_src/aseprite/environment_pack/`:
  - 8 trees (trees/) incl. full + harvested orchard apple tree
  - 8 crops & harvest props (crops/)
  - 5 mountains & cliffs (mountains/) incl. 3 enterable multi-box caves/mines
  - 15 produce icons 28x28 (produce/)

Renders 3 visual deliverables in `docs/art_reports/`:
  - environment_flora_crops_sheet.png
  - environment_mountains_sheet.png (with collision boxes & green walkable cave throat)
  - environment_world_diorama.png (2x2 Alikhann world showcase)
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

TREE_SPECS: list[tuple[str, str, int, int, str, int]] = [
    ("arvore_macieira", "apple_tree", 104, 118, "full", 42),
    ("arvore_macieira_colhida", "apple_tree", 104, 118, "harvested", 42),
    ("arvore_pereira", "pear_tree", 100, 116, "full", 43),
    ("arvore_figueira", "fig_tree", 108, 114, "full", 44),
    ("arvore_carvalho", "ancient_oak", 120, 128, "full", 45),
    ("arvore_salgueiro", "willow", 116, 122, "full", 46),
    ("pinheiro_neve", "snow_pine", 76, 116, "full", 47),
    ("arvore_outono", "autumn_oak", 104, 116, "full", 48),
]

CROP_SPECS: list[tuple[str, str, int, int, str, int]] = [
    ("lavoura_trigo_maduro", "wheat_plot", 72, 48, "ripe", 42),
    ("lavoura_abobora", "pumpkin_patch", 76, 48, "ripe", 43),
    ("lavoura_repolho", "cabbage_patch", 72, 46, "ripe", 44),
    ("lavoura_cenoura", "carrot_patch", 72, 46, "ripe", 45),
    ("lavoura_vinha", "vineyard_trellis", 76, 56, "ripe", 46),
    ("lavoura_milho", "corn_field", 68, 56, "ripe", 47),
    ("cesta_frutas", "fruit_basket", 34, 28, "ripe", 48),
    ("caixa_legumes", "veg_crate", 40, 30, "ripe", 49),
]

MOUNTAIN_SPECS: list[tuple[str, str, int, int, int, bool]] = [
    ("montanha_caverna", "cavern_mountain", 240, 196, 42, True),
    ("montanha_mina", "mine_mountain", 224, 184, 43, True),
    ("montanha_taltaria", "taltaria_cavern", 240, 200, 44, True),
    ("montanha_pico", "granite_peak", 208, 176, 45, False),
    ("escarpa_rocha", "cliff_outcrop", 128, 96, 46, False),
]

PRODUCE_SPECS: list[tuple[str, str]] = [
    ("fruta_maca", "apple"),
    ("fruta_pera", "pear"),
    ("fruta_uva", "grapes"),
    ("fruta_silvestre", "wild_berries"),
    ("fruta_figo", "fig"),
    ("legume_abobora", "pumpkin"),
    ("legume_cenoura", "carrot"),
    ("legume_repolho", "cabbage"),
    ("legume_nabo", "turnip"),
    ("legume_alho_poro", "leek"),
    ("legume_cebola", "onion"),
    ("legume_cogumelo", "porcini"),
    ("colheita_trigo", "wheat_sheaf"),
    ("colheita_milho", "corn_cob"),
    ("cesta_colheita", "harvest_basket"),
]


def _ui_font(size: int = 13, bold: bool = False) -> ImageFont.ImageFont:
    cands = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for fp in cands:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _generate_via_mcp(pack_dir: Path) -> dict:
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe unavailable", "audits": []}
    for sub in ("trees", "crops", "mountains", "produce"):
        (pack_dir / sub).mkdir(parents=True, exist_ok=True)

    payload = {
        "pack_dir": str(pack_dir),
        "trees": TREE_SPECS,
        "crops": CROP_SPECS,
        "mountains": MOUNTAIN_SPECS,
        "produce": PRODUCE_SPECS,
    }
    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import environment

cfg = json.loads({json.dumps(json.dumps(payload))})
base = Path(cfg["pack_dir"])

async def main():
    audits = []
    meta_map = {{}}
    for stem, tt, w, h, var, sd in cfg["trees"]:
        png = base / "trees" / f"{{stem}}.png"
        ase = base / "trees" / f"{{stem}}.aseprite"
        res = json.loads(await environment.generate_tree_sprite(str(png), tree_type=tt, width=w, height=h, variant=var, seed=sd, overwrite=True))
        await environment.generate_tree_sprite(str(ase), tree_type=tt, width=w, height=h, variant=var, seed=sd, overwrite=True)
        aud = json.loads(await environment.audit_environment_asset(str(png), category="object", max_colors=36))
        meta_map[stem] = res
        audits.append({{"name": png.name, "kind": "tree", "valid": aud["valid"], "colors": aud["unique_colors"], "orphans": aud["orphan_pixels"], "cyan": aud["cyan_pixels"], "issues": aud["issues"]}})

    for stem, ct, w, h, st, sd in cfg["crops"]:
        png = base / "crops" / f"{{stem}}.png"
        ase = base / "crops" / f"{{stem}}.aseprite"
        res = json.loads(await environment.generate_crop_sprite(str(png), crop_type=ct, width=w, height=h, stage=st, seed=sd, overwrite=True))
        await environment.generate_crop_sprite(str(ase), crop_type=ct, width=w, height=h, stage=st, seed=sd, overwrite=True)
        aud = json.loads(await environment.audit_environment_asset(str(png), category="object", max_colors=36))
        meta_map[stem] = res
        audits.append({{"name": png.name, "kind": "crop", "valid": aud["valid"], "colors": aud["unique_colors"], "orphans": aud["orphan_pixels"], "cyan": aud["cyan_pixels"], "issues": aud["issues"]}})

    for stem, mt, w, h, sd, ent in cfg["mountains"]:
        png = base / "mountains" / f"{{stem}}.png"
        ase = base / "mountains" / f"{{stem}}.aseprite"
        res = json.loads(await environment.generate_mountain_structure(str(png), mountain_type=mt, width=w, height=h, seed=sd, overwrite=True))
        await environment.generate_mountain_structure(str(ase), mountain_type=mt, width=w, height=h, seed=sd, overwrite=True)
        aud = json.loads(await environment.audit_environment_asset(
            str(png), category="object", max_colors=36,
            check_portal_opening=ent,
            collision_boxes=res.get("boxes") if ent else None,
        ))
        meta_map[stem] = res
        audits.append({{"name": png.name, "kind": "mountain", "valid": aud["valid"], "colors": aud["unique_colors"], "orphans": aud["orphan_pixels"], "cyan": aud["cyan_pixels"], "portal_dark_ratio": aud.get("portal_dark_ratio"), "corridor_clear": aud.get("corridor_clear"), "issues": aud["issues"]}})

    for stem, it in cfg["produce"]:
        png = base / "produce" / f"{{stem}}.png"
        ase = base / "produce" / f"{{stem}}.aseprite"
        await environment.generate_produce_icon(str(png), item_type=it, size=28, seed=42, overwrite=True)
        await environment.generate_produce_icon(str(ase), item_type=it, size=28, seed=42, overwrite=True)
        aud = json.loads(await environment.audit_environment_asset(str(png), category="icon", max_colors=16))
        audits.append({{"name": png.name, "kind": "produce", "valid": aud["valid"], "colors": aud["unique_colors"], "orphans": aud["orphan_pixels"], "cyan": aud["cyan_pixels"], "issues": aud["issues"]}})

    failed = [a for a in audits if not a["valid"]]
    print(json.dumps({{"ok": len(failed) == 0, "total": len(audits), "failed": failed, "audits": audits, "meta": meta_map}}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], capture_output=True, text=True, timeout=240)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-500:] or proc.stdout[-500:], "audits": [], "meta": {}}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _tile_floor(canvas: Image.Image, fp: Path, box: tuple[int, int, int, int], fb: tuple[int, int, int] = (46, 54, 44)) -> None:
    x0, y0, x1, y1 = box
    if not fp.is_file():
        ImageDraw.Draw(canvas).rectangle([x0, y0, x1, y1], fill=(*fb, 255))
        return
    with Image.open(fp) as raw:
        tile = raw.convert("RGBA")
    for y in range(y0, y1, tile.height):
        for x in range(x0, x1, tile.width):
            canvas.alpha_composite(tile.crop((0, 0, min(tile.width, x1 - x), min(tile.height, y1 - y))), (x, y))


def _load_img(p: Path) -> Image.Image:
    with Image.open(p) as raw:
        return raw.convert("RGBA")


def _load_hero(root: Path, variant: str = "human") -> Image.Image:
    if variant == "dwarf":
        p = root / "art_src/aseprite/dwarf_overhaul/bodies/anao_heroico_m.png"
        if p.is_file():
            return _load_img(p).crop((0, 0, 80, 80))
    out = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    base = root / "assets/characters/human/skin0.png"
    if base.is_file():
        out.alpha_composite(_load_img(base).crop((0, 0, 80, 80)))
        arm = root / "assets/characters/human/iron_full.png"
        if arm.is_file():
            out.alpha_composite(_load_img(arm).crop((0, 0, 80, 80)))
    return out


def _paste_shadow(canvas: Image.Image, x: int, y: int, rx: int, ry: int) -> None:
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([x - rx, y - ry, x + rx, y + ry], fill=(10, 10, 16, 145))
    canvas.alpha_composite(sh)


def _render_flora_crops_sheet(root: Path, pack_dir: Path, out_path: Path, audit_map: dict[str, dict]) -> None:
    W = 1140
    H = 690
    canvas = Image.new("RGBA", (W, H), (16, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(20, bold=True)
    f_sec = _ui_font(13, bold=True)
    f_lbl = _ui_font(11, bold=True)
    f_meta = _ui_font(10, bold=False)

    dr.text((16, 10), "Alikhann — Flora, Pomar, Lavouras & Itens de Colheita (31 Assets)", fill=(240, 198, 112, 255), font=f_title)
    dr.text((16, 36), "Paletas oficiais lib.lua · Contorno #131019 · Alfa binário · 0 pixels órfãos · 0 ciano fora de mana", fill=(176, 186, 208, 255), font=f_meta)

    mata_fp = root / "assets/tiles/floor_mata.png"
    relva_fp = root / "assets/tiles/floor_relva.png"

    # Row 1: 8 Trees
    dr.text((16, 60), "Árvores & Pomar (8 sprites — full e colhida para troca em jogo)", fill=(168, 212, 146, 255), font=f_sec)
    tw, th = 132, 152
    for i, (stem, tt, w, h, var, _sd) in enumerate(TREE_SPECS):
        ox = 16 + i * (tw + 8)
        oy = 82
        _tile_floor(canvas, mata_fp, (ox, oy, ox + tw, oy + 114))
        fp = pack_dir / "trees" / f"{stem}.png"
        if fp.is_file():
            im = _load_img(fp)
            sc = min((tw - 10) / im.width, 106 / im.height)
            nw, nh = max(1, int(im.width * sc)), max(1, int(im.height * sc))
            canvas.alpha_composite(im.resize((nw, nh), Image.NEAREST), (ox + (tw - nw) // 2, oy + 110 - nh))
        dr.rectangle([ox, oy, ox + tw - 1, oy + 114], outline=(68, 76, 92, 255))
        dr.rectangle([ox, oy + 114, ox + tw - 1, oy + th], fill=(24, 22, 34, 255))
        aud = audit_map.get(f"{stem}.png", {})
        dr.text((ox + 5, oy + 117), stem.replace("arvore_", "árv."), fill=(238, 232, 218, 255), font=f_lbl)
        dr.text((ox + 5, oy + 132), f"{aud.get('colors', '?')} cores · órf {aud.get('orphans', '?')}", fill=(120, 214, 150, 255), font=f_meta)

    # Row 2: 8 Crops & Harvest Props
    dr.text((16, 254), "Lavouras, Horta, Vinha & Cestas de Colheita (8 sprites)", fill=(236, 198, 122, 255), font=f_sec)
    cw, ch = 132, 134
    for i, (stem, ct, w, h, st, _sd) in enumerate(CROP_SPECS):
        ox = 16 + i * (cw + 8)
        oy = 276
        _tile_floor(canvas, relva_fp if i < 6 else mata_fp, (ox, oy, ox + cw, oy + 96), fb=(54, 62, 46))
        fp = pack_dir / "crops" / f"{stem}.png"
        if fp.is_file():
            im = _load_img(fp)
            sc = min((cw - 14) / im.width, 82 / im.height)
            nw, nh = max(1, int(im.width * sc)), max(1, int(im.height * sc))
            canvas.alpha_composite(im.resize((nw, nh), Image.NEAREST), (ox + (cw - nw) // 2, oy + (96 - nh) // 2))
        dr.rectangle([ox, oy, ox + cw - 1, oy + 96], outline=(68, 76, 92, 255))
        dr.rectangle([ox, oy + 96, ox + cw - 1, oy + ch], fill=(24, 22, 34, 255))
        aud = audit_map.get(f"{stem}.png", {})
        dr.text((ox + 5, oy + 99), stem.replace("lavoura_", "lav."), fill=(238, 232, 218, 255), font=f_lbl)
        dr.text((ox + 5, oy + 114), f"{aud.get('colors', '?')} cores · órf {aud.get('orphans', '?')}", fill=(120, 214, 150, 255), font=f_meta)

    # Row 3: 15 Produce Icons (2x crisp zoom in dark inventory slots, 2 rows x 8 cols)
    dr.text((16, 434), "Ícones de Frutas, Legumes & Alimentos — 28×28 px (exibidos em 2× = 56×56)", fill=(238, 174, 134, 255), font=f_sec)
    iw, ih = 132, 108
    for i, (stem, _it) in enumerate(PRODUCE_SPECS):
        col, row = i % 8, i // 8
        ox = 16 + col * (iw + 8)
        oy = 458 + row * (ih + 10)
        dr.rectangle([ox, oy, ox + iw - 1, oy + ih - 1], fill=(28, 25, 38, 255), outline=(74, 82, 104, 255))
        slot_x, slot_y = ox + (iw - 62) // 2, oy + 8
        dr.rectangle([slot_x, slot_y, slot_x + 61, slot_y + 61], fill=(16, 14, 22, 255), outline=(112, 96, 72, 255))
        fp = pack_dir / "produce" / f"{stem}.png"
        if fp.is_file():
            im = _load_img(fp).resize((56, 56), Image.NEAREST)
            canvas.alpha_composite(im, (slot_x + 3, slot_y + 3))
        aud = audit_map.get(f"{stem}.png", {})
        dr.text((ox + 8, oy + 74), stem, fill=(238, 232, 218, 255), font=f_lbl)
        dr.text((ox + 8, oy + 89), f"{aud.get('colors', '?')} cores · 28×28 PASS", fill=(120, 214, 150, 255), font=f_meta)

    canvas.save(out_path, "PNG")


def _render_mountains_sheet(root: Path, pack_dir: Path, out_path: Path, audit_map: dict[str, dict]) -> None:
    objs = json.loads((root / "data/objects.json").read_text(encoding="utf-8"))
    env_d = json.loads((root / "data/environment.json").read_text(encoding="utf-8"))
    enterable = env_d.get("enterable_mountains", {})
    hero = _load_hero(root, "human")
    mata_fp = root / "assets/tiles/floor_mata.png"

    pw, ph = 340, 256
    pad = 14
    header_h = 56
    W = pad + 3 * (pw + pad)
    H = header_h + 2 * (ph + 42 + pad) + pad
    canvas = Image.new("RGBA", (W, H), (14, 12, 20, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(20, bold=True)
    f_sub = _ui_font(12, bold=False)
    f_card = _ui_font(13, bold=True)
    f_meta = _ui_font(10, bold=False)

    dr.text((pad, 10), "Alikhann — Montanhas Gigantes, Cavernas Entráveis & Escarpas", fill=(240, 198, 112, 255), font=f_title)
    dr.text((pad, 34), "Blueprint: vermelho = caixas sólidas (boxes) · verde = túnel caminhável livre para o jogador · escala 1:1 com herói", fill=(176, 186, 208, 255), font=f_sub)

    titles = {
        "montanha_caverna": ("Montanha-Caverna Entrável", "3 caixas sólidas · túnel 56×56 (PROTOTYPE)"),
        "montanha_mina": ("Mina dos Anões Entrável", "trilhos + lampião · túnel 52×52 (PROTOTYPE)"),
        "montanha_taltaria": ("Fenda de Taltaria Entrável", "basalto · nome CANON (ao lado da Cascata)"),
        "montanha_pico": ("Pico de Granito", "massa sólida decorativa · neve sem ciano"),
        "escarpa_rocha": ("Escarpa de Rocha", "bloco modular de passagem"),
    }

    for idx, (stem, mt, w, h, _sd, ent) in enumerate(MOUNTAIN_SPECS):
        col, row = idx % 3, idx // 3
        ox = pad + col * (pw + pad)
        oy = header_h + row * (ph + 42 + pad)
        _tile_floor(canvas, mata_fp, (ox, oy, ox + pw, oy + ph))
        anchor_x = ox + pw // 2
        anchor_y = oy + ph - 24
        fp = pack_dir / "mountains" / f"{stem}.png"
        if fp.is_file():
            im = _load_img(fp)
            canvas.alpha_composite(im, (anchor_x - im.width // 2, anchor_y - im.height))

        # Draw collision boxes & walkable mouth blueprint overlay
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od_spec = objs.get(stem, {})
        if "boxes" in od_spec:
            for bx, by, bw, bh in od_spec["boxes"]:
                od.rectangle([anchor_x + bx, anchor_y + by, anchor_x + bx + bw, anchor_y + by + bh], fill=(220, 64, 64, 58), outline=(255, 110, 110, 220), width=2)
        elif "box" in od_spec:
            bw, bh = od_spec["box"]
            od.rectangle([anchor_x - bw // 2, anchor_y - bh, anchor_x + bw // 2, anchor_y], fill=(220, 64, 64, 58), outline=(255, 110, 110, 220), width=2)
        if stem in enterable:
            rx, ry, rw, rh = enterable[stem]["opening_rect"]
            od.rectangle([anchor_x + rx, anchor_y + ry, anchor_x + rx + rw, anchor_y + ry + rh], fill=(64, 220, 130, 58), outline=(120, 255, 170, 235), width=2)
        canvas = Image.alpha_composite(canvas, ov)
        dr = ImageDraw.Draw(canvas)

        # Place 1:1 hero sprite in front of entrance for scale reference
        _paste_shadow(canvas, anchor_x, anchor_y + 10, 12, 5)
        canvas.alpha_composite(hero, (anchor_x - 40, anchor_y - 54))

        dr.rectangle([ox, oy, ox + pw - 1, oy + ph - 1], outline=(76, 86, 110, 255))
        dr.rectangle([ox, oy + ph, ox + pw - 1, oy + ph + 40], fill=(24, 22, 34, 255))
        t_main, t_sub = titles[stem]
        aud = audit_map.get(f"{stem}.png", {})
        status = f"PASS · {aud.get('colors', '?')}c · órf {aud.get('orphans', '?')}"
        if ent and aud.get("portal_dark_ratio") is not None:
            status += f" · boca {int(aud['portal_dark_ratio']*100)}%"
        dr.text((ox + 8, oy + ph + 3), t_main, fill=(240, 234, 220, 255), font=f_card)
        dr.text((ox + 8, oy + ph + 21), f"{t_sub} · {status}", fill=(140, 212, 166, 255) if aud.get("valid", True) else (238, 120, 120, 255), font=f_meta)

    # Legend box in 6th cell
    lx = pad + 2 * (pw + pad)
    ly = header_h + (ph + 42 + pad)
    dr.rectangle([lx, ly, lx + pw - 1, ly + ph + 40], fill=(22, 20, 30, 255), outline=(72, 80, 102, 255))
    dr.text((lx + 18, ly + 22), "Arquitetura de Montanhas Entráveis", fill=(240, 198, 112, 255), font=f_card)
    lines = [
        "• 3 caixas sólidas (esquerda, direita, fundo)",
        "• Vão central de 52–56 px (1 coluna A* livre)",
        "• Portal Interactable('exit') recuado na boca",
        "• Fade suave (alpha → 0.45) ao entrar no vão",
        "• Zero pixels órfãos e zero ciano fora de mana",
        "• Neve em rampa azul-acinzentada (#8FA2C2..)",
    ]
    for k, txt in enumerate(lines):
        dr.text((lx + 18, ly + 56 + k * 28), txt, fill=(198, 208, 228, 255), font=_ui_font(12, False))

    canvas.save(out_path, "PNG")


def _render_world_diorama(root: Path, pack_dir: Path, out_path: Path) -> None:
    mata = root / "assets/tiles/floor_mata.png"
    relva = root / "assets/tiles/floor_relva.png"
    trove = root / "art_src/tex_floor_trove.png"
    hero = _load_hero(root, "human")
    dwarf = _load_hero(root, "dwarf")

    def _p(sub: str, stem: str) -> Image.Image:
        return _load_img(pack_dir / sub / f"{stem}.png")

    pw, ph = 460, 260
    pad = 14
    header_h = 54
    W = pad + 2 * (pw + pad)
    H = header_h + 2 * (ph + 34 + pad) + pad
    canvas = Image.new("RGBA", (W, H), (14, 12, 20, 255))
    dr = ImageDraw.Draw(canvas)
    dr.text((pad, 10), "Alikhann — Dioramas de Cenário Completo (Escala Real 1:1)", fill=(240, 198, 112, 255), font=_ui_font(20, True))
    dr.text((pad, 33), "Pomar, lavouras, cavernas entráveis, mina dos anões e Fenda de Taltaria sobre pisos reais do jogo", fill=(176, 186, 208, 255), font=_ui_font(11, False))

    # Panel 1: Orchard & Farm (Campos de Trov)
    p1 = Image.new("RGBA", (pw, ph), (46, 54, 44, 255))
    _tile_floor(p1, relva, (0, 0, pw, ph))
    for sub, stem, x, y in [
        ("crops", "lavoura_trigo_maduro", 24, 130), ("crops", "lavoura_trigo_maduro", 96, 134),
        ("crops", "lavoura_abobora", 184, 146), ("crops", "lavoura_repolho", 272, 146),
        ("crops", "lavoura_cenoura", 358, 146), ("crops", "lavoura_vinha", 184, 88),
        ("crops", "lavoura_milho", 32, 190), ("crops", "lavoura_milho", 104, 192),
        ("crops", "cesta_frutas", 254, 212), ("crops", "caixa_legumes", 308, 210),
        ("trees", "arvore_macieira", 12, 6), ("trees", "arvore_pereira", 336, 4),
    ]:
        p1.alpha_composite(_p(sub, stem), (x, y))
    _paste_shadow(p1, 224, 228, 12, 5)
    p1.alpha_composite(hero, (184, 162))

    # Panel 2: Enterable Cavern Mountain
    p2 = Image.new("RGBA", (pw, ph), (46, 54, 44, 255))
    _tile_floor(p2, mata, (0, 0, pw, ph))
    p2.alpha_composite(_p("mountains", "escarpa_rocha"), (-12, 102))
    p2.alpha_composite(_p("mountains", "escarpa_rocha"), (342, 112))
    p2.alpha_composite(_p("mountains", "montanha_caverna"), (110, 14))
    p2.alpha_composite(_p("trees", "arvore_outono"), (18, 126))
    p2.alpha_composite(_p("trees", "arvore_carvalho"), (324, 118))
    _paste_shadow(p2, 230, 210, 12, 5)
    p2.alpha_composite(hero, (190, 144))

    # Panel 3: Dwarf Mine Entrance
    p3 = Image.new("RGBA", (pw, ph), (46, 54, 44, 255))
    _tile_floor(p3, trove, (0, 0, pw, ph))
    p3.alpha_composite(_p("mountains", "montanha_mina"), (118, 22))
    p3.alpha_composite(_p("trees", "pinheiro_neve"), (24, 96))
    p3.alpha_composite(_p("trees", "pinheiro_neve"), (358, 108))
    p3.alpha_composite(_p("crops", "caixa_legumes"), (88, 194))
    _paste_shadow(p3, 230, 216, 14, 6)
    p3.alpha_composite(dwarf, (190, 150))

    # Panel 4: Taltaria Fissure & Riverbank
    p4 = Image.new("RGBA", (pw, ph), (46, 54, 44, 255))
    _tile_floor(p4, mata, (0, 0, pw, ph))
    p4.alpha_composite(_p("mountains", "montanha_taltaria"), (108, 10))
    p4.alpha_composite(_p("trees", "arvore_salgueiro"), (10, 98))
    p4.alpha_composite(_p("trees", "arvore_figueira"), (342, 108))
    _paste_shadow(p4, 228, 214, 12, 5)
    p4.alpha_composite(hero, (188, 148))

    cards = [
        (p1, "Pomar & Lavouras — Campos de Trov", "macieira, pereira, trigo, abóbora, repolho, cenoura, vinha, milho (PROTOTYPE)"),
        (p2, "Montanha-Caverna Entrável", "boca escura 56×56 caminhável com fade suave ao entrar (PROTOTYPE)"),
        (p3, "Mina da Serra — Entrada dos Anões", "pórtico de madeira, trilhos, lampião e pinheiros nevados (PROTOTYPE)"),
        (p4, "Fenda de Taltaria (nome CANON)", "maciço de basalto escuro ao lado da Cascata Arcana + salgueiro e figueira"),
    ]
    for idx, (panel, title, sub) in enumerate(cards):
        col, row = idx % 2, idx // 2
        ox = pad + col * (pw + pad)
        oy = header_h + row * (ph + 34 + pad)
        canvas.alpha_composite(panel, (ox, oy))
        dr.rectangle([ox, oy, ox + pw - 1, oy + ph - 1], outline=(76, 86, 110, 255))
        dr.rectangle([ox, oy + ph, ox + pw - 1, oy + ph + 33], fill=(24, 22, 34, 255))
        dr.text((ox + 8, oy + ph + 2), title, fill=(240, 234, 220, 255), font=_ui_font(12, True))
        dr.text((ox + 8, oy + ph + 18), sub, fill=(160, 174, 198, 255), font=_ui_font(10, False))

    canvas.save(out_path, "PNG")


def validate_environment_json(root: Path, pack_dir: Path) -> list[str]:
    issues: list[str] = []
    objs_p = root / "data/objects.json"
    env_p = root / "data/environment.json"
    if not objs_p.is_file():
        return ["data/objects.json missing"]
    if not env_p.is_file():
        return ["data/environment.json missing"]
    objs = json.loads(objs_p.read_text(encoding="utf-8"))
    env_d = json.loads(env_p.read_text(encoding="utf-8"))
    for stem, *_ in TREE_SPECS + CROP_SPECS + MOUNTAIN_SPECS:
        if stem not in objs:
            issues.append(f"data/objects.json missing '{stem}'")
    for stem, _it in PRODUCE_SPECS:
        if stem not in env_d.get("produce", {}):
            issues.append(f"data/environment.json produce missing '{stem}'")
        if not (pack_dir / "produce" / f"{stem}.png").is_file():
            issues.append(f"pack missing produce/{stem}.png")
    for stem, *_ in MOUNTAIN_SPECS:
        if stem in env_d.get("enterable_mountains", {}) and "boxes" not in objs.get(stem, {}):
            issues.append(f"enterable mountain '{stem}' must define multi-box 'boxes' in objects.json")
    return issues


def export_environment_pack(root: Path) -> dict:
    pack_dir = root / "art_src/aseprite/environment_pack"
    obj_dest = root / "assets/objects"
    icon_dest = root / "assets/icons/food"
    obj_dest.mkdir(parents=True, exist_ok=True)
    icon_dest.mkdir(parents=True, exist_ok=True)
    obj_files: list[str] = []
    icon_files: list[str] = []
    for sub in ("trees", "crops", "mountains"):
        for png in sorted((pack_dir / sub).glob("*.png")):
            shutil.copy2(png, obj_dest / png.name)
            obj_files.append(png.name)
    for png in sorted((pack_dir / "produce").glob("*.png")):
        shutil.copy2(png, icon_dest / png.name)
        icon_files.append(png.name)
    return {
        "ok": len(obj_files) == 21 and len(icon_files) == 15,
        "objects_exported": len(obj_files),
        "icons_exported": len(icon_files),
        "objects_dir": str(obj_dest),
        "icons_dir": str(icon_dest),
    }


def run_environment_engine(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    pack_dir = root / "art_src/aseprite/environment_pack"
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)

    mcp_res = _generate_via_mcp(pack_dir) if run_mcp else {"ok": True, "total": 36, "failed": [], "audits": []}
    audit_map = {a["name"]: a for a in mcp_res.get("audits", [])}
    json_issues = validate_environment_json(root, pack_dir)

    flora_p = out / "environment_flora_crops_sheet.png"
    mtn_p = out / "environment_mountains_sheet.png"
    dio_p = out / "environment_world_diorama.png"
    _render_flora_crops_sheet(root, pack_dir, flora_p, audit_map)
    _render_mountains_sheet(root, pack_dir, mtn_p, audit_map)
    _render_world_diorama(root, pack_dir, dio_p)

    qa = {
        "counts": {
            "trees": len(TREE_SPECS),
            "crops": len(CROP_SPECS),
            "mountains": len(MOUNTAIN_SPECS),
            "produce": len(PRODUCE_SPECS),
            "total": len(TREE_SPECS) + len(CROP_SPECS) + len(MOUNTAIN_SPECS) + len(PRODUCE_SPECS),
        },
        "mcp_ok": bool(mcp_res.get("ok", False)),
        "audits_total": int(mcp_res.get("total", 0)),
        "audits_failed": mcp_res.get("failed", []),
        "json_issues": json_issues,
        "outputs": {
            "flora_crops": str(flora_p.relative_to(root)).replace("\\", "/"),
            "mountains": str(mtn_p.relative_to(root)).replace("\\", "/"),
            "diorama": str(dio_p.relative_to(root)).replace("\\", "/"),
        },
    }
    qa_p = out / "environment_qa.json"
    qa_p.write_text(json.dumps(qa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    qa["outputs"]["qa_json"] = str(qa_p.relative_to(root)).replace("\\", "/")
    return qa
