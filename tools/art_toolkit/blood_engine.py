"""Alikhann 16+ Blood, Bleed, Poison & Ground-Decal Toolkit Engine.

Produces:
  - 14 production-ready strips + editable multi-layer .aseprite sources in `art_src/aseprite/blood_engine/`:
      * 8 combat/status FX (fx_blood_spray, fx_blood_slash_gush, fx_blood_crit_exec,
        fx_bleed_rupture, fx_bleed_drip_loop, fx_poison_splash, fx_poison_bubbles_loop, fx_poison_blood_mix)
      * 2 pure-grayscale tintable masters (fx_blood_spray_tint, fx_bleed_rupture_tint)
      * 4 top-down 3/4 ground decals (decal_blood_pool, decal_blood_splatter,
        decal_blood_footprints, decal_poison_puddle)
  - Reads real species/enemy `blood` colors directly from `data/actors.json`.
  - Renders 3 crisp visual deliverables in `docs/art_reports/`:
      * blood_engine_sheet.png (contact sheet of all 8 FX, 4 decals & 5 real actor blood tints)
      * blood_combat_showcase.png (4 dramatic 16+ combat vignettes on real Trov/Sewer/Chapel floors)
      * blood_engine_demo.gif (16-frame 2x2 looping showcase animation at 10 fps)
  - Provides `export_blood_pack_to_fx()` for turnkey 1-command copying into `assets/fx/`.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

FX_SPECS: list[tuple[str, str, int, int, int, int, float, str, str, bool]] = [
    # (stem, effect_type, w, h, frames, dur_ms, angle_deg, intensity, tint_mode, check_gray)
    ("fx_blood_spray", "arterial_spray", 64, 64, 8, 50, -10.0, "heavy", "crimson", False),
    ("fx_blood_slash_gush", "slash_gush", 64, 64, 8, 48, 25.0, "heavy", "crimson", False),
    ("fx_blood_crit_exec", "crit_execution", 64, 64, 8, 45, 0.0, "brutal", "crimson", False),
    ("fx_bleed_rupture", "bleed_rupture", 64, 64, 8, 55, 0.0, "heavy", "crimson", False),
    ("fx_bleed_drip_loop", "bleed_drip", 64, 64, 8, 95, 0.0, "medium", "crimson", False),
    ("fx_poison_splash", "poison_splash", 64, 64, 8, 55, 0.0, "heavy", "venom", False),
    ("fx_poison_bubbles_loop", "poison_bubbles", 64, 64, 8, 100, 0.0, "medium", "venom", False),
    ("fx_poison_blood_mix", "poison_blood_mix", 64, 64, 8, 55, 0.0, "heavy", "crimson", False),
    # Tintable pure-grayscale masters (for Godot `modulate = a.blood_color()`)
    ("fx_blood_spray_tint", "arterial_spray", 64, 64, 8, 50, -10.0, "heavy", "grayscale", True),
    ("fx_bleed_rupture_tint", "bleed_rupture", 64, 64, 8, 55, 0.0, "heavy", "grayscale", True),
]

DECAL_SPECS: list[tuple[str, str, int, int, int, str]] = [
    ("decal_blood_pool", "blood_pool", 64, 48, 6, "crimson"),
    ("decal_blood_splatter", "blood_splatter_floor", 64, 48, 6, "crimson"),
    ("decal_blood_footprints", "blood_footprints", 64, 48, 6, "crimson"),
    ("decal_poison_puddle", "poison_puddle", 64, 48, 6, "venom"),
]

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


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


def extract_actor_blood_colors(root: Path) -> list[tuple[str, str]]:
    """Read unique real `blood` hex colors from `data/actors.json` (fallback if absent)."""
    found: dict[str, str] = {"humano/padrao": "#6b0a12"}
    p = root / "data/actors.json"
    if p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        for grp in ("enemies", "npcs", "species"):
            bucket = data.get(grp, {})
            if isinstance(bucket, dict):
                for eid, spec in bucket.items():
                    if isinstance(spec, dict):
                        hx = str(spec.get("blood", "")).strip().lower()
                        if _HEX_RE.match(hx) and hx not in found.values():
                            found[str(eid)] = hx
    ordered = list(found.items())[:5]
    return ordered


def _hex_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _tint_strip(im: Image.Image, hx: str) -> Image.Image:
    tr, tg, tb = _hex_rgb(hx)
    out = im.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
            elif r <= 34:
                px[x, y] = (max(8, tr // 5), max(4, tg // 5), max(8, tb // 5), 255)
            else:
                lum = r / 195.0
                px[x, y] = (min(255, int(tr * lum * 1.45)), min(255, int(tg * lum * 1.45)), min(255, int(tb * lum * 1.45)), 255)
    return out


def _generate_via_mcp(pack_dir: Path) -> dict:
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe unavailable", "audits": []}
    fx_dir = pack_dir / "fx"
    dc_dir = pack_dir / "decals"
    fx_dir.mkdir(parents=True, exist_ok=True)
    dc_dir.mkdir(parents=True, exist_ok=True)

    payload = {
        "fx_dir": str(fx_dir),
        "dc_dir": str(dc_dir),
        "fx": FX_SPECS,
        "decals": DECAL_SPECS,
    }
    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import blood

cfg = json.loads({json.dumps(json.dumps(payload))})
fx_dir = Path(cfg["fx_dir"])
dc_dir = Path(cfg["dc_dir"])

async def main():
    audits = []
    for stem, et, w, h, n, dur, ang, inten, tmode, chk_g in cfg["fx"]:
        png = fx_dir / f"{{stem}}.png"
        ase = fx_dir / f"{{stem}}.aseprite"
        await blood.generate_blood_fx(str(png), effect_type=et, width=w, height=h, frames=n, duration_ms=dur, angle_deg=ang, intensity=inten, tint_mode=tmode, seed=42, overwrite=True)
        await blood.generate_blood_fx(str(ase), effect_type=et, width=w, height=h, frames=n, duration_ms=dur, angle_deg=ang, intensity=inten, tint_mode=tmode, seed=42, overwrite=True)
        aud = json.loads(await blood.audit_blood_fx(str(png), expected_frames=n, cell_width=w, cell_height=h, check_grayscale=chk_g, max_colors=24))
        audits.append({{"name": png.name, "kind": "fx", "valid": aud["valid"], "colors": aud["unique_colors"], "half_alpha": aud["half_alpha_pixels"], "issues": aud["issues"]}})

    for stem, dt, w, h, n, tmode in cfg["decals"]:
        png = dc_dir / f"{{stem}}.png"
        ase = dc_dir / f"{{stem}}.aseprite"
        await blood.generate_ground_decal(str(png), decal_type=dt, width=w, height=h, frames=n, seed=42, tint_mode=tmode, overwrite=True)
        await blood.generate_ground_decal(str(ase), decal_type=dt, width=w, height=h, frames=n, seed=42, tint_mode=tmode, overwrite=True)
        aud = json.loads(await blood.audit_blood_fx(str(png), expected_frames=n, cell_width=w, cell_height=h, check_grayscale=False, max_colors=24))
        audits.append({{"name": png.name, "kind": "decal", "valid": aud["valid"], "colors": aud["unique_colors"], "half_alpha": aud["half_alpha_pixels"], "issues": aud["issues"]}})

    failed = [a for a in audits if not a["valid"]]
    print(json.dumps({{"ok": len(failed) == 0, "total": len(audits), "failed": failed, "audits": audits}}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], capture_output=True, text=True, timeout=180)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-400:], "audits": []}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _tile_floor(canvas: Image.Image, floor_path: Path, box: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = box
    if not floor_path.is_file():
        dr = ImageDraw.Draw(canvas)
        dr.rectangle([x0, y0, x1, y1], fill=(42, 38, 46, 255))
        return
    with Image.open(floor_path) as raw:
        tile = raw.convert("RGBA")
    for y in range(y0, y1, tile.height):
        for x in range(x0, x1, tile.width):
            crop = tile.crop((0, 0, min(tile.width, x1 - x), min(tile.height, y1 - y)))
            canvas.alpha_composite(crop, (x, y))


def _crop_frame(strip: Image.Image, idx: int, cw: int, ch: int) -> Image.Image:
    n = max(1, strip.width // cw)
    fi = idx % n
    return strip.crop((fi * cw, 0, (fi + 1) * cw, ch))


def _load_actor_sprite(root: Path, variant: str = "dwarf_m") -> Image.Image:
    if variant == "dwarf_m":
        p = root / "art_src/aseprite/dwarf_overhaul/bodies/anao_heroico_m.png"
        if p.is_file():
            with Image.open(p) as im:
                return im.convert("RGBA").crop((0, 0, 80, 80))
    if variant == "dwarf_f":
        p = root / "art_src/aseprite/dwarf_overhaul/bodies/anao_heroico_f.png"
        if p.is_file():
            with Image.open(p) as im:
                return im.convert("RGBA").crop((0, 0, 80, 80))
    p = root / "assets/characters/human/skin0.png"
    out = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    if p.is_file():
        with Image.open(p) as im:
            out.alpha_composite(im.convert("RGBA").crop((0, 0, 80, 80)))
        arm = root / "assets/characters/human/iron_full.png"
        if arm.is_file():
            with Image.open(arm) as im2:
                out.alpha_composite(im2.convert("RGBA").crop((0, 0, 80, 80)))
    return out


def _tint_actor(im: Image.Image, rgb_mult: tuple[float, float, float]) -> Image.Image:
    mr, mg, mb = rgb_mult
    out = im.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a >= 128:
                px[x, y] = (min(255, int(r * mr)), min(255, int(g * mg)), min(255, int(b * mb)), 255)
    return out


def _render_blood_sheet(root: Path, pack_dir: Path, out_path: Path, actor_colors: list[tuple[str, str]]) -> None:
    fx_dir = pack_dir / "fx"
    dc_dir = pack_dir / "decals"
    floor_p = root / "art_src/tex_floor_trove.png"

    W, H = 1360, 1020
    canvas = Image.new("RGBA", (W, H), (18, 13, 20, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(18, bold=True)
    f_sub = _ui_font(13, bold=True)
    f_sm = _ui_font(12, bold=False)

    dr.text((18, 10), "ALIKHANN 16+ — BLOOD, BLEED & POISON ENGINE (aseprite-mcp blood.py · Alfa Binário 0/255)", fill=(242, 114, 104, 255), font=f_title)
    dr.text((18, 36), "8 FX de Combate/Status (quadros 1, 3, 5, 7 em 2x)  ·  4 Decals de Piso (3/4 top-down)  ·  5 Cores Reais de data/actors.json", fill=(214, 198, 186, 255), font=f_sm)

    # 8 FX (2 columns x 4 rows)
    main_fx = [s for s in FX_SPECS if not s[9]]
    for idx, (stem, et, cw, ch, n, *_rest) in enumerate(main_fx):
        col, row = idx % 2, idx // 2
        bx0 = 18 + col * 668
        by0 = 64 + row * 154
        dr.rectangle([bx0, by0, bx0 + 654, by0 + 144], fill=(28, 22, 32, 255), outline=(88, 42, 50, 255))
        dr.text((bx0 + 10, by0 + 6), f"{stem}  ({et})", fill=(248, 198, 128, 255), font=f_sub)
        sp = fx_dir / f"{stem}.png"
        if sp.is_file():
            with Image.open(sp) as im:
                strip = im.convert("RGBA")
            for ki, fi in enumerate((0, 2, 4, 6)):
                ox = bx0 + 18 + ki * 156
                oy = by0 + 28
                _tile_floor(canvas, floor_p, (ox, oy, ox + 112, oy + 112))
                dr.rectangle([ox, oy, ox + 112, oy + 112], outline=(68, 52, 62, 255))
                cell = _crop_frame(strip, fi, cw, ch).resize((112, 112), Image.Resampling.NEAREST)
                canvas.alpha_composite(cell, (ox, oy))
                dr.text((ox + 116, oy + 46), f"f{fi + 1}", fill=(186, 174, 166, 255), font=f_sm)

    # 4 Ground decals
    dy = 686
    dr.text((18, dy), "4 Decals de Piso (perspectiva 3/4 top-down — quadros 1, 3, 6 em 2x):", fill=(242, 196, 108, 255), font=f_sub)
    for idx, (stem, dt, cw, ch, n, _tm) in enumerate(DECAL_SPECS):
        dx0 = 18 + idx * 334
        dr.rectangle([dx0, dy + 22, dx0 + 322, dy + 136], fill=(28, 22, 32, 255), outline=(88, 52, 58, 255))
        dr.text((dx0 + 8, dy + 28), stem, fill=(238, 212, 174, 255), font=f_sm)
        dp = dc_dir / f"{stem}.png"
        if dp.is_file():
            with Image.open(dp) as im:
                strip = im.convert("RGBA")
            for ki, fi in enumerate((0, 2, 5)):
                ox = dx0 + 8 + ki * 102
                oy = dy + 50
                _tile_floor(canvas, floor_p, (ox, oy, ox + 96, oy + 72))
                cell = _crop_frame(strip, fi, cw, ch).resize((96, 72), Image.Resampling.NEAREST)
                canvas.alpha_composite(cell, (ox, oy))

    # 5 real actor blood colors tinted from grayscale master
    ty = 838
    dr.text((18, ty), "Master Grayscale Tintável (`fx_blood_spray_tint.png`) × 5 Cores Reais de `data/actors.json` (quadro 4 em 2x):", fill=(242, 196, 108, 255), font=f_sub)
    master_p = fx_dir / "fx_blood_spray_tint.png"
    master = Image.open(master_p).convert("RGBA") if master_p.is_file() else Image.new("RGBA", (512, 64), (0, 0, 0, 0))
    for i, (eid, hx) in enumerate(actor_colors):
        ox = 18 + i * 266
        oy = ty + 24
        dr.rectangle([ox, oy, ox + 252, oy + 144], fill=(28, 22, 32, 255), outline=(74, 62, 78, 255))
        tinted = _tint_strip(master, hx)
        _tile_floor(canvas, floor_p, (ox + 12, oy + 12, ox + 132, oy + 132))
        canvas.alpha_composite(_crop_frame(tinted, 3, 64, 64).resize((120, 120), Image.Resampling.NEAREST), (ox + 12, oy + 12))
        r, g, b = _hex_rgb(hx)
        dr.rectangle([ox + 144, oy + 32, ox + 188, oy + 76], fill=(r, g, b, 255), outline=(228, 218, 206, 255))
        dr.text((ox + 144, oy + 84), eid[:14], fill=(238, 224, 198, 255), font=f_sm)
        dr.text((ox + 144, oy + 102), hx.upper(), fill=(188, 178, 170, 255), font=f_sm)

    canvas.save(out_path, "PNG")


def _draw_vignette(
    root: Path,
    pack_dir: Path,
    scene_idx: int,
    frame_idx: int,
    w: int = 560,
    h: int = 310,
) -> Image.Image:
    fx_dir = pack_dir / "fx"
    dc_dir = pack_dir / "decals"
    floors = [
        root / "art_src/tex_floor_trove.png",
        root / "art_src/tex_floor_chapel.png",
        root / "art_src/tex_floor_sewer.png",
        root / "art_src/tex_floor_trove.png",
    ]
    titles = [
        "1. Corte Pesado — slash_gush + blood_splatter",
        "2. SANGRAMENTO (Proc) — bleed_rupture + poça",
        "3. ENVENENAMENTO (DoT) — poison_bubbles + poça",
        "4. Crítico 16+ / Duplo Status — crit_exec + mix",
    ]
    badges = [
        ("HP -48", (226, 72, 68, 255)),
        ("SANGRAMENTO 60/60!", (220, 42, 48, 255)),
        ("ENVENENADO (8.0s)", (124, 212, 68, 255)),
        ("CRÍTICO! + VENENO", (246, 168, 56, 255)),
    ]

    panel = Image.new("RGBA", (w, h), (18, 14, 22, 255))
    _tile_floor(panel, floors[scene_idx], (0, 32, w, h))
    dr = ImageDraw.Draw(panel)
    f_sub = _ui_font(14, bold=True)
    f_sm = _ui_font(12, bold=True)

    # Dark top banner
    dr.rectangle([0, 0, w, 32], fill=(16, 12, 20, 235))
    dr.text((12, 7), titles[scene_idx], fill=(246, 212, 134, 255), font=f_sub)
    btxt, bcol = badges[scene_idx]
    dr.rectangle([w - 178, 5, w - 8, 27], fill=(28, 20, 30, 255), outline=bcol)
    dr.text((w - 170, 8), btxt, fill=bcol, font=f_sm)

    # Ground decals anchored squarely beneath the afflicted target's feet (x~378, y~235)
    decal_names = ["decal_blood_splatter", "decal_blood_pool", "decal_poison_puddle", "decal_blood_footprints"]
    with Image.open(dc_dir / f"{decal_names[scene_idx]}.png") as dim:
        dc = _crop_frame(dim.convert("RGBA"), frame_idx % 6, 64, 48).resize((156, 117), Image.Resampling.NEAREST)
    dx0 = 300 if scene_idx != 3 else 250
    panel.alpha_composite(dc, (dx0, 174))
    if scene_idx == 3:
        with Image.open(dc_dir / "decal_blood_pool.png") as dim2:
            dc2 = _crop_frame(dim2.convert("RGBA"), frame_idx % 6, 64, 48).resize((148, 111), Image.Resampling.NEAREST)
        panel.alpha_composite(dc2, (308, 178))

    # Fighters (3x pixel-perfect)
    hero = _load_actor_sprite(root, "dwarf_m").resize((240, 240), Image.Resampling.NEAREST)
    target = _load_actor_sprite(root, "human" if scene_idx in (0, 2) else "dwarf_f").resize((240, 240), Image.Resampling.NEAREST)
    if scene_idx == 2:
        # Match Ailments.tick green poison tint on afflicted actor!
        target = _tint_actor(target, (0.80, 1.15, 0.70))
    elif scene_idx == 1 and (frame_idx % 4 == 0):
        target = _tint_actor(target, (1.18, 0.86, 0.86))

    panel.alpha_composite(hero, (72, 42))
    panel.alpha_composite(target, (258, 42))

    # Active FX strips sized cleanly at 2x-2.5x so victim silhouette & anatomy stay legible inside the gore!
    fx_layers: list[tuple[str, int, int, int, int]] = []
    if scene_idx == 0:
        fx_layers = [("fx_blood_slash_gush", 296, 86, frame_idx, 144), ("fx_blood_spray", 342, 92, frame_idx + 1, 144)]
    elif scene_idx == 1:
        fx_layers = [("fx_bleed_rupture", 306, 102, frame_idx, 144), ("fx_bleed_drip_loop", 306, 98, frame_idx, 144)]
    elif scene_idx == 2:
        fx_layers = [("fx_poison_splash", 322, 112, frame_idx + 1, 128), ("fx_poison_bubbles_loop", 312, 62, frame_idx, 136)]
    else:
        fx_layers = [("fx_blood_crit_exec", 308, 76, frame_idx + 1, 156), ("fx_poison_blood_mix", 338, 106, frame_idx + 2, 128)]

    for fname, px0, py0, fi, sz in fx_layers:
        fp = fx_dir / f"{fname}.png"
        if fp.is_file():
            with Image.open(fp) as fim:
                fc = _crop_frame(fim.convert("RGBA"), fi % 8, 64, 64).resize((sz, sz), Image.Resampling.NEAREST)
            panel.alpha_composite(fc, (px0, py0))

    # Status buildup bar HUD at bottom
    bar_y = h - 22
    dr.rectangle([14, bar_y, 214, bar_y + 12], fill=(18, 14, 22, 240), outline=(92, 78, 92, 255))
    fill_w = int(196 * (1.0 if scene_idx in (1, 2, 3) else 0.72))
    bar_col = (132, 218, 68, 255) if scene_idx == 2 else (218, 46, 52, 255)
    dr.rectangle([16, bar_y + 2, 16 + fill_w, bar_y + 10], fill=bar_col)
    dr.rectangle([0, 0, w - 1, h - 1], outline=(84, 48, 56, 255), width=2)
    return panel


def _render_showcase_and_gif(root: Path, pack_dir: Path, png_path: Path, gif_path: Path) -> None:
    pw, ph = 560, 310
    gap = 14
    W, H = pw * 2 + gap * 3, ph * 2 + gap * 3 + 42
    f_title = _ui_font(18, bold=True)

    # Static showcase PNG (peak impact frame 3)
    still = Image.new("RGBA", (W, H), (14, 10, 18, 255))
    sd = ImageDraw.Draw(still)
    sd.text((gap, 10), "ALIKHANN 16+ — Showcase de Combate: Sangue, Sangramento, Envenenamento & Decals (3x)", fill=(242, 114, 104, 255), font=f_title)
    for si in range(4):
        c, r = si % 2, si // 2
        still.alpha_composite(_draw_vignette(root, pack_dir, si, 3, pw, ph), (gap + c * (pw + gap), 44 + r * (ph + gap)))
    still.save(png_path, "PNG")

    # Animated 2x2 looping GIF (16 frames, 10 fps -> 100ms/frame)
    frames: list[Image.Image] = []
    gw, gh = pw, ph
    for fi in range(16):
        fr = Image.new("RGBA", (W, H), (14, 10, 18, 255))
        fd = ImageDraw.Draw(fr)
        fd.text((gap, 10), f"ALIKHANN 16+ — Blood & Poison Engine Demo (frame {fi + 1:02d}/16)", fill=(242, 114, 104, 255), font=f_title)
        for si in range(4):
            c, r = si % 2, si // 2
            fr.alpha_composite(_draw_vignette(root, pack_dir, si, fi, gw, gh), (gap + c * (gw + gap), 44 + r * (gh + gap)))
        # Downscale gently by 1/2 (keep sharp readability for compact GIF)
        frames.append(fr.resize((W // 2, H // 2), Image.Resampling.NEAREST).convert("P", palette=Image.Palette.ADAPTIVE, colors=96))
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)


def export_blood_pack_to_fx(root: Path, dest_dir: Path) -> dict:
    """Copy all generated PNG strips & decals into a target fx directory (e.g. assets/fx)."""
    pack_dir = root / "art_src/aseprite/blood_engine"
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    for sub in ("fx", "decals"):
        sdir = pack_dir / sub
        if not sdir.is_dir():
            continue
        for png in sorted(sdir.glob("*.png")):
            shutil.copy2(png, dest_dir / png.name)
            copied.append(png.name)
    return {"dest": str(dest_dir), "copied_count": len(copied), "files": copied}


def run_blood_engine(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    pack_dir = root / "art_src/aseprite/blood_engine"

    mcp_res = _generate_via_mcp(pack_dir) if run_mcp else {"ok": False, "skipped": True, "audits": []}
    actor_colors = extract_actor_blood_colors(root)

    sheet_p = out / "blood_engine_sheet.png"
    show_p = out / "blood_combat_showcase.png"
    gif_p = out / "blood_engine_demo.gif"
    _render_blood_sheet(root, pack_dir, sheet_p, actor_colors)
    _render_showcase_and_gif(root, pack_dir, show_p, gif_p)

    rep = {
        "rating": "16+ dark-fantasy",
        "counts": {
            "fx_strips": 8,
            "grayscale_tint_masters": 2,
            "ground_decals": 4,
            "total_assets": len(FX_SPECS) + len(DECAL_SPECS),
            "actor_blood_colors": len(actor_colors),
        },
        "actor_blood_colors": [{"id": eid, "hex": hx} for eid, hx in actor_colors],
        "gore_levels": {
            "low": {"blood_amount_mult": 0.4, "decals_enabled": False, "max_decals": 0},
            "medium": {"blood_amount_mult": 1.0, "decals_enabled": True, "max_decals": 20},
            "full_16plus": {"blood_amount_mult": 1.75, "decals_enabled": True, "max_decals": 40},
        },
        "mcp_ok": bool(mcp_res.get("ok", False)),
        "audits_total": len(mcp_res.get("audits", [])),
        "audits_failed": mcp_res.get("failed", []),
        "outputs": {
            "pack_dir": str(pack_dir.relative_to(root)).replace("\\", "/"),
            "sheet": str(sheet_p.relative_to(root)).replace("\\", "/"),
            "showcase": str(show_p.relative_to(root)).replace("\\", "/"),
            "demo_gif": str(gif_p.relative_to(root)).replace("\\", "/"),
        },
    }
    (out / "blood_engine_qa.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rep
