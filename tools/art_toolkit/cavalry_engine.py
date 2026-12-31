"""Cavalry, Mounts & Stables Engine for Alikhann Art Toolkit.

Builds & audits the complete mounted-combat and stable art pack in `art_src/aseprite/cavalry_pack/`
via `aseprite-mcp`'s `cavalry.py`:
  - 4 mounts (Warhorse Destrier iron, Courser leather, Mountain Pony, Strider Avian PROTOTYPE)
  - 5 multi-species pelvis-anchored mounted riders (Human, Elf, Heroic Dwarf, Halfling, Kobold)
  - 5 medieval stable props (hitching_post, water_trough, hay_bale, saddle_rack, stall_gate)
Renders 3 high-resolution inspection sheets + 1 looping animated GIF in `docs/art_reports/`:
  - cavalry_mounts_turnaround_sheet.png
  - cavalry_multi_species_fit_sheet.png
  - cavalry_stables_diorama_sheet.png
  - cavalry_gaits_demo.gif
Emits `docs/art_reports/cavalry_sockets.json` and `docs/art_reports/cavalry_qa.json`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

CW, CH = 112, 96
DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")

MOUNT_SPECS = [
    ("mount_warhorse_iron", "warhorse", "gallop", "iron", "bay"),
    ("mount_warhorse_idle", "warhorse", "idle", "iron", "black"),
    ("mount_courser_leather", "warhorse", "trot", "leather", "dapple_gray"),
    ("mount_mountain_pony", "mountain_pony", "gallop", "leather", "chestnut"),
    ("mount_strider_avian", "strider_avian", "gallop", "leather", "ochre_gold"),
    ("mount_strider_idle", "strider_avian", "idle", "none", "forest_moss"),
]

RIDER_SPECS = [
    ("rider_humano_warhorse_lance", "warhorse", "humano", "charge", "iron", "bay", "lance"),
    ("rider_elfo_strider_bow", "strider_avian", "elfo", "gallop", "leather", "ochre_gold", "bow"),
    ("rider_anao_pony_axe", "mountain_pony", "dwarf_heroic_m", "charge", "iron", "chestnut", "axe"),
    ("rider_halfling_strider_none", "strider_avian", "halfling", "trot", "none", "forest_moss", "none"),
    ("rider_kobold_warhorse_saber", "warhorse", "kobold", "gallop", "iron", "black", "saber"),
]

STABLE_PROPS = ("hitching_post", "water_trough", "hay_bale", "saddle_rack", "stall_gate")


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


def _tile_floor(canvas: Image.Image, floor_path: Path, box: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = box
    if not floor_path.is_file():
        ImageDraw.Draw(canvas).rectangle([x0, y0, x1, y1], fill=(42, 38, 46, 255))
        return
    with Image.open(floor_path) as raw:
        tile = raw.convert("RGBA")
    for y in range(y0, y1, tile.height):
        for x in range(x0, x1, tile.width):
            crop = tile.crop((0, 0, min(tile.width, x1 - x), min(tile.height, y1 - y)))
            canvas.alpha_composite(crop, (x, y))


def _crop(sheet: Image.Image, fi: int, di: int, cw: int = CW, ch: int = CH) -> Image.Image:
    return sheet.crop((fi * cw, di * ch, (fi + 1) * cw, (di + 1) * ch))


def _run_mcp_cavalry_pack(pack_dir: Path) -> dict:
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe unavailable"}
    m_dir = pack_dir / "mounts"
    r_dir = pack_dir / "riders"
    s_dir = pack_dir / "stables"
    for d in (m_dir, r_dir, s_dir):
        d.mkdir(parents=True, exist_ok=True)

    payload = {
        "m_dir": str(m_dir),
        "r_dir": str(r_dir),
        "s_dir": str(s_dir),
        "mounts": MOUNT_SPECS,
        "riders": RIDER_SPECS,
        "props": list(STABLE_PROPS),
    }

    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import cavalry

cfg = json.loads({json.dumps(json.dumps(payload))})
m_dir, r_dir, s_dir = Path(cfg["m_dir"]), Path(cfg["r_dir"]), Path(cfg["s_dir"])

async def main():
    sockets_out = {{}}
    m_res = []
    for stem, mt, gait, bard, coat in cfg["mounts"]:
        png = m_dir / f"{{stem}}.png"
        ase = m_dir / f"{{stem}}.aseprite"
        rm = json.loads(await cavalry.generate_mount_rig_sheet(str(png), mount_type=mt, gait=gait, barding=bard, coat=coat, frames=6, directions=8, overwrite=True))
        await cavalry.generate_mount_rig_sheet(str(ase), mount_type=mt, gait=gait, barding=bard, coat=coat, frames=6, directions=8, overwrite=True)
        sockets_out[stem] = {{"mount_type": mt, "gait": gait, "frames": 6, "cell": [112, 96], "sockets": rm["sockets"]}}
        m_res.append({{"name": stem, "valid": rm["audit"]["valid"], "colors": rm["audit"]["metrics"]["unique_colors"], "issues": rm["audit"]["issues"]}})

    r_res = []
    for stem, mt, sp, gait, bard, coat, wep in cfg["riders"]:
        png = r_dir / f"{{stem}}.png"
        ase = r_dir / f"{{stem}}.aseprite"
        rr = json.loads(await cavalry.compose_mounted_rider(str(png), mount_type=mt, species=sp, gait=gait, barding=bard, coat=coat, weapon=wep, frames=6, directions=8, overwrite=True))
        await cavalry.compose_mounted_rider(str(ase), mount_type=mt, species=sp, gait=gait, barding=bard, coat=coat, weapon=wep, frames=6, directions=8, overwrite=True)
        r_res.append({{"name": stem, "species": sp, "mount": mt, "fit": rr["fit_report"], "valid": rr["audit"]["valid"], "issues": rr["audit"]["issues"]}})

    p_res = []
    for pt in cfg["props"]:
        png = s_dir / f"stable_{{pt}}.png"
        ase = s_dir / f"stable_{{pt}}.aseprite"
        rp = json.loads(await cavalry.generate_stable_prop(str(png), prop_type=pt, overwrite=True))
        await cavalry.generate_stable_prop(str(ase), prop_type=pt, overwrite=True)
        p_res.append({{"name": pt, "ok": rp["ok"], "colors": rp["unique_colors"]}})

    print(json.dumps({{
        "ok": all(x["valid"] for x in m_res) and all(x["valid"] for x in r_res) and all(x["ok"] for x in p_res),
        "mounts": m_res,
        "riders": r_res,
        "props": p_res,
        "sockets": sockets_out,
    }}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], capture_output=True, text=True, timeout=240)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-400:]}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _render_turnaround_sheet(root: Path, pack_dir: Path, out_path: Path, sockets_map: dict) -> None:
    m_dir = pack_dir / "mounts"
    floor_p = root / "art_src/tex_floor_trove.png"
    rows = [
        ("DESTRIER DE GUERRA (Iron)\nmount_warhorse_iron", "mount_warhorse_iron"),
        ("COURSER (Couro / Trote)\nmount_courser_leather", "mount_courser_leather"),
        ("PÔNEI DE MONTANHA\nmount_mountain_pony", "mount_mountain_pony"),
        ("CORREDOR PLUMADO (PROTOTYPE)\nstrider_avian — Chocobo/Peco-Peco", "mount_strider_avian"),
    ]
    views = (0, 1, 2, 3, 4, 5, 6, 7)  # ALL 8 DIRECTIONS: S, SE, E, NE, N, NW, W, SW
    scale = 2
    tw, th = CW * scale, CH * scale
    W = 240 + len(views) * (tw + 6) + 18
    H = 74 + len(rows) * (th + 20) + 18
    canvas = Image.new("RGBA", (W, H), (20, 17, 26, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    dr.text((18, 10), "CAVALARIA & MONTARIAS — Turnaround COMPLETO nas 8 Direções (S / SE / E / NE / N / NW / W / SW, 2x) com Sockets", fill=(244, 200, 104, 255), font=f_title)
    dr.text((18, 36), "Legenda:  ● Dourado = sela (pelve)   ● Ciano = estribo   ● Vermelho = rédeas/freio   — Linha = feet_y (84)   |   SE/SW = 3/4 frente ≠ NE/NW = 3/4 costas", fill=(204, 196, 180, 255), font=f_sm)

    for ri, (label, stem) in enumerate(rows):
        y0 = 70 + ri * (th + 20)
        dr.text((18, y0 + 70), label, fill=(242, 224, 190, 255), font=f_sub)
        sp = m_dir / f"{stem}.png"
        if not sp.is_file():
            continue
        sheet = Image.open(sp).convert("RGBA")
        sk_rows = sockets_map.get(stem, {}).get("sockets", [])
        for ci, di in enumerate(views):
            x0 = 244 + ci * (tw + 6)
            _tile_floor(canvas, floor_p, (x0, y0, x0 + tw, y0 + th))
            dr.rectangle([x0, y0, x0 + tw, y0 + th], outline=(82, 68, 96, 255))
            # feet_y line
            gy = y0 + 84 * scale
            dr.line([(x0 + 4, gy), (x0 + tw - 4, gy)], fill=(186, 146, 82, 255))
            cell = _crop(sheet, 0, di).resize((tw, th), Image.Resampling.NEAREST)
            canvas.alpha_composite(cell, (x0, y0))
            if ri == 0:
                dr.text((x0 + 8, y0 - 16), DIRS_8[di], fill=(238, 224, 196, 255), font=f_sm)
            # Draw sockets
            if sk_rows:
                sk = sk_rows[di][0]
                for key, col in (("saddle", (250, 212, 72, 255)), ("stirrup", (86, 228, 240, 255)), ("rein", (242, 82, 82, 255))):
                    sx, sy = x0 + sk[f"{key}_x"] * scale, y0 + sk[f"{key}_y"] * scale
                    dr.ellipse([sx - 4, sy - 4, sx + 4, sy + 4], fill=col, outline=(18, 12, 20, 255))

    canvas.save(out_path, "PNG")


def _render_multi_species_sheet(root: Path, pack_dir: Path, out_path: Path, riders_res: list[dict]) -> None:
    r_dir = pack_dir / "riders"
    floor_p = root / "art_src/tex_floor_chapel.png"
    labels = {
        "rider_humano_warhorse_lance": "Humano (H=48) + Destrier\nLança de Cavalaria",
        "rider_elfo_strider_bow": "Elfo (H=51) + Corredor Plumado\n(PROTOTYPE) · Arco",
        "rider_anao_pony_axe": "Anão Heroico (H=39, largo)\nPônei de Guerra · Machado",
        "rider_halfling_strider_none": "Halfling (H=40) + Corredor\nPlumado (PROTOTYPE)",
        "rider_kobold_warhorse_saber": "Kobold (H=42) + Destrier Negro\nSabre",
    }
    fit_map = {r["name"]: r.get("fit", {}) for r in riders_res}
    views = (0, 1, 2, 3, 4, 5, 6, 7)  # ALL 8 DIRECTIONS: S, SE, E, NE, N, NW, W, SW
    scale = 2
    tw, th = CW * scale, CH * scale
    W = 280 + len(views) * (tw + 6) + 18
    H = 74 + len(RIDER_SPECS) * (th + 18) + 20
    canvas = Image.new("RGBA", (W, H), (20, 17, 26, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(12, bold=True)
    f_sm = _ui_font(11, bold=False)

    dr.text((18, 10), "ENCAIXE MULTI-ESPÉCIE NA SELA — TODAS AS 8 DIREÇÕES (S / SE / E / NE / N / NW / W / SW, 2x)", fill=(244, 200, 104, 255), font=f_title)
    dr.text((18, 36), "mount_back  →  rider_mounted (ancorado por pelve em saddle_x/y, joelho dobrado até estribo paramétrico)  →  mount_front  →  mounted_weapon", fill=(168, 224, 178, 255), font=f_sm)

    for ri, (stem, _mt, sp, _gait, _b, _c, _wep) in enumerate(RIDER_SPECS):
        y0 = 70 + ri * (th + 18)
        fit = fit_map.get(stem, {})
        dr.text((16, y0 + 52), labels.get(stem, stem), fill=(242, 224, 190, 255), font=f_sub)
        dr.text((16, y0 + 96), f"Espécie: {sp} | Altura: {fit.get('height_px', '?')} px", fill=(198, 188, 174, 255), font=f_sm)
        dr.text((16, y0 + 114), f"Drop estribo: {fit.get('stirrup_drop_px', '?')} px | Boot Y: {fit.get('boot_y', '?')}", fill=(124, 214, 232, 255), font=f_sm)
        fp = r_dir / f"{stem}.png"
        if not fp.is_file():
            continue
        sheet = Image.open(fp).convert("RGBA")
        for ci, di in enumerate(views):
            x0 = 282 + ci * (tw + 6)
            _tile_floor(canvas, floor_p, (x0, y0, x0 + tw, y0 + th))
            dr.rectangle([x0, y0, x0 + tw, y0 + th], outline=(82, 68, 96, 255))
            cell = _crop(sheet, 1, di).resize((tw, th), Image.Resampling.NEAREST)
            canvas.alpha_composite(cell, (x0, y0))
            if ri == 0:
                dr.text((x0 + 8, y0 - 16), DIRS_8[di], fill=(238, 224, 196, 255), font=f_sm)

    canvas.save(out_path, "PNG")


def _render_stables_diorama_and_gif(root: Path, pack_dir: Path, png_path: Path, gif_path: Path) -> None:
    s_dir = pack_dir / "stables"
    r_dir = pack_dir / "riders"
    m_dir = pack_dir / "mounts"
    floor_p = root / "art_src/tex_floor_trove.png"

    W, H = 1360, 740
    canvas = Image.new("RGBA", (W, H), (18, 15, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    dr.text((18, 10), "ESTÁBULOS DE TROV — Diorama do Pátio & 5 Props Medievais (Escala 2x–3x)", fill=(244, 200, 104, 255), font=f_title)
    # Main courtyard diorama
    _tile_floor(canvas, floor_p, (18, 48, 1342, 470))
    dr.rectangle([18, 48, 1342, 470], outline=(108, 86, 58, 255), width=3)

    # Timber stable wall backdrop strip
    dr.rectangle([22, 52, 1338, 178], fill=(64, 42, 28, 255))
    for wx in range(22, 1338, 96):
        dr.rectangle([wx, 52, wx + 6, 178], fill=(42, 28, 18, 255))
    # Stall gates along back wall
    sg_p = s_dir / "stable_stall_gate.png"
    if sg_p.is_file():
        sg = Image.open(sg_p).convert("RGBA").resize((128, 128), Image.Resampling.NEAREST)
        for gx in (80, 340, 620, 900, 1140):
            canvas.alpha_composite(sg, (gx, 66))
    # Scattered hay, water trough, hitching posts, saddle rack (Y-sorted behind foreground mounts!)
    for fname, pos, sz in (
        ("stable_hay_bale.png", (42, 204), 108),
        ("stable_hay_bale.png", (124, 218), 100),
        ("stable_hitching_post.png", (236, 178), 108),
        ("stable_water_trough.png", (470, 186), 128),
        ("stable_saddle_rack.png", (790, 184), 116),
        ("stable_hitching_post.png", (1120, 178), 108),
    ):
        fp = s_dir / fname
        if fp.is_file():
            canvas.alpha_composite(Image.open(fp).convert("RGBA").resize((sz, sz), Image.Resampling.NEAREST), pos)

    # Parked mounts + mounted heroes cleanly Y-sorted in front of props!
    for fname, fi, di, pos, sc in (
        (m_dir / "mount_warhorse_idle.png", 0, 2, (206, 232), 2),
        (m_dir / "mount_strider_idle.png", 0, 6, (915, 224), 2),
        (r_dir / "rider_humano_warhorse_lance.png", 2, 2, (425, 260), 2),
        (r_dir / "rider_anao_pony_axe.png", 1, 2, (675, 268), 2),
        (r_dir / "rider_elfo_strider_bow.png", 2, 6, (1055, 260), 2),
    ):
        if fname.is_file():
            sp = _crop(Image.open(fname).convert("RGBA"), fi, di).resize((CW * sc, CH * sc), Image.Resampling.NEAREST)
            canvas.alpha_composite(sp, pos)

    # Bottom showcase row: 5 Props isolated at 3x zoom
    dr.text((18, 488), "5 Props de Estábulo Isolados (48×48 → 3x, alfa binário 0/255, ≤ 32 cores):", fill=(244, 200, 104, 255), font=f_sub)
    prop_labels = ("Amarradouro", "Bebedouro", "Fardo de Feno", "Cavalete de Sela", "Portão de Baia")
    for i, (pt, lbl) in enumerate(zip(STABLE_PROPS, prop_labels)):
        bx0 = 18 + i * 268
        by0 = 514
        dr.rectangle([bx0, by0, bx0 + 252, by0 + 206], fill=(32, 28, 40, 255), outline=(92, 74, 102, 255))
        fp = s_dir / f"stable_{pt}.png"
        if fp.is_file():
            pi = Image.open(fp).convert("RGBA").resize((144, 144), Image.Resampling.NEAREST)
            canvas.alpha_composite(pi, (bx0 + 54, by0 + 16))
        dr.text((bx0 + 14, by0 + 170), f"{lbl} ({pt})", fill=(236, 220, 194, 255), font=f_sm)

    canvas.save(png_path, "PNG")

    # Animated 2x2 Gaits + 360° 8-direction Demo GIF (16 frames, 10 fps)
    quad = [
        ("1. Destrier — Rotação 8 Direções (360°)", r_dir / "rider_humano_warhorse_lance.png", -1),
        ("2. Corredor Plumado (PROTOTYPE) — 8 Dir", r_dir / "rider_elfo_strider_bow.png", -1),
        ("3. Anão Heroico — Pônei de Guerra (E)", r_dir / "rider_anao_pony_axe.png", 2),
        ("4. Kobold — Destrier Negro (W)", r_dir / "rider_kobold_warhorse_saber.png", 6),
    ]
    pw, ph = 336, 240
    frames_gif: list[Image.Image] = []
    for fi in range(16):
        fr = Image.new("RGBA", (pw * 2 + 24, ph * 2 + 56), (18, 15, 22, 255))
        fd = ImageDraw.Draw(fr)
        d_rot = (fi // 2) % 8
        fd.text((12, 10), f"ALIKHANN — Cavalry 8-Dir Demo (frame {fi + 1:02d}/16 · dir {DIRS_8[d_rot]})", fill=(244, 200, 104, 255), font=f_sub)
        for qi, (lbl, fp, di) in enumerate(quad):
            c, r = qi % 2, qi // 2
            ox, oy = 8 + c * (pw + 8), 36 + r * (ph + 8)
            _tile_floor(fr, floor_p, (ox, oy, ox + pw, oy + ph))
            fd.rectangle([ox, oy, ox + pw, oy + ph], outline=(92, 74, 102, 255))
            fd.rectangle([ox, oy, ox + pw, oy + 24], fill=(18, 14, 22, 225))
            use_d = d_rot if di < 0 else di
            fd.text((ox + 8, oy + 4), f"{lbl} [{DIRS_8[use_d]}]" if di < 0 else lbl, fill=(244, 212, 134, 255), font=f_sm)
            if fp.is_file():
                cell = _crop(Image.open(fp).convert("RGBA"), fi % 6, use_d).resize((CW * 2, CH * 2), Image.Resampling.NEAREST)
                fr.alpha_composite(cell, (ox + 56, oy + 32))
        frames_gif.append(fr.convert("P", palette=Image.Palette.ADAPTIVE, colors=96))
    frames_gif[0].save(gif_path, save_all=True, append_images=frames_gif[1:], duration=110, loop=0, optimize=True)


def export_cavalry_pack(root: Path, dest_dir: Path) -> dict:
    pack_dir = root / "art_src/aseprite/cavalry_pack"
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for sub in ("mounts", "riders", "stables"):
        sdir = pack_dir / sub
        if not sdir.is_dir():
            continue
        for png in sorted(sdir.glob("*.png")):
            shutil.copy2(png, dest_dir / png.name)
            copied.append(png.name)
    return {"dest": str(dest_dir), "copied_count": len(copied), "files": copied}


def run_cavalry_qa(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    pack_dir = root / "art_src/aseprite/cavalry_pack"

    mcp_res = _run_mcp_cavalry_pack(pack_dir) if run_mcp else {"ok": False, "mounts": [], "riders": [], "props": [], "sockets": {}}
    sockets_map = mcp_res.get("sockets", {})
    if sockets_map:
        (out / "cavalry_sockets.json").write_text(json.dumps(sockets_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    ta_p = out / "cavalry_mounts_turnaround_sheet.png"
    ms_p = out / "cavalry_multi_species_fit_sheet.png"
    st_p = out / "cavalry_stables_diorama_sheet.png"
    gf_p = out / "cavalry_gaits_demo.gif"
    _render_turnaround_sheet(root, pack_dir, ta_p, sockets_map)
    _render_multi_species_sheet(root, pack_dir, ms_p, mcp_res.get("riders", []))
    _render_stables_diorama_and_gif(root, pack_dir, st_p, gf_p)

    rep = {
        "counts": {
            "mounts": len(mcp_res.get("mounts", [])),
            "riders": len(mcp_res.get("riders", [])),
            "stable_props": len(mcp_res.get("props", [])),
            "total_assets": len(mcp_res.get("mounts", [])) + len(mcp_res.get("riders", [])) + len(mcp_res.get("props", [])),
        },
        "mcp_ok": bool(mcp_res.get("ok", False)),
        "mounts": mcp_res.get("mounts", []),
        "riders": mcp_res.get("riders", []),
        "props": mcp_res.get("props", []),
        "outputs": {
            "pack_dir": str(pack_dir.relative_to(root)).replace("\\", "/"),
            "sockets_json": str((out / "cavalry_sockets.json").relative_to(root)).replace("\\", "/"),
            "turnaround_sheet": str(ta_p.relative_to(root)).replace("\\", "/"),
            "multi_species_sheet": str(ms_p.relative_to(root)).replace("\\", "/"),
            "stables_diorama": str(st_p.relative_to(root)).replace("\\", "/"),
            "gaits_gif": str(gf_p.relative_to(root)).replace("\\", "/"),
        },
    }
    (out / "cavalry_qa.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rep
