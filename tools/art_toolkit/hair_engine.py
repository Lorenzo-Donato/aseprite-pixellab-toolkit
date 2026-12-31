"""Hair QA & Multi-Strand Overhaul Engine for Alikhann Art Toolkit.

Audits & revisits ALL existing live hair strips (`assets/characters/head/*_cab_*.png` — read-only!),
regenerates ALL 12 upgraded customization-pack hairs, generates 10 NEW intricate 3D z-buffered
hairstyles via `aseprite-mcp`'s `hair.py`, and renders 3 visual inspection sheets:
  - docs/art_reports/hair_before_after_sheet.png
  - docs/art_reports/hair_complex_catalog_sheet.png
  - docs/art_reports/hair_macro_closeup_sheet.png
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import customization_engine as ce

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

HS = 56
DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")

COMPLEX_HAIR_IDS = (
    "cab_tranca_coroa",
    "cab_valquiria",
    "cab_ondas_cascata",
    "cab_dreads_aneis",
    "cab_cavalheiro_longo",
    "cab_coque_trancado",
    "cab_cortado_selvagem",
    "cab_cacheados_volumosos",
    "cab_tranca_lateral_longa",
    "cab_pagem_runico",
)

HAIR_TINTS = (
    ("Mel", (152, 98, 52)),
    ("Loiro", (214, 174, 92)),
    ("Ruivo", (184, 76, 42)),
    ("Corvo", (64, 58, 74)),
)

ASYM_LIVE_HINTS = ("lateral", "tranca_lado", "franja_olho", "orelha_laco")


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


def _tint_hair(im: Image.Image, target_rgb: tuple[int, int, int]) -> Image.Image:
    tr, tg, tb = target_rgb
    out = im.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
                continue
            if r <= 34:
                px[x, y] = (max(14, tr // 5), max(10, tg // 5), max(14, tb // 5), 255)
            else:
                lum = r / 225.0
                px[x, y] = (
                    min(255, int(tr * lum * 1.15)),
                    min(255, int(tg * lum * 1.10)),
                    min(255, int(tb * lum * 1.05)),
                    255,
                )
    return out


def _crop_dir(strip: Image.Image, d: int) -> Image.Image:
    return strip.crop((d * HS, 0, (d + 1) * HS, HS))


def _compose_on_face(face_strip: Image.Image, hair_strip: Image.Image, d: int, tint_rgb: tuple[int, int, int] | None = None) -> Image.Image:
    cell = Image.new("RGBA", (HS, HS), (0, 0, 0, 0))
    cell.alpha_composite(_crop_dir(face_strip, d))
    hs = _tint_hair(hair_strip, tint_rgb) if tint_rgb is not None else hair_strip
    cell.alpha_composite(_crop_dir(hs, d))
    return cell


def _is_gray_name(name: str) -> bool:
    return not name.startswith("fungo_cab_")


def _is_asym_name(name: str) -> bool:
    return any(h in name for h in ASYM_LIVE_HINTS) or name in ("cab_tranca_lateral_longa", "cab_cortado_selvagem")


def _run_mcp_hair_pipeline(root: Path, pack_dir: Path) -> dict:
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe unavailable"}

    live_dir = root / "assets/characters/head"
    live_files = sorted(str(p) for p in live_dir.glob("*_cab_*.png")) if live_dir.is_dir() else []

    rev_live = pack_dir / "revisited_live"
    rev_pack = pack_dir / "revisited_pack"
    new_comp = pack_dir / "new_complex"
    for d in (rev_live, rev_pack, new_comp):
        d.mkdir(parents=True, exist_ok=True)

    # First generate the 12 revisited customization_engine hairs locally (pure Python)
    pack_hair_files: list[str] = []
    cust_hairs_dir = root / "art_src/aseprite/customization_pack/hairs"
    cust_hairs_dir.mkdir(parents=True, exist_ok=True)
    for hid in ce.NEW_HAIRS:
        him = ce.generate_hair_or_cap(hid)
        out_p = rev_pack / f"{hid}.png"
        him.save(out_p)
        him.save(cust_hairs_dir / f"{hid}.png")
        pack_hair_files.append(str(out_p))

    payload = {
        "live_files": live_files,
        "rev_live": str(rev_live),
        "pack_files": pack_hair_files,
        "rev_pack": str(rev_pack),
        "new_comp": str(new_comp),
        "complex_ids": list(COMPLEX_HAIR_IDS),
        "asym_hints": list(ASYM_LIVE_HINTS),
    }

    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import hair

cfg = json.loads({json.dumps(json.dumps(payload))})
rev_live = Path(cfg["rev_live"])
rev_pack = Path(cfg["rev_pack"])
new_comp = Path(cfg["new_comp"])
asym_hints = tuple(cfg["asym_hints"])

def is_gray(name): return not name.startswith("fungo_cab_")
def is_asym(name): return any(h in name for h in asym_hints) or name in ("cab_tranca_lateral_longa", "cab_cortado_selvagem")

async def main():
    live_results = []
    for i, fp in enumerate(cfg["live_files"]):
        p = Path(fp)
        stem = p.stem
        out_png = rev_live / p.name
        r = json.loads(await hair.enhance_hair_strands(
            str(p), str(out_png), strand_depth=0.68, add_crown_sheen=is_gray(stem),
            add_flyaways=True, clean_specks=True, check_grayscale=is_gray(stem),
            allow_asymmetric=is_asym(stem), overwrite=True,
        ))
        if i < 6 or stem in ("human_cab_liso", "human_cab_solto", "human_cab_coque", "human_cab_black", "human_cab_dreads", "isok_cab_juba"):
            await hair.enhance_hair_strands(
                str(p), str(rev_live / f"{{stem}}.aseprite"), strand_depth=0.68,
                add_crown_sheen=is_gray(stem), add_flyaways=True, clean_specks=True,
                check_grayscale=is_gray(stem), allow_asymmetric=is_asym(stem), overwrite=True,
            )
        live_results.append({{
            "name": stem,
            "before_score": r["before_score"],
            "after_score": r["after_score"],
            "delta_score": r["delta_score"],
            "before_flags": r["before_flags"],
            "after_flags": r["after_flags"],
            "ok": bool(r["ok"]),
        }})

    pack_results = []
    for fp in cfg["pack_files"]:
        p = Path(fp)
        stem = p.stem
        aud = json.loads(await hair.audit_hair_strip(str(p), check_grayscale=is_gray(stem), allow_asymmetric=is_asym(stem)))
        await hair.enhance_hair_strands(
            str(p), str(rev_pack / f"{{stem}}.aseprite"), strand_depth=0.35,
            add_crown_sheen=False, add_flyaways=False, clean_specks=True,
            check_grayscale=is_gray(stem), allow_asymmetric=is_asym(stem), overwrite=True,
        )
        pack_results.append({{
            "name": stem,
            "hair_score": aud["hair_score"],
            "valid": aud["valid"],
            "weirdness_flags": aud["weirdness_flags"],
        }})

    complex_results = []
    for sid in cfg["complex_ids"]:
        out_png = new_comp / f"{{sid}}.png"
        out_ase = new_comp / f"{{sid}}.aseprite"
        r = json.loads(await hair.generate_complex_hair(str(out_png), style_id=sid, overwrite=True))
        await hair.generate_complex_hair(str(out_ase), style_id=sid, overwrite=True)
        complex_results.append({{
            "name": sid,
            "hair_score": r["hair_score"],
            "valid": r["valid"],
            "weirdness_flags": r["weirdness_flags"],
        }})

    print(json.dumps({{
        "ok": all(x["ok"] for x in live_results) and all(x["valid"] for x in complex_results),
        "live": live_results,
        "pack": pack_results,
        "complex": complex_results,
    }}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], capture_output=True, text=True, timeout=240)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-400:]}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _render_before_after_sheet(root: Path, pack_dir: Path, out_path: Path, live_results: list[dict]) -> None:
    live_dir = root / "assets/characters/head"
    rev_live = pack_dir / "revisited_live"
    human_face = ce.generate_face_strip("humano", "f", "sereno")
    isok_face = ce.generate_face_strip("isok", "m", "severo")
    fungo_face = ce.generate_face_strip("fungo", "m", "sereno")

    # Pick top 8 largest-gain or classic legacy hairstyles to highlight side-by-side!
    ranked = sorted(live_results, key=lambda x: (-x["delta_score"], x["before_score"]))
    picked = ranked[:8]
    if not picked:
        picked = []

    W, H = 1360, 880
    canvas = Image.new("RGBA", (W, H), (20, 17, 26, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    avg_b = sum(x["before_score"] for x in live_results) / max(1, len(live_results))
    avg_a = sum(x["after_score"] for x in live_results) / max(1, len(live_results))
    dr.text((18, 10), "HAIR QA — Revisita dos Cabelos Existentes: Antes vs Depois (3x, sobre rostos reais)", fill=(244, 200, 104, 255), font=f_title)
    dr.text((18, 36), f"{len(live_results)} cabelos legados auditados & refinados  ·  Média hair_score: {avg_b:.1f} → {avg_a:.1f} (+{avg_a - avg_b:.1f})  ·  Fios direcionais + brilho na coroa + specks limpos", fill=(168, 224, 178, 255), font=f_sm)

    for idx, item in enumerate(picked):
        col, row = idx % 2, idx // 2
        bx0 = 18 + col * 668
        by0 = 68 + row * 196
        name = item["name"]
        dr.rectangle([bx0, by0, bx0 + 654, by0 + 184], fill=(34, 29, 44, 255), outline=(88, 72, 104, 255))
        dr.text((bx0 + 12, by0 + 8), f"{name}   |   Score: {item['before_score']:.1f} → {item['after_score']:.1f} ({item['delta_score']:+.1f})", fill=(244, 204, 118, 255), font=f_sub)
        flags_b = ", ".join(item["before_flags"]) if item["before_flags"] else "nenhum"
        flags_a = ", ".join(item["after_flags"]) if item["after_flags"] else "nenhum"
        dr.text((bx0 + 12, by0 + 162), f"Antes: [{flags_b}]  →  Depois: [{flags_a}]", fill=(192, 184, 172, 255), font=f_sm)

        face = fungo_face if name.startswith("fungo_") else (isok_face if name.startswith("isok_") else human_face)
        tint = None if name.startswith("fungo_") else (178, 108, 62)
        orig_p = live_dir / f"{name}.png"
        new_p = rev_live / f"{name}.png"
        if orig_p.is_file() and new_p.is_file():
            orig = Image.open(orig_p).convert("RGBA")
            new = Image.open(new_p).convert("RGBA")
            # Left pair: ANTES (S, N) | Right pair: DEPOIS (S, N)
            for tag, sh, ox_base, col_hdr in (("ANTES", orig, bx0 + 18, (214, 128, 124, 255)), ("DEPOIS", new, bx0 + 340, (142, 224, 158, 255))):
                dr.text((ox_base, by0 + 30), tag, fill=col_hdr, font=f_sm)
                for vi, di in enumerate((0, 4)):
                    tx = ox_base + vi * 144
                    ty = by0 + 46
                    dr.rectangle([tx, ty, tx + 114, ty + 112], fill=(46, 40, 56, 255), outline=(74, 64, 88, 255))
                    comp = _compose_on_face(face, sh, di, tint_rgb=tint).resize((112, 112), Image.Resampling.NEAREST)
                    canvas.alpha_composite(comp, (tx + 1, ty))
                    dr.text((tx + 118, ty + 48), DIRS_8[di], fill=(176, 168, 156, 255), font=f_sm)

    canvas.save(out_path, "PNG")


def _render_complex_catalog_sheet(pack_dir: Path, out_path: Path, complex_results: list[dict], pack_results: list[dict]) -> None:
    new_comp = pack_dir / "new_complex"
    rev_pack = pack_dir / "revisited_pack"
    face_f = ce.generate_face_strip("humano", "f", "sereno")
    face_m = ce.generate_face_strip("elfo", "m", "astuto")
    face_isok = ce.generate_face_strip("isok", "m", "sereno")
    face_fungo = ce.generate_face_strip("fungo", "m", "sereno")

    W, H = 1360, 1160
    canvas = Image.new("RGBA", (W, H), (20, 17, 26, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(11, bold=False)

    dr.text((18, 10), "CATÁLOGO DE CABELOS COMPLEXOS (10 Novos 3D z-buffer + 12 Revisitados — Fios, Tranças & Cachos)", fill=(244, 200, 104, 255), font=f_title)
    dr.text((18, 36), "Seção 1: 10 novos cabelos complexos (S, SE, E, N em 2x + 3 cores reais)  ·  Seção 2: 12 cabelos do pack revisitados com mechas e brilho", fill=(208, 198, 180, 255), font=f_sm)

    c_scores = {x["name"]: x["hair_score"] for x in complex_results}
    for idx, sid in enumerate(COMPLEX_HAIR_IDS):
        col, row = idx % 2, idx // 2
        bx0 = 18 + col * 668
        by0 = 64 + row * 150
        sc = c_scores.get(sid, 0.0)
        dr.rectangle([bx0, by0, bx0 + 654, by0 + 140], fill=(32, 28, 42, 255), outline=(92, 74, 108, 255))
        dr.text((bx0 + 10, by0 + 6), f"{sid}   (hair_score: {sc:.1f})", fill=(246, 208, 118, 255), font=f_sub)
        sp = new_comp / f"{sid}.png"
        if sp.is_file():
            strip = Image.open(sp).convert("RGBA")
            face = face_m if sid in ("cab_cavalheiro_longo", "cab_cortado_selvagem", "cab_dreads_aneis") else face_f
            # S, SE, E, N in Mel tint
            for vi, di in enumerate((0, 1, 2, 4)):
                tx = bx0 + 10 + vi * 94
                ty = by0 + 28
                dr.rectangle([tx, ty, tx + 88, ty + 88], fill=(44, 38, 54, 255))
                canvas.alpha_composite(_compose_on_face(face, strip, di, HAIR_TINTS[0][1]).resize((88, 88), Image.Resampling.NEAREST), (tx, ty))
                dr.text((tx + 36, ty + 90), DIRS_8[di], fill=(176, 168, 156, 255), font=f_sm)
            # 3 additional color tints in S (Loiro, Ruivo, Corvo)
            for ti, (tname, trgb) in enumerate(HAIR_TINTS[1:]):
                tx = bx0 + 394 + ti * 84
                ty = by0 + 28
                dr.rectangle([tx, ty, tx + 78, ty + 78], fill=(44, 38, 54, 255))
                canvas.alpha_composite(_compose_on_face(face, strip, 0, trgb).resize((78, 78), Image.Resampling.NEAREST), (tx, ty))
                dr.text((tx + 22, ty + 82), tname, fill=(192, 184, 172, 255), font=f_sm)

    # Section 2: 12 revisited customization_pack hairs (6x2 grid)
    py_base = 824
    dr.text((18, py_base), "12 Cabelos do Pack de Customização Revisitados (com mechas, tranças chevron & brilho na coroa):", fill=(244, 200, 104, 255), font=f_sub)
    p_scores = {x["name"]: x["hair_score"] for x in pack_results}
    for idx, hid in enumerate(ce.NEW_HAIRS):
        col, row = idx % 6, idx // 6
        bx0 = 18 + col * 222
        by0 = py_base + 24 + row * 150
        dr.rectangle([bx0, by0, bx0 + 214, by0 + 140], fill=(32, 28, 42, 255), outline=(78, 66, 94, 255))
        dr.text((bx0 + 6, by0 + 5), hid.replace("cab_", "").replace("isok_", "i:").replace("fungo_", "f:")[:20], fill=(238, 212, 168, 255), font=f_sm)
        dr.text((bx0 + 170, by0 + 5), f"{p_scores.get(hid, 0):.0f}", fill=(142, 224, 162, 255), font=f_sm)
        sp = rev_pack / f"{hid}.png"
        if sp.is_file():
            strip = Image.open(sp).convert("RGBA")
            face = face_fungo if hid.startswith("fungo_") else (face_isok if hid.startswith("isok_") else face_f)
            tint = None if hid.startswith("fungo_") else HAIR_TINTS[2][1]
            for vi, di in enumerate((0, 4)):
                tx = bx0 + 8 + vi * 102
                ty = by0 + 26
                dr.rectangle([tx, ty, tx + 94, ty + 94], fill=(44, 38, 54, 255))
                canvas.alpha_composite(_compose_on_face(face, strip, di, tint).resize((94, 94), Image.Resampling.NEAREST), (tx, ty))
                dr.text((tx + 40, ty + 96), DIRS_8[di], fill=(168, 160, 148, 255), font=f_sm)

    canvas.save(out_path, "PNG")


def _render_macro_closeup_sheet(root: Path, pack_dir: Path, out_path: Path) -> None:
    live_dir = root / "assets/characters/head"
    rev_live = pack_dir / "revisited_live"
    new_comp = pack_dir / "new_complex"

    W, H = 1360, 620
    canvas = Image.new("RGBA", (W, H), (18, 15, 24, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    dr.text((18, 10), "MACRO ZOOM 8x — Fios, Sulcos, Brilho Anisotrópico & Tranças Chevron (Escala Pixel-Perfect)", fill=(244, 200, 104, 255), font=f_title)
    dr.text((18, 36), "Comparação direta dos detalhes microscópicos de cabelo antes vs depois + 4 novos estilos complexos em zoom 8x", fill=(208, 198, 180, 255), font=f_sm)

    cards: list[tuple[str, Image.Image, tuple[int, int, int]]] = []
    for lbl, p, tint in (
        ("LEGADO: human_cab_solto (antes)", live_dir / "human_cab_solto.png", (184, 118, 62)),
        ("REVISITADO: human_cab_solto", rev_live / "human_cab_solto.png", (184, 118, 62)),
        ("NOVO: cab_tranca_coroa (fios+coroa)", new_comp / "cab_tranca_coroa.png", (214, 174, 92)),
        ("NOVO: cab_cacheados_volumosos", new_comp / "cab_cacheados_volumosos.png", (118, 72, 44)),
        ("NOVO: cab_valquiria (trança+rabo)", new_comp / "cab_valquiria.png", (184, 76, 42)),
        ("NOVO: cab_tranca_lateral_longa", new_comp / "cab_tranca_lateral_longa.png", (214, 174, 92)),
    ):
        if p.is_file():
            cards.append((lbl, _tint_hair(Image.open(p).convert("RGBA"), tint), tint))

    for i, (lbl, strip, _t) in enumerate(cards[:6]):
        col, row = i % 3, i // 3
        ox = 18 + col * 448
        oy = 68 + row * 268
        dr.rectangle([ox, oy, ox + 432, oy + 254], fill=(32, 27, 42, 255), outline=(92, 74, 108, 255))
        dr.text((ox + 10, oy + 8), lbl, fill=(244, 206, 118, 255), font=f_sub)
        for vi, di in enumerate((0, 4)):
            crop = _crop_dir(strip, di).crop((14, 8, 42, 36))  # 28x28 hair window at 7x zoom!
            tx = ox + 16 + vi * 206
            ty = oy + 32
            dr.rectangle([tx, ty, tx + 196, ty + 196], fill=(44, 38, 56, 255), outline=(74, 62, 88, 255))
            canvas.alpha_composite(crop.resize((196, 196), Image.Resampling.NEAREST), (tx, ty))
            dr.text((tx + 82, ty + 198), DIRS_8[di], fill=(184, 176, 166, 255), font=f_sm)

    canvas.save(out_path, "PNG")


def export_hair_overhaul(root: Path, dest_dir: Path) -> dict:
    """Copy revisited + new complex hair PNG strips into a target head dir (e.g. assets/characters/head)."""
    pack_dir = root / "art_src/aseprite/hair_overhaul"
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for sub in ("revisited_live", "revisited_pack", "new_complex"):
        sdir = pack_dir / sub
        if not sdir.is_dir():
            continue
        for png in sorted(sdir.glob("*.png")):
            shutil.copy2(png, dest_dir / png.name)
            copied.append(png.name)
    return {"dest": str(dest_dir), "copied_count": len(copied), "files": copied}


def run_hair_overhaul(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    pack_dir = root / "art_src/aseprite/hair_overhaul"

    res = _run_mcp_hair_pipeline(root, pack_dir) if run_mcp else {"ok": False, "live": [], "pack": [], "complex": []}
    live_r = res.get("live", [])
    pack_r = res.get("pack", [])
    comp_r = res.get("complex", [])

    ba_p = out / "hair_before_after_sheet.png"
    cat_p = out / "hair_complex_catalog_sheet.png"
    mac_p = out / "hair_macro_closeup_sheet.png"
    _render_before_after_sheet(root, pack_dir, ba_p, live_r)
    _render_complex_catalog_sheet(pack_dir, cat_p, comp_r, pack_r)
    _render_macro_closeup_sheet(root, pack_dir, mac_p)

    avg_b = round(sum(x["before_score"] for x in live_r) / max(1, len(live_r)), 2) if live_r else 0.0
    avg_a = round(sum(x["after_score"] for x in live_r) / max(1, len(live_r)), 2) if live_r else 0.0
    avg_pack = round(sum(x["hair_score"] for x in pack_r) / max(1, len(pack_r)), 2) if pack_r else 0.0
    avg_comp = round(sum(x["hair_score"] for x in comp_r) / max(1, len(comp_r)), 2) if comp_r else 0.0

    rep = {
        "counts": {
            "revisited_live": len(live_r),
            "revisited_pack": len(pack_r),
            "new_complex": len(comp_r),
            "total_hairs_covered": len(live_r) + len(pack_r) + len(comp_r),
        },
        "averages": {
            "live_before": avg_b,
            "live_after": avg_a,
            "live_delta": round(avg_a - avg_b, 2),
            "pack_revisited": avg_pack,
            "new_complex": avg_comp,
        },
        "mcp_ok": bool(res.get("ok", False)),
        "live": live_r,
        "pack": pack_r,
        "complex": comp_r,
        "outputs": {
            "pack_dir": str(pack_dir.relative_to(root)).replace("\\", "/"),
            "before_after_sheet": str(ba_p.relative_to(root)).replace("\\", "/"),
            "complex_catalog_sheet": str(cat_p.relative_to(root)).replace("\\", "/"),
            "macro_closeup_sheet": str(mac_p.relative_to(root)).replace("\\", "/"),
        },
    }
    (out / "hair_qa_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md = [
        "# Alikhann — Relatório de Hair QA & Revisita Completa",
        "",
        f"- **Cabelos legados auditados/refinados:** `{len(live_r)}` (média `{avg_b} → {avg_a}`, `+{avg_a - avg_b:.2f}`)",
        f"- **Cabelos do pack revisitados:** `{len(pack_r)}` (média `{avg_pack}`)",
        f"- **Novos cabelos complexos 3D:** `{len(comp_r)}` (média `{avg_comp}`)",
        f"- **Total coberto:** **`{len(live_r) + len(pack_r) + len(comp_r)}`**",
        "",
        "## Novos Cabelos Complexos 3D",
        "| Estilo | Score | Válido | Alertas |",
        "|---|---|---|---|",
    ]
    for c in comp_r:
        md.append(f"| `{c['name']}` | {c['hair_score']:.1f} | {'PASS' if c['valid'] else 'WARN'} | {', '.join(c['weirdness_flags']) or '—'} |")
    md.extend(["", "## Cabelos Legados (Top 10 Maiores Ganhos)", "| Cabelo | Antes | Depois | Delta | Alertas Anteriores |", "|---|---|---|---|---|"])
    for x in sorted(live_r, key=lambda r: -r["delta_score"])[:10]:
        md.append(f"| `{x['name']}` | {x['before_score']:.1f} | {x['after_score']:.1f} | {x['delta_score']:+.1f} | {', '.join(x['before_flags']) or '—'} |")
    (out / "hair_qa_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return rep
