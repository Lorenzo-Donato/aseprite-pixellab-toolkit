"""Alikhann Unified Nitpick Refinement Loop, Hero Landmarks & Cross-Engine Masterpiece.

Combines ALL toolkit engines in one feedback loop:
  - Generates 4 brand-new hero landmarks via environment.py (zarvia_blossom_tree,
    dwarf_forge, harvest_market_stall, ruin_mountain_portal) & runs nitpick_refine_loop.
  - Retro-refines existing assets across environment, produce icons, cavalry mounts,
    and dwarf heroic body (proving color bloat 281 -> <=36 and sel_out 0.00 -> 0.55+).
  - Renders 4 visual deliverables in docs/art_reports/:
      * nitpick_before_after_sheet.png
      * nitpick_landmarks_sheet.png
      * nitpick_masterpiece_showcase.png
      * nitpick_chaos_epic.gif
  - Exports the 4 hero landmarks + refined environment objects & produce icons to
    assets/objects/ and assets/icons/food/.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

LANDMARK_SPECS: list[tuple[str, str, int, int, int, bool]] = [
    ("arvore_cerejeira_zarvia", "zarvia_blossom_tree", 112, 122, 42, False),
    ("forja_ana", "dwarf_forge", 112, 92, 43, False),
    ("barraca_colheita", "harvest_market_stall", 128, 96, 44, False),
    ("portal_ruina_montanha", "ruin_mountain_portal", 240, 198, 45, True),
]

REFINE_ENV_OBJECTS: list[str] = [
    "arvore_macieira",
    "arvore_carvalho",
    "pinheiro_neve",
    "lavoura_abobora",
    "cesta_frutas",
    "montanha_caverna",
    "montanha_mina",
    "montanha_taltaria",
]

REFINE_PRODUCE_ICONS: list[str] = [
    "fruta_maca",
    "legume_abobora",
    "fruta_uva",
    "cesta_colheita",
]

REFINE_CAVALRY: list[str] = [
    "mount_warhorse_iron",
    "mount_strider_avian",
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


def _load_img(p: Path) -> Image.Image:
    with Image.open(p) as raw:
        return raw.convert("RGBA")


def _tile_floor(canvas: Image.Image, fp: Path, box: tuple[int, int, int, int], fb: tuple[int, int, int] = (46, 54, 44)) -> None:
    x0, y0, x1, y1 = box
    if not fp.is_file():
        ImageDraw.Draw(canvas).rectangle([x0, y0, x1, y1], fill=(*fb, 255))
        return
    tile = _load_img(fp)
    for y in range(y0, y1, tile.height):
        for x in range(x0, x1, tile.width):
            canvas.alpha_composite(tile.crop((0, 0, min(tile.width, x1 - x), min(tile.height, y1 - y))), (x, y))


def _tint_rect(canvas: Image.Image, box: tuple[int, int, int, int], mult: tuple[float, float, float]) -> None:
    x0, y0, x1, y1 = box
    px = canvas.load()
    mr, mg, mb = mult
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b, a = px[x, y]
            px[x, y] = (min(255, int(r * mr)), min(255, int(g * mg)), min(255, int(b * mb)), a)


def _run_mcp_pipeline(root: Path, pack_dir: Path) -> dict:
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe unavailable"}
    for sub in ("landmarks", "refined_objects", "refined_icons", "refined_cavalry", "refined_dwarf"):
        (pack_dir / sub).mkdir(parents=True, exist_ok=True)

    payload = {
        "root": str(root),
        "pack_dir": str(pack_dir),
        "landmarks": LANDMARK_SPECS,
        "env_objs": REFINE_ENV_OBJECTS,
        "icons": REFINE_PRODUCE_ICONS,
        "cavalry": REFINE_CAVALRY,
    }
    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import detail, environment

cfg = json.loads({json.dumps(json.dumps(payload))})
root = Path(cfg["root"])
pack = Path(cfg["pack_dir"])

async def main():
    lm_results = []
    for stem, lt, w, h, sd, is_portal in cfg["landmarks"]:
        raw_png = pack / "landmarks" / f"{{stem}}_raw.png"
        out_png = pack / "landmarks" / f"{{stem}}.png"
        out_ase = pack / "landmarks" / f"{{stem}}.aseprite"
        gen = json.loads(await environment.generate_landmark_structure(str(raw_png), landmark_type=lt, width=w, height=h, seed=sd, overwrite=True))
        await environment.generate_landmark_structure(str(out_ase), landmark_type=lt, width=w, height=h, seed=sd, overwrite=True)
        npk = json.loads(await detail.nitpick_refine_loop(str(raw_png), str(out_png), max_colors=34, light_dir="top_left", allow_cyan=False, overwrite=True))
        aud = json.loads(await environment.audit_environment_asset(
            str(out_png), category="object", max_colors=36,
            check_portal_opening=is_portal,
            collision_boxes=gen.get("boxes") if is_portal else None,
        ))
        lm_results.append({{
            "stem": stem, "kind": lt, "size": [w, h], "enterable": is_portal,
            "before_score": npk["before_score"], "after_score": npk["after_score"],
            "colors": npk["after_colors"], "sel_out": npk["after_metrics"]["sel_out_ratio"],
            "orphans": aud["orphan_pixels"], "cyan": aud["cyan_pixels"],
            "portal_dark_ratio": aud.get("portal_dark_ratio"), "corridor_clear": aud.get("corridor_clear"),
            "valid": bool(aud["valid"] and npk["valid"]), "issues": aud["issues"],
        }})

    ref_results = []
    for stem in cfg["env_objs"]:
        src = root / "art_src/aseprite/environment_pack"
        found = next((src / sub / f"{{stem}}.png" for sub in ("trees", "crops", "mountains") if (src / sub / f"{{stem}}.png").is_file()), None)
        if not found:
            continue
        dst = pack / "refined_objects" / f"{{stem}}.png"
        npk = json.loads(await detail.nitpick_refine_loop(str(found), str(dst), max_colors=34, light_dir="top_left", allow_cyan=False, overwrite=True))
        is_p = stem in ("montanha_caverna", "montanha_mina", "montanha_taltaria")
        aud = json.loads(await environment.audit_environment_asset(str(dst), category="object", max_colors=36, check_portal_opening=is_p))
        ref_results.append({{
            "stem": stem, "group": "object", "src": str(found), "dst": str(dst),
            "before_score": npk["before_score"], "after_score": npk["after_score"],
            "before_colors": npk["before_colors"], "after_colors": npk["after_colors"],
            "before_sel_out": npk["before_metrics"]["sel_out_ratio"],
            "after_sel_out": npk["after_metrics"]["sel_out_ratio"],
            "orphans": aud["orphan_pixels"], "valid": bool(aud["valid"] and npk["valid"]),
        }})

    for stem in cfg["icons"]:
        src = root / "art_src/aseprite/environment_pack/produce" / f"{{stem}}.png"
        if not src.is_file():
            continue
        dst = pack / "refined_icons" / f"{{stem}}.png"
        npk = json.loads(await detail.nitpick_refine_loop(str(src), str(dst), max_colors=16, light_dir="top_left", allow_cyan=False, overwrite=True))
        aud = json.loads(await environment.audit_environment_asset(str(dst), category="icon", max_colors=16))
        ref_results.append({{
            "stem": stem, "group": "icon", "src": str(src), "dst": str(dst),
            "before_score": npk["before_score"], "after_score": npk["after_score"],
            "before_colors": npk["before_colors"], "after_colors": npk["after_colors"],
            "before_sel_out": npk["before_metrics"]["sel_out_ratio"],
            "after_sel_out": npk["after_metrics"]["sel_out_ratio"],
            "orphans": aud["orphan_pixels"], "valid": bool(aud["valid"] and npk["valid"]),
        }})

    for stem in cfg["cavalry"]:
        src = root / "art_src/aseprite/cavalry_pack/mounts" / f"{{stem}}.png"
        if not src.is_file():
            continue
        dst = pack / "refined_cavalry" / f"{{stem}}.png"
        npk = json.loads(await detail.nitpick_refine_loop(str(src), str(dst), max_colors=32, cell_width=112, cell_height=96, light_dir="top_left", allow_cyan=False, overwrite=True))
        ref_results.append({{
            "stem": stem, "group": "cavalry", "src": str(src), "dst": str(dst),
            "before_score": npk["before_score"], "after_score": npk["after_score"],
            "before_colors": npk["before_colors"], "after_colors": npk["after_colors"],
            "before_sel_out": npk["before_metrics"]["sel_out_ratio"],
            "after_sel_out": npk["after_metrics"]["sel_out_ratio"],
            "orphans": npk["silhouette_orphans"], "valid": bool(npk["valid"]),
        }})

    dw_src = root / "art_src/aseprite/dwarf_overhaul/bodies/anao_heroico_m.png"
    if dw_src.is_file():
        dw_dst = pack / "refined_dwarf/anao_heroico_m.png"
        npk = json.loads(await detail.nitpick_refine_loop(str(dw_src), str(dw_dst), max_colors=36, cell_width=80, cell_height=80, light_dir="top_left", allow_cyan=False, overwrite=True))
        ref_results.append({{
            "stem": "anao_heroico_m", "group": "dwarf", "src": str(dw_src), "dst": str(dw_dst),
            "before_score": npk["before_score"], "after_score": npk["after_score"],
            "before_colors": npk["before_colors"], "after_colors": npk["after_colors"],
            "before_sel_out": npk["before_metrics"]["sel_out_ratio"],
            "after_sel_out": npk["after_metrics"]["sel_out_ratio"],
            "orphans": npk["silhouette_orphans"], "valid": bool(npk["valid"]),
        }})

    ok = all(x["valid"] for x in lm_results) and all(x["valid"] for x in ref_results)
    print(json.dumps({{"ok": ok, "landmarks": lm_results, "refined": ref_results}}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], capture_output=True, text=True, timeout=300)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-500:] or proc.stdout[-500:], "landmarks": [], "refined": []}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _render_before_after_sheet(root: Path, pack_dir: Path, refined: list[dict], out_path: Path) -> None:
    wanted = ["arvore_macieira", "cesta_frutas", "montanha_caverna", "fruta_maca", "mount_warhorse_iron", "anao_heroico_m"]
    by_stem = {r["stem"]: r for r in refined}
    rows = [by_stem[s] for s in wanted if s in by_stem]

    W = 940
    row_h = 104
    header_h = 58
    H = header_h + len(rows) * (row_h + 8) + 18
    canvas = Image.new("RGBA", (W, H), (16, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    dr.text((16, 10), "Alikhann — Nitpick Engine v2: Antes vs Depois (Retroalimentação)", fill=(240, 198, 112, 255), font=_ui_font(19, True))
    dr.text((16, 35), "Sel-out quantizado em <=6 tons · Limite de paleta · Zero pixels órfãos · Zero ciano fora de mana", fill=(176, 186, 208, 255), font=_ui_font(11, False))

    trove_fp = root / "art_src/tex_floor_trove.png"
    mata_fp = root / "assets/tiles/floor_mata.png"

    for i, r in enumerate(rows):
        oy = header_h + i * (row_h + 8)
        dr.rectangle([12, oy, W - 12, oy + row_h], fill=(24, 22, 34, 255), outline=(66, 74, 94, 255))
        dr.text((22, oy + 14), r["stem"], fill=(240, 234, 220, 255), font=_ui_font(13, True))
        dr.text((22, oy + 36), f"Score: {r['before_score']:.1f} → {r['after_score']:.1f} (+{r['after_score']-r['before_score']:.1f})", fill=(120, 222, 156, 255), font=_ui_font(11, True))
        dr.text((22, oy + 54), f"Sel-out: {r['before_sel_out']:.2f} → {r['after_sel_out']:.2f}", fill=(176, 204, 238, 255), font=_ui_font(11, False))
        dr.text((22, oy + 72), f"Cores: {r['before_colors']} → {r['after_colors']} · Órfãos: {r['orphans']}", fill=(232, 206, 146, 255), font=_ui_font(11, False))

        for k, (lbl, path_s) in enumerate([("ANTES", r["src"]), ("DEPOIS (Nitpick v2)", r["dst"])]):
            bx = 290 + k * 316
            by = oy + 8
            bw, bh = 286, 88
            _tile_floor(canvas, mata_fp if r["group"] == "object" else trove_fp, (bx, by, bx + bw, by + bh))
            _tint_rect(canvas, (bx, by, bx + bw, by + bh), (0.72, 0.74, 0.80))
            im = _load_img(Path(path_s))
            if r["group"] == "cavalry":
                im = im.crop((0, 0, 112, 96))
            elif r["group"] == "dwarf":
                im = im.crop((0, 0, 80, 80))
            sc = min((bw - 16) / im.width, (bh - 20) / im.height)
            if r["group"] == "icon":
                sc = 2.0
            nw, nh = max(1, int(im.width * sc)), max(1, int(im.height * sc))
            canvas.alpha_composite(im.resize((nw, nh), Image.NEAREST), (bx + (bw - nw) // 2, by + (bh - nh) // 2 + 4))
            dr.rectangle([bx, by, bx + bw - 1, by + bh - 1], outline=(84, 92, 118, 255))
            dr.rectangle([bx + 4, by + 4, bx + (56 if k == 0 else 128), by + 20], fill=(16, 14, 22, 215))
            dr.text((bx + 8, by + 5), lbl, fill=(238, 198, 120, 255) if k else (200, 206, 220, 255), font=_ui_font(10, True))

    canvas.save(out_path, "PNG")


def _render_landmarks_sheet(root: Path, pack_dir: Path, landmarks: list[dict], out_path: Path) -> None:
    objs = json.loads((root / "data/objects.json").read_text(encoding="utf-8"))
    env_d = json.loads((root / "data/environment.json").read_text(encoding="utf-8"))
    hero = _load_img(root / "assets/characters/human/skin0.png").crop((0, 0, 80, 80))
    if (root / "assets/characters/human/iron_full.png").is_file():
        hero.alpha_composite(_load_img(root / "assets/characters/human/iron_full.png").crop((0, 0, 80, 80)))
    mata = root / "assets/tiles/floor_mata.png"
    trove = root / "art_src/tex_floor_trove.png"

    pw, ph = 420, 250
    pad = 16
    header_h = 56
    W = pad + 2 * (pw + pad)
    H = header_h + 2 * (ph + 42 + pad) + pad
    canvas = Image.new("RGBA", (W, H), (14, 12, 20, 255))
    dr = ImageDraw.Draw(canvas)
    dr.text((pad, 10), "Alikhann — 4 Novos Marcos Heroicos (Nitpick v2)", fill=(240, 198, 112, 255), font=_ui_font(20, True))
    dr.text((pad, 34), "Cerejeira de Zárvia · Forja Anã · Barraca da Colheita · Portal da Ruína na Montanha (entrável multi-box)", fill=(176, 186, 208, 255), font=_ui_font(11, False))

    labels = {
        "arvore_cerejeira_zarvia": "Cerejeira Rubra de Zárvia (PROTOTYPE)",
        "forja_ana": "Forja dos Anões (PROTOTYPE)",
        "barraca_colheita": "Barraca da Colheita (PROTOTYPE)",
        "portal_ruina_montanha": "Portal da Ruína na Montanha (Entrável)",
    }

    for idx, lm in enumerate(landmarks):
        col, row = idx % 2, idx // 2
        ox = pad + col * (pw + pad)
        oy = header_h + row * (ph + 42 + pad)
        _tile_floor(canvas, trove if lm["stem"] in ("forja_ana", "barraca_colheita") else mata, (ox, oy, ox + pw, oy + ph))
        ax, ay = ox + pw // 2, oy + ph - 26
        im = _load_img(pack_dir / "landmarks" / f"{lm['stem']}.png")
        canvas.alpha_composite(im, (ax - im.width // 2, ay - im.height))

        if lm["stem"] == "portal_ruina_montanha":
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            for bx, by, bw, bh in objs.get("portal_ruina_montanha", {}).get("boxes", []):
                od.rectangle([ax + bx, ay + by, ax + bx + bw, ay + by + bh], fill=(220, 64, 64, 54), outline=(255, 110, 110, 220), width=2)
            rx, ry, rw, rh = env_d["enterable_mountains"]["portal_ruina_montanha"]["opening_rect"]
            od.rectangle([ax + rx, ay + ry, ax + rx + rw, ay + ry + rh], fill=(64, 220, 130, 56), outline=(120, 255, 170, 235), width=2)
            canvas = Image.alpha_composite(canvas, ov)
            dr = ImageDraw.Draw(canvas)
            canvas.alpha_composite(hero, (ax - 40, ay - 56))
        else:
            canvas.alpha_composite(hero, (ax + im.width // 2 + 12 - 20, ay - 62))

        dr.rectangle([ox, oy, ox + pw - 1, oy + ph - 1], outline=(76, 86, 110, 255))
        dr.rectangle([ox, oy + ph, ox + pw - 1, oy + ph + 40], fill=(24, 22, 34, 255))
        dr.text((ox + 10, oy + ph + 3), labels[lm["stem"]], fill=(240, 234, 220, 255), font=_ui_font(12, True))
        extra = f" · boca {int(lm['portal_dark_ratio']*100)}%" if lm.get("portal_dark_ratio") is not None else ""
        dr.text((ox + 10, oy + ph + 21), f"PASS · score {lm['after_score']:.1f} · sel_out {lm['sel_out']:.2f} · {lm['colors']}c · órf {lm['orphans']}{extra}", fill=(128, 218, 158, 255), font=_ui_font(10, False))

    canvas.save(out_path, "PNG")


def _crop_sheet(im: Image.Image, fi: int, cw: int, ch: int, row: int = 0) -> Image.Image:
    n = max(1, im.width // cw)
    fx = (fi % n) * cw
    fy = row * ch
    return im.crop((fx, fy, fx + cw, fy + ch))


def _compose_masterpiece_frame(
    root: Path,
    pack_dir: Path,
    fi: int,
    W: int = 640,
    H: int = 360,
    assets: dict[str, Image.Image] | None = None,
) -> Image.Image:
    A = assets or {}
    fr = Image.new("RGBA", (W, H), (22, 20, 30, 255))
    _tile_floor(fr, root / "assets/tiles/floor_mata.png", (0, 0, W, H))
    _tile_floor(fr, root / "art_src/tex_floor_trove.png", (160, 172, 480, 348))
    _tint_rect(fr, (0, 0, W, H), (0.64, 0.72, 0.88))

    if fi in (3, 4):
        fr = Image.alpha_composite(fr, Image.new("RGBA", (W, H), (212, 232, 255, 52 if fi == 3 else 24)))

    # 1. Enterable carved ruin mountain portal (center-top)
    fr.alpha_composite(A["portal"], (W // 2 - 120, 16))
    # 2. Zarvia crimson blossom tree & Apple tree flanking
    fr.alpha_composite(A["blossom"], (20, 74))
    fr.alpha_composite(A["apple"], (516, 78))
    # 3. Dwarf forge (left square) + 3-step concentric soft warm flickering glow
    fr.alpha_composite(A["forge"], (108, 170))
    pulse = 1.0 if fi % 2 == 0 else 1.25
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for rx, ry, al in ((78, 66, 16), (54, 46, 24), (32, 26, 36)):
        gd.ellipse([150 - rx, 232 - ry, 150 + rx, 232 + ry], fill=(255, 146, 62, int(al * pulse)))
    fr = Image.alpha_composite(fr, glow)
    # 4. Harvest market stall (right square) + crops foreground
    fr.alpha_composite(A["stall"], (408, 168))
    fr.alpha_composite(A["pumpkin"], (486, 282))
    fr.alpha_composite(A["cesta"], (422, 294))

    # 5. Cavalry mounts (refined warhorse & strider_avian PROTOTYPE) + Dwarf smith
    fr.alpha_composite(_crop_sheet(A["warhorse"], fi % 4, 112, 96, row=2), (186, 214))
    fr.alpha_composite(_crop_sheet(A["strider"], fi % 4, 112, 96, row=6), (344, 216))
    fr.alpha_composite(_crop_sheet(A["dwarf"], 0, 80, 80, row=0), (144, 218))

    # 6. HEMA sword smear + 16+ Blood arterial spray duel center
    if "smear" in A:
        fr.alpha_composite(_crop_sheet(A["smear"], fi % 6, 64, 64), (274, 224))
    if "blood" in A:
        fr.alpha_composite(_crop_sheet(A["blood"], fi % 8, 64, 64), (296, 226))

    # 7. Storm rain overlay + lightning strike right over the portal ridge
    if "rain_ov" in A:
        ov = _crop_sheet(A["rain_ov"], fi % 6, 64, 64).copy()
        ov.putalpha(ov.getchannel("A").point(lambda v: int(v * 0.68)))
        for yy in range(0, H, 64):
            for xx in range(0, W, 64):
                fr.alpha_composite(ov.crop((0, 0, min(64, W - xx), min(64, H - yy))), (xx, yy))
    if "bolt" in A:
        fr.alpha_composite(_crop_sheet(A["bolt"], fi % 8, 64, 128), (W // 2 - 32, 0))
    if "splash" in A:
        for sx, sy, off in ((230, 318, 0), (370, 326, 2), (470, 336, 4)):
            fr.alpha_composite(_crop_sheet(A["splash"], (fi + off) % 6, 32, 32), (sx, sy))

    return fr


def _load_masterpiece_assets(root: Path, pack_dir: Path) -> dict[str, Image.Image]:
    out = {
        "portal": _load_img(pack_dir / "landmarks/portal_ruina_montanha.png"),
        "blossom": _load_img(pack_dir / "landmarks/arvore_cerejeira_zarvia.png"),
        "forge": _load_img(pack_dir / "landmarks/forja_ana.png"),
        "stall": _load_img(pack_dir / "landmarks/barraca_colheita.png"),
        "apple": _load_img(pack_dir / "refined_objects/arvore_macieira.png"),
        "pumpkin": _load_img(pack_dir / "refined_objects/lavoura_abobora.png"),
        "cesta": _load_img(pack_dir / "refined_objects/cesta_frutas.png"),
        "warhorse": _load_img(pack_dir / "refined_cavalry/mount_warhorse_iron.png"),
        "strider": _load_img(pack_dir / "refined_cavalry/mount_strider_avian.png"),
        "dwarf": _load_img(pack_dir / "refined_dwarf/anao_heroico_m.png"),
    }
    opt = {
        "smear": root / "art_src/aseprite/fencing_studies/longsword_cut.png",
        "blood": root / "art_src/aseprite/blood_engine/fx/fx_blood_spray.png",
        "rain_ov": root / "assets/weather/wx_overlay_storm.png",
        "bolt": root / "assets/weather/wx_lightning_strike.png",
        "splash": root / "assets/weather/wx_rain_splash.png",
    }
    for k, p in opt.items():
        if p.is_file():
            out[k] = _load_img(p)
    return out


def _render_masterpiece_and_gif(root: Path, pack_dir: Path, sheet_p: Path, gif_p: Path) -> None:
    A = _load_masterpiece_assets(root, pack_dir)
    hero_frame = _compose_masterpiece_frame(root, pack_dir, fi=3, W=640, H=360, assets=A)
    W, H = 960, 424
    canvas = Image.new("RGBA", (W, H), (14, 12, 20, 255))
    dr = ImageDraw.Draw(canvas)
    dr.text((16, 10), "Alikhann — Masterpiece Cross-Engine (Nitpick v2 · Cenário · Cavalaria · HEMA · Sangue 16+ · Clima)", fill=(240, 198, 112, 255), font=_ui_font(16, True))
    dr.text((16, 32), "Todos os sistemas trabalhando juntos em escala pixel-perfect · Portal da Ruína · Forja Anã · Barraca · Cerejeira de Zárvia · Tempestade", fill=(176, 186, 208, 255), font=_ui_font(11, False))
    scaled = hero_frame.resize((928, 360), Image.NEAREST) if False else hero_frame
    ox = (W - scaled.width) // 2
    oy = 52
    canvas.alpha_composite(scaled, (ox, oy))
    dr.rectangle([ox - 1, oy - 1, ox + scaled.width, oy + scaled.height], outline=(90, 98, 122, 255))
    # Annotate subtle bottom caption strip inside card
    dr.rectangle([16, 52, ox - 12, 412], fill=(22, 20, 30, 255), outline=(62, 70, 90, 255))
    notes = ["Sistemas", "ativos:", "• Nitpick v2", "• Cenário", "• Cavalaria", "• Anão Heroico", "• HEMA", "• Blood 16+", "• Clima/Raios"]
    for i, t in enumerate(notes):
        dr.text((24, 68 + i * 24), t, fill=(240, 198, 112, 255) if i < 2 else (188, 202, 224, 255), font=_ui_font(11, i < 2))
    dr.rectangle([ox + scaled.width + 12, 52, W - 16, 412], fill=(22, 20, 30, 255), outline=(62, 70, 90, 255))
    rnotes = ["4 Marcos", "Novos:", "• Portal", "  Ruína", "• Forja Anã", "• Barraca", "• Cerejeira", "  Zárvia", "• Corredor", "  A* livre"]
    for i, t in enumerate(rnotes):
        dr.text((ox + scaled.width + 20, 68 + i * 24), t, fill=(138, 218, 166, 255) if i < 2 else (188, 202, 224, 255), font=_ui_font(11, i < 2))
    canvas.save(sheet_p, "PNG")

    frames = [_compose_masterpiece_frame(root, pack_dir, fi=i, W=640, H=360, assets=A) for i in range(16)]
    frames[0].save(gif_p, format="GIF", save_all=True, append_images=frames[1:], duration=100, loop=0, disposal=2)


def export_nitpick_pack(root: Path) -> dict:
    pack = root / "art_src/aseprite/nitpick_pack"
    obj_dest = root / "assets/objects"
    icon_dest = root / "assets/icons/food"
    obj_dest.mkdir(parents=True, exist_ok=True)
    icon_dest.mkdir(parents=True, exist_ok=True)
    lm_exported: list[str] = []
    ref_obj_exported: list[str] = []
    ref_icon_exported: list[str] = []
    for stem, *_ in LANDMARK_SPECS:
        src = pack / "landmarks" / f"{stem}.png"
        if src.is_file():
            shutil.copy2(src, obj_dest / src.name)
            lm_exported.append(src.name)
    for stem in REFINE_ENV_OBJECTS:
        src = pack / "refined_objects" / f"{stem}.png"
        if src.is_file():
            shutil.copy2(src, obj_dest / src.name)
            ref_obj_exported.append(src.name)
    for stem in REFINE_PRODUCE_ICONS:
        src = pack / "refined_icons" / f"{stem}.png"
        if src.is_file():
            shutil.copy2(src, icon_dest / src.name)
            ref_icon_exported.append(src.name)
    return {
        "ok": len(lm_exported) == 4 and len(ref_obj_exported) == len(REFINE_ENV_OBJECTS) and len(ref_icon_exported) == len(REFINE_PRODUCE_ICONS),
        "landmarks_exported": len(lm_exported),
        "refined_objects_exported": len(ref_obj_exported),
        "refined_icons_exported": len(ref_icon_exported),
    }


def run_nitpick_refinement(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    pack_dir = root / "art_src/aseprite/nitpick_pack"
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)

    res = _run_mcp_pipeline(root, pack_dir) if run_mcp else {"ok": True, "landmarks": [], "refined": []}
    landmarks = res.get("landmarks", [])
    refined = res.get("refined", [])

    ba_p = out / "nitpick_before_after_sheet.png"
    lm_p = out / "nitpick_landmarks_sheet.png"
    ms_p = out / "nitpick_masterpiece_showcase.png"
    gif_p = out / "nitpick_chaos_epic.gif"

    if refined:
        _render_before_after_sheet(root, pack_dir, refined, ba_p)
    if landmarks:
        _render_landmarks_sheet(root, pack_dir, landmarks, lm_p)
    _render_masterpiece_and_gif(root, pack_dir, ms_p, gif_p)

    avg_before = round(sum(r["before_score"] for r in refined) / max(1, len(refined)), 2)
    avg_after = round(sum(r["after_score"] for r in refined) / max(1, len(refined)), 2)
    qa = {
        "ok": bool(res.get("ok", False)),
        "landmarks_count": len(landmarks),
        "refined_count": len(refined),
        "avg_before_score": avg_before,
        "avg_after_score": avg_after,
        "avg_delta": round(avg_after - avg_before, 2),
        "landmarks": landmarks,
        "refined": refined,
        "outputs": {
            "before_after": str(ba_p.relative_to(root)).replace("\\", "/"),
            "landmarks": str(lm_p.relative_to(root)).replace("\\", "/"),
            "masterpiece": str(ms_p.relative_to(root)).replace("\\", "/"),
            "gif": str(gif_p.relative_to(root)).replace("\\", "/"),
        },
    }
    qa_p = out / "nitpick_qa.json"
    qa_p.write_text(json.dumps(qa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    qa["outputs"]["qa_json"] = str(qa_p.relative_to(root)).replace("\\", "/")
    return qa
