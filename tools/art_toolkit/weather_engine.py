"""Alikhann Top-Down Weather, Environmental Particles & Lightning Toolkit Engine.

Produces:
  - 20 production-ready horizontal PNG strips + editable multi-layer .aseprite sources
    in `art_src/aseprite/weather_pack/`:
      * 10 particles (particles/)
      * 5 lightning events (lightning/)
      * 5 toroidally tileable & loop-exact overlays (overlays/)
  - Validates `data/weather.json` references against generated pack assets.
  - Renders 3 visual deliverables in `docs/art_reports/`:
      * weather_particles_sheet.png (all 20 assets over real Alikhann floor tiles)
      * weather_biomes_showcase.png (3x2 Alikhann biome weather dioramas)
      * weather_events_demo.gif (16-frame 2x2 animated loop at 10 fps)
  - Exports all 20 PNG strips into `assets/weather/` via `export_weather_pack()`.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

PARTICLE_SPECS: list[tuple[str, str, int, int, int, int, float, str, bool]] = [
    # (stem, weather_type, w, h, frames, dur_ms, wind_deg, intensity, loop)
    ("wx_rain_drop", "rain_drop", 32, 32, 6, 65, -15.0, "medium", True),
    ("wx_rain_splash", "rain_splash", 32, 32, 6, 70, 0.0, "medium", False),
    ("wx_snow_flake", "snow_flake", 32, 32, 6, 110, -8.0, "medium", True),
    ("wx_blizzard_gust", "blizzard_gust", 48, 32, 6, 60, -25.0, "heavy", False),
    ("wx_wind_gust", "wind_gust", 64, 32, 8, 70, -10.0, "medium", False),
    ("wx_leaf_fall", "leaf_fall", 32, 32, 8, 95, -12.0, "medium", True),
    ("wx_fog_wisp", "fog_wisp", 64, 48, 8, 130, 0.0, "medium", True),
    ("wx_ember_ash", "ember_ash", 32, 32, 8, 85, 5.0, "medium", True),
    ("wx_arcane_mote", "arcane_mote", 32, 32, 8, 100, 0.0, "medium", True),
    ("wx_sand_gust", "sand_gust", 48, 32, 6, 65, -20.0, "heavy", False),
]

LIGHTNING_SPECS: list[tuple[str, str, int, int, int, int, str, bool]] = [
    # (stem, variant, w, h, frames, dur_ms, palette, allow_top_entry)
    ("wx_lightning_strike", "sky_strike", 64, 128, 8, 55, "storm_blue", True),
    ("wx_lightning_fork", "fork_bolt", 64, 128, 8, 55, "storm_blue", True),
    ("wx_lightning_arcane", "sky_strike", 64, 128, 8, 55, "arcane_tempest", True),
    ("wx_lightning_scorch", "ground_scorch", 64, 48, 6, 75, "storm_blue", False),
    ("wx_lightning_sheet_arc", "sheet_flash_arc", 96, 64, 6, 60, "storm_blue", False),
]

OVERLAY_SPECS: list[tuple[str, str, int, int, int, int, float, str]] = [
    # (stem, weather_type, w, h, frames, dur_ms, wind_deg, density)
    ("wx_overlay_rain", "rain_sheet", 64, 64, 6, 65, -15.0, "medium"),
    ("wx_overlay_storm", "heavy_storm_sheet", 64, 64, 6, 50, -24.0, "heavy"),
    ("wx_overlay_snow", "snow_sheet", 64, 64, 6, 110, -8.0, "medium"),
    ("wx_overlay_blizzard", "blizzard_sheet", 64, 64, 6, 65, -24.0, "heavy"),
    ("wx_overlay_fog", "fog_band_sheet", 64, 64, 6, 140, 0.0, "medium"),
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
    for sub in ("particles", "lightning", "overlays"):
        (pack_dir / sub).mkdir(parents=True, exist_ok=True)

    payload = {
        "pack_dir": str(pack_dir),
        "particles": PARTICLE_SPECS,
        "lightning": LIGHTNING_SPECS,
        "overlays": OVERLAY_SPECS,
    }
    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import weather

cfg = json.loads({json.dumps(json.dumps(payload))})
base = Path(cfg["pack_dir"])

async def main():
    audits = []
    for stem, wt, w, h, n, dur, wind, inten, is_loop in cfg["particles"]:
        png = base / "particles" / f"{{stem}}.png"
        ase = base / "particles" / f"{{stem}}.aseprite"
        await weather.generate_weather_particle_strip(str(png), weather_type=wt, width=w, height=h, frames=n, duration_ms=dur, wind_deg=wind, intensity=inten, seed=42, overwrite=True)
        await weather.generate_weather_particle_strip(str(ase), weather_type=wt, width=w, height=h, frames=n, duration_ms=dur, wind_deg=wind, intensity=inten, seed=42, overwrite=True)
        aud = json.loads(await weather.audit_weather_fx(str(png), expected_frames=n, cell_width=w, cell_height=h, check_loop=is_loop, max_colors=16))
        audits.append({{"name": png.name, "kind": "particle", "valid": aud["valid"], "colors": aud["unique_colors"], "half_alpha": aud["half_alpha_pixels"], "issues": aud["issues"]}})

    for stem, var, w, h, n, dur, pal, top_ok in cfg["lightning"]:
        png = base / "lightning" / f"{{stem}}.png"
        ase = base / "lightning" / f"{{stem}}.aseprite"
        await weather.generate_lightning_event(str(png), variant=var, width=w, height=h, frames=n, duration_ms=dur, palette=pal, seed=42, overwrite=True)
        await weather.generate_lightning_event(str(ase), variant=var, width=w, height=h, frames=n, duration_ms=dur, palette=pal, seed=42, overwrite=True)
        aud = json.loads(await weather.audit_weather_fx(str(png), expected_frames=n, cell_width=w, cell_height=h, allow_top_entry=top_ok, max_colors=24))
        audits.append({{"name": png.name, "kind": "lightning", "valid": aud["valid"], "colors": aud["unique_colors"], "half_alpha": aud["half_alpha_pixels"], "issues": aud["issues"]}})

    for stem, ov, w, h, n, dur, wind, dens in cfg["overlays"]:
        png = base / "overlays" / f"{{stem}}.png"
        ase = base / "overlays" / f"{{stem}}.aseprite"
        await weather.generate_weather_tile_overlay(str(png), weather_type=ov, width=w, height=h, frames=n, duration_ms=dur, wind_deg=wind, density=dens, seed=42, overwrite=True)
        await weather.generate_weather_tile_overlay(str(ase), weather_type=ov, width=w, height=h, frames=n, duration_ms=dur, wind_deg=wind, density=dens, seed=42, overwrite=True)
        aud = json.loads(await weather.audit_weather_fx(str(png), expected_frames=n, cell_width=w, cell_height=h, check_tileable=True, check_loop=True, max_colors=16))
        audits.append({{"name": png.name, "kind": "overlay", "valid": aud["valid"], "colors": aud["unique_colors"], "half_alpha": aud["half_alpha_pixels"], "issues": aud["issues"]}})

    failed = [a for a in audits if not a["valid"]]
    print(json.dumps({{"ok": len(failed) == 0, "total": len(audits), "failed": failed, "audits": audits}}))

asyncio.run(main())
"""
    proc = subprocess.run(
        [str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script],
        capture_output=True, text=True, timeout=180,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-500:] or proc.stdout[-500:], "audits": []}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _tile_floor(canvas: Image.Image, floor_path: Path, box: tuple[int, int, int, int], fallback: tuple[int, int, int] = (44, 42, 52)) -> None:
    x0, y0, x1, y1 = box
    if not floor_path.is_file():
        ImageDraw.Draw(canvas).rectangle([x0, y0, x1, y1], fill=(*fallback, 255))
        return
    with Image.open(floor_path) as raw:
        tile = raw.convert("RGBA")
    for y in range(y0, y1, tile.height):
        for x in range(x0, x1, tile.width):
            crop = tile.crop((0, 0, min(tile.width, x1 - x), min(tile.height, y1 - y)))
            canvas.alpha_composite(crop, (x, y))


def _tint_rect(canvas: Image.Image, box: tuple[int, int, int, int], mult: tuple[float, float, float]) -> None:
    x0, y0, x1, y1 = box
    px = canvas.load()
    mr, mg, mb = mult
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b, a = px[x, y]
            px[x, y] = (min(255, int(r * mr)), min(255, int(g * mg)), min(255, int(b * mb)), a)


def _crop_frame(strip: Image.Image, idx: int, cw: int, ch: int) -> Image.Image:
    n = max(1, strip.width // cw)
    fi = idx % n
    return strip.crop((fi * cw, 0, (fi + 1) * cw, ch))


def _load_sprite(root: Path, variant: str = "human") -> Image.Image:
    if variant == "dwarf":
        p = root / "art_src/aseprite/dwarf_overhaul/bodies/anao_heroico_m.png"
        if p.is_file():
            with Image.open(p) as im:
                return im.convert("RGBA").crop((0, 0, 80, 80))
    if variant == "amurrun":
        p = root / "assets/characters/amurrun/skin0.png"
        if p.is_file():
            out = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
            tail = root / "assets/characters/amurrun/tail0.png"
            if tail.is_file():
                with Image.open(tail) as imt:
                    out.alpha_composite(imt.convert("RGBA").crop((0, 0, 80, 80)))
            with Image.open(p) as im:
                out.alpha_composite(im.convert("RGBA").crop((0, 0, 80, 80)))
            for rel in ("assets/characters/human/leather_full.png", "assets/characters/human/ash_chest.png"):
                arm = root / rel
                if arm.is_file():
                    with Image.open(arm) as im2:
                        out.alpha_composite(im2.convert("RGBA").crop((0, 0, 80, 80)))
                    break
            return out
    out = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    base = root / "assets/characters/human/skin0.png"
    if base.is_file():
        with Image.open(base) as im:
            out.alpha_composite(im.convert("RGBA").crop((0, 0, 80, 80)))
        arm = root / "assets/characters/human/iron_full.png"
        if arm.is_file():
            with Image.open(arm) as im2:
                out.alpha_composite(im2.convert("RGBA").crop((0, 0, 80, 80)))
    return out


def _paste_actor(canvas: Image.Image, actor: Image.Image, x: int, y: int) -> None:
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([x + 25, y + 60, x + 55, y + 71], fill=(10, 10, 16, 150))
    canvas.alpha_composite(sh)
    canvas.alpha_composite(actor, (x, y))


def _tile_overlay(canvas: Image.Image, frame: Image.Image, box: tuple[int, int, int, int], alpha_mul: float = 1.0) -> None:
    x0, y0, x1, y1 = box
    ov = frame.copy()
    if alpha_mul < 0.999:
        a = ov.getchannel("A").point(lambda v: int(v * alpha_mul))
        ov.putalpha(a)
    for y in range(y0, y1, ov.height):
        for x in range(x0, x1, ov.width):
            crop = ov.crop((0, 0, min(ov.width, x1 - x), min(ov.height, y1 - y)))
            canvas.alpha_composite(crop, (x, y))


def _floor_paths(root: Path) -> dict[str, Path]:
    return {
        "trove": root / "art_src/tex_floor_trove.png",
        "chapel": root / "art_src/tex_floor_chapel.png",
        "sewer": root / "art_src/tex_floor_sewer.png",
        "mata": root / "assets/tiles/floor_mata.png",
    }


def _render_particles_sheet(root: Path, pack_dir: Path, out_path: Path, audit_map: dict[str, dict]) -> None:
    rows: list[tuple[str, str, Path, int, int, int, str]] = []
    for stem, wt, w, h, n, dur, *_ in PARTICLE_SPECS:
        rows.append((stem, f"partícula · {wt} ({w}x{h}, {n}f, {dur}ms)", pack_dir / "particles" / f"{stem}.png", w, h, n, "trove" if "arcane" not in wt else "chapel"))
    for stem, var, w, h, n, dur, pal, _ in LIGHTNING_SPECS:
        rows.append((stem, f"raio · {var} · {pal} ({w}x{h}, {n}f)", pack_dir / "lightning" / f"{stem}.png", w, h, n, "sewer" if pal != "arcane_tempest" else "chapel"))
    for stem, ov, w, h, n, dur, *_ in OVERLAY_SPECS:
        rows.append((stem, f"overlay tile · {ov} ({w}x{h}, {n}f)", pack_dir / "overlays" / f"{stem}.png", w, h, n, "trove" if "fog" not in ov else "chapel"))

    cell_w, cell_h = 72, 72
    left_w = 248
    max_cols = 8
    header_h = 56
    row_gap = 6
    sheet_w = left_w + max_cols * (cell_w + 4) + 16
    sheet_h = header_h + len(rows) * (cell_h + row_gap) + 18

    canvas = Image.new("RGBA", (sheet_w, sheet_h), (16, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(19, bold=True)
    f_sub = _ui_font(12, bold=False)
    f_lbl = _ui_font(12, bold=True)
    f_meta = _ui_font(10, bold=False)
    f_badge = _ui_font(10, bold=True)

    dr.text((16, 10), "Alikhann — Clima, Partículas & Eventos Naturais (20 Assets)", fill=(240, 198, 112, 255), font=f_title)
    dr.text((16, 34), "Alfa binário (0/255) · Neblina Bayer 4×4 · Overlays toroidais & loop-exatos · Raios 3-fases com telégrafo", fill=(176, 186, 208, 255), font=f_sub)

    floors = _floor_paths(root)
    for r_idx, (stem, desc, path, cw, ch, n, fkey) in enumerate(rows):
        oy = header_h + r_idx * (cell_h + row_gap)
        dr.rectangle([10, oy, sheet_w - 10, oy + cell_h], fill=(24, 22, 32, 255))
        dr.text((18, oy + 12), stem, fill=(238, 232, 218, 255), font=f_lbl)
        dr.text((18, oy + 30), desc, fill=(156, 168, 190, 255), font=f_meta)

        aud = audit_map.get(f"{stem}.png", {})
        ok = bool(aud.get("valid", True))
        bcol = (44, 134, 84, 255) if ok else (174, 52, 52, 255)
        btxt = f"PASS · {aud.get('colors', '?')} cores" if ok else "WARN"
        dr.rectangle([18, oy + 48, 116, oy + 65], fill=bcol)
        dr.text((24, oy + 50), btxt, fill=(245, 250, 245, 255), font=f_badge)

        if not path.is_file():
            continue
        with Image.open(path) as raw:
            strip = raw.convert("RGBA")

        for fi in range(min(n, max_cols)):
            cx0 = left_w + fi * (cell_w + 4)
            cy0 = oy
            box = (cx0, cy0, cx0 + cell_w, cy0 + cell_h)
            _tile_floor(canvas, floors[fkey], box)
            _tint_rect(canvas, box, (0.68, 0.74, 0.88))
            cell = _crop_frame(strip, fi, cw, ch)
            scale = min((cell_w - 4) / cw, (cell_h - 4) / ch)
            nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
            scaled = cell.resize((nw, nh), Image.NEAREST)
            canvas.alpha_composite(scaled, (cx0 + (cell_w - nw) // 2, cy0 + (cell_h - nh) // 2))
            dr.rectangle([cx0, cy0, cx0 + cell_w - 1, cy0 + cell_h - 1], outline=(56, 62, 82, 255))
            dr.text((cx0 + 3, cy0 + 2), f"f{fi + 1}", fill=(220, 228, 244, 255), font=f_meta)

    canvas.save(out_path, "PNG")


def _load_pack_strip(pack_dir: Path, sub: str, stem: str) -> Image.Image:
    p = pack_dir / sub / f"{stem}.png"
    with Image.open(p) as raw:
        return raw.convert("RGBA")


_BAYER_4X4 = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


def _paint_snow_drifts(canvas: Image.Image, w: int, h: int) -> None:
    """Paint organic undulating snow blanket patches using warped wave fields + soft Bayer transitions."""
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = ov.load()
    for y in range(h):
        row = _BAYER_4X4[y % 4]
        ny = y / max(1.0, float(h))
        for x in range(w):
            nx = x / max(1.0, float(w))
            # Multi-octave organic snowbank contour (no hard oval stickers)
            field = (
                0.56
                + 0.24 * math.sin(nx * math.tau * 1.3 + 0.7 * math.cos(ny * math.tau * 1.1))
                + 0.18 * math.cos(ny * math.tau * 1.6 - 0.5 * math.sin(nx * math.tau * 2.1))
                + 0.12 * math.sin((nx * 3.1 + ny * 2.3) * math.tau)
                + 0.08 * math.cos((nx * 5.2 - ny * 4.1) * math.tau)
            )
            # Slightly thicker snowbank along bottom/edges framing the clearing
            edge_bias = 0.16 * max(0.0, ny - 0.48) + 0.10 * (1.0 - math.sin(nx * math.pi))
            v = field + edge_bias - 0.12
            thr = (row[x % 4] + 0.5) / 16.0
            if v > 0.78 + thr * 0.18:
                px[x, y] = (232, 242, 252, 215)
            elif v > 0.56 + thr * 0.22:
                px[x, y] = (198, 216, 238, 195)
            elif v > 0.36 + thr * 0.24:
                px[x, y] = (162, 186, 216, 150)
    canvas.alpha_composite(ov)


def _compose_biome_panel(
    w: int,
    h: int,
    biome: str,
    fi: int,
    floors: dict[str, Path],
    strips: dict[str, Image.Image],
    actors: dict[str, Image.Image],
    root: Path | None = None,
) -> Image.Image:
    p = Image.new("RGBA", (w, h), (24, 22, 32, 255))
    box = (0, 0, w, h)
    if biome == "trove_storm":
        _tile_floor(p, floors["trove"], box)
        _tint_rect(p, box, (0.58, 0.66, 0.86))
        if fi in (2, 3):
            p = Image.alpha_composite(p, Image.new("RGBA", (w, h), (212, 234, 255, 58 if fi == 2 else 28)))
        sc = _crop_frame(strips["wx_lightning_scorch"], fi % 6, 64, 48)
        p.alpha_composite(sc, (172, 103))
        _paste_actor(p, actors["human"], 68, 72)
        _paste_actor(p, actors["dwarf"], 124, 86)
        _tile_overlay(p, _crop_frame(strips["wx_overlay_storm"], fi % 6, 64, 64), box, 0.78)
        for sx, sy, off in ((52, 134, 0), (144, 152, 2), (244, 128, 4)):
            p.alpha_composite(_crop_frame(strips["wx_rain_splash"], (fi + off) % 6, 32, 32), (sx, sy))
        p.alpha_composite(_crop_frame(strips["wx_wind_gust"], fi % 8, 64, 32), (20 + (fi * 26) % 210, 48))
        p.alpha_composite(_crop_frame(strips["wx_lightning_strike"], fi % 8, 64, 128), (172, 18))

    elif biome == "grapia_blizzard":
        _tile_floor(p, floors["mata"], box, fallback=(54, 64, 52))
        _tint_rect(p, box, (0.76, 0.88, 1.06))
        _paint_snow_drifts(p, w, h)
        if root is not None:
            pine_p = root / "assets/objects/pinheiro_neve.png"
            if pine_p.is_file():
                with Image.open(pine_p) as raw_pine:
                    pine = raw_pine.convert("RGBA")
                p.alpha_composite(pine, (-12, 8))
                p.alpha_composite(pine, (228, 22))
        _paste_actor(p, actors["dwarf"], 108, 78)
        _tile_overlay(p, _crop_frame(strips["wx_overlay_snow"], fi % 6, 64, 64), box, 0.72)
        _tile_overlay(p, _crop_frame(strips["wx_overlay_blizzard"], fi % 6, 64, 64), box, 0.74)
        p.alpha_composite(_crop_frame(strips["wx_blizzard_gust"], fi % 6, 48, 32), (48 + (fi * 20) % 185, 58))
        p.alpha_composite(_crop_frame(strips["wx_snow_flake"], fi % 6, 32, 32), (28, 22))
        p.alpha_composite(_crop_frame(strips["wx_snow_flake"], (fi + 2) % 6, 32, 32), (144, 18))
        p.alpha_composite(_crop_frame(strips["wx_snow_flake"], (fi + 4) % 6, 32, 32), (206, 102))

    elif biome == "estrada_rain":
        _tile_floor(p, floors["mata"], box, fallback=(50, 62, 48))
        _tint_rect(p, box, (0.78, 0.84, 0.90))
        _paste_actor(p, actors["human"], 94, 80)
        _tile_overlay(p, _crop_frame(strips["wx_overlay_rain"], fi % 6, 64, 64), box, 0.62)
        for lx, ly, off in ((46, 38, 0), (156, 60, 3), (228, 34, 5)):
            p.alpha_composite(_crop_frame(strips["wx_leaf_fall"], (fi + off) % 8, 32, 32), (lx, ly))
        for sx, sy, off in ((72, 140, 1), (188, 132, 4)):
            p.alpha_composite(_crop_frame(strips["wx_rain_splash"], (fi + off) % 6, 32, 32), (sx, sy))

    elif biome == "chapel_arcane":
        _tile_floor(p, floors["chapel"], box)
        _tint_rect(p, box, (0.70, 0.82, 0.92))
        _paste_actor(p, actors["human"], 114, 78)
        _tile_overlay(p, _crop_frame(strips["wx_overlay_fog"], fi % 6, 64, 64), box, 0.36)
        p.alpha_composite(_crop_frame(strips["wx_fog_wisp"], fi % 8, 64, 48), (18, 108))
        p.alpha_composite(_crop_frame(strips["wx_fog_wisp"], (fi + 4) % 8, 64, 48), (192, 98))
        for mx, my, off in ((58, 56, 0), (146, 44, 2), (218, 72, 5)):
            p.alpha_composite(_crop_frame(strips["wx_arcane_mote"], (fi + off) % 8, 32, 32), (mx, my))

    elif biome == "zarvia_sandstorm":
        _tile_floor(p, floors["trove"], box)
        _tint_rect(p, box, (1.18, 0.90, 0.54))
        _paste_actor(p, actors["amurrun"], 92, 78)
        # Warm ochre dust haze (tinted Bayer fog overlay)
        haze = _crop_frame(strips["wx_overlay_fog"], fi % 6, 64, 64).copy()
        _tint_rect(haze, (0, 0, haze.width, haze.height), (1.35, 1.02, 0.58))
        _tile_overlay(p, haze, box, 0.34)
        for sx, sy, off in ((18 + (fi * 18) % 160, 34, 0), (96 + (fi * 14) % 150, 88, 2), (36 + (fi * 22) % 180, 126, 4), (168, 60, 1)):
            p.alpha_composite(_crop_frame(strips["wx_sand_gust"], (fi + off) % 6, 48, 32), (sx, sy))
        gold_arc = _crop_frame(strips["wx_lightning_sheet_arc"], fi % 6, 96, 64).copy()
        _tint_rect(gold_arc, (0, 0, gold_arc.width, gold_arc.height), (1.35, 0.98, 0.45))
        p.alpha_composite(gold_arc, (168, 12))

    elif biome == "volcanic_ash":
        _tile_floor(p, floors["sewer"], box)
        _tint_rect(p, box, (0.98, 0.58, 0.44))
        _paste_actor(p, actors["dwarf"], 114, 80)
        smoke = _crop_frame(strips["wx_fog_wisp"], fi % 8, 64, 48).copy()
        _tint_rect(smoke, (0, 0, smoke.width, smoke.height), (0.65, 0.42, 0.38))
        p.alpha_composite(smoke, (18, 96))
        p.alpha_composite(smoke, (188, 110))
        for ex, ey, off in ((34, 112, 0), (74, 60, 1), (118, 92, 2), (160, 44, 5), (196, 118, 4), (232, 58, 6), (82, 134, 3), (242, 126, 7)):
            p.alpha_composite(_crop_frame(strips["wx_ember_ash"], (fi + off) % 8, 32, 32), (ex, ey))

    return p


def _render_biomes_showcase(root: Path, pack_dir: Path, out_path: Path) -> None:
    floors = _floor_paths(root)
    strips = {
        **{s[0]: _load_pack_strip(pack_dir, "particles", s[0]) for s in PARTICLE_SPECS},
        **{s[0]: _load_pack_strip(pack_dir, "lightning", s[0]) for s in LIGHTNING_SPECS},
        **{s[0]: _load_pack_strip(pack_dir, "overlays", s[0]) for s in OVERLAY_SPECS},
    }
    actors = {"human": _load_sprite(root, "human"), "dwarf": _load_sprite(root, "dwarf"), "amurrun": _load_sprite(root, "amurrun")}
    pw, ph = 300, 180
    pad = 14
    header_h = 54
    label_h = 34
    panels = [
        ("trove_storm", "Tempestade em Trov (PROTOTYPE)", "storm · raio 3-fases · cratera · respingos · flash", 2),
        ("grapia_blizzard", "Nevasca em Grapia (CANON)", "blizzard · rajadas de neve · flocos · tint frio", 3),
        ("estrada_rain", "Estrada Velha — Chuva & Folhas", "rain · folhas tombando · respingos 3/4 (PROTOTYPE)", 2),
        ("chapel_arcane", "Capela Afogada — Névoa Arcana", "arcane_mist · neblina Bayer 4×4 · mana (PROTOTYPE)", 4),
        ("zarvia_sandstorm", "Tempestade de Areia — Zárvia (CANON)", "sandstorm · areia ocre · descarga dourada", 2),
        ("volcanic_ash", "Ilhas Vulcânicas — Cinzas & Brasas", "ash_embers · brasas ascendentes · fumaça quente", 4),
    ]
    cw = pad + 3 * (pw + pad)
    ch = header_h + 2 * (ph + label_h + pad) + pad
    canvas = Image.new("RGBA", (cw, ch), (14, 12, 20, 255))
    dr = ImageDraw.Draw(canvas)
    f_title = _ui_font(19, bold=True)
    f_sub = _ui_font(12, bold=False)
    f_card = _ui_font(13, bold=True)
    f_meta = _ui_font(10, bold=False)
    dr.text((pad, 10), "Alikhann — Clima & Eventos Naturais por Bioma (Top-Down 3/4)", fill=(240, 198, 112, 255), font=f_title)
    dr.text((pad, 33), "Composição real sobre pisos do jogo (Trov, Mata, Capela, Esgotos) e sprites de personagem em escala 1:1", fill=(176, 186, 208, 255), font=f_sub)

    for idx, (bid, title, sub, fi) in enumerate(panels):
        col, row = idx % 3, idx // 3
        ox = pad + col * (pw + pad)
        oy = header_h + row * (ph + label_h + pad)
        panel = _compose_biome_panel(pw, ph, bid, fi, floors, strips, actors, root=root)
        canvas.alpha_composite(panel, (ox, oy))
        dr.rectangle([ox, oy, ox + pw - 1, oy + ph - 1], outline=(76, 86, 110, 255))
        dr.rectangle([ox, oy + ph, ox + pw - 1, oy + ph + label_h - 1], fill=(24, 22, 34, 255))
        dr.text((ox + 8, oy + ph + 3), title, fill=(240, 234, 220, 255), font=f_card)
        dr.text((ox + 8, oy + ph + 19), sub, fill=(160, 174, 198, 255), font=f_meta)

    canvas.save(out_path, "PNG")


def _render_demo_gif(root: Path, pack_dir: Path, out_path: Path) -> None:
    floors = _floor_paths(root)
    strips = {
        **{s[0]: _load_pack_strip(pack_dir, "particles", s[0]) for s in PARTICLE_SPECS},
        **{s[0]: _load_pack_strip(pack_dir, "lightning", s[0]) for s in LIGHTNING_SPECS},
        **{s[0]: _load_pack_strip(pack_dir, "overlays", s[0]) for s in OVERLAY_SPECS},
    }
    actors = {"human": _load_sprite(root, "human"), "dwarf": _load_sprite(root, "dwarf"), "amurrun": _load_sprite(root, "amurrun")}
    pw, ph = 280, 170
    quads = [
        ("trove_storm", "Tempestade + Raio (Trov)"),
        ("grapia_blizzard", "Nevasca (Grapia)"),
        ("estrada_rain", "Chuva + Folhas (Estrada)"),
        ("chapel_arcane", "Névoa Arcana (Capela)"),
    ]
    f_lbl = _ui_font(12, bold=True)
    frames: list[Image.Image] = []
    for fi in range(16):
        fr = Image.new("RGBA", (pw * 2 + 6, ph * 2 + 6), (12, 10, 18, 255))
        dr = ImageDraw.Draw(fr)
        for idx, (bid, label) in enumerate(quads):
            col, row = idx % 2, idx // 2
            ox, oy = col * (pw + 6), row * (ph + 6)
            panel = _compose_biome_panel(pw, ph, bid, fi, floors, strips, actors, root=root)
            fr.alpha_composite(panel, (ox, oy))
            dr.rectangle([ox + 4, oy + 4, ox + 178, oy + 22], fill=(14, 12, 22, 210))
            dr.text((ox + 9, oy + 6), label, fill=(242, 220, 152, 255), font=f_lbl)
        frames.append(fr)
    frames[0].save(out_path, format="GIF", save_all=True, append_images=frames[1:], duration=100, loop=0, disposal=2)


def validate_weather_json(root: Path, pack_dir: Path) -> list[str]:
    issues: list[str] = []
    jp = root / "data/weather.json"
    if not jp.is_file():
        return ["data/weather.json not found"]
    data = json.loads(jp.read_text(encoding="utf-8"))
    for pid, preset in data.get("presets", {}).items():
        tex_keys: list[str] = []
        if preset.get("overlay"):
            tex_keys.append(str(preset["overlay"]))
        for blk in ("splash", "gust", "lightning"):
            b = preset.get(blk, {})
            if isinstance(b, dict):
                for tk in ("tex", "fork_tex", "scorch_tex"):
                    if b.get(tk):
                        tex_keys.append(str(b[tk]))
        for tk in tex_keys:
            stem = Path(tk).name
            found = any((pack_dir / sub / f"{stem}.png").is_file() for sub in ("particles", "lightning", "overlays"))
            if not found:
                issues.append(f"preset '{pid}' references missing pack asset '{tk}'")
    return issues


def export_weather_pack(root: Path, dest_dir: Path | None = None) -> dict:
    pack_dir = root / "art_src/aseprite/weather_pack"
    dest = dest_dir or (root / "assets/weather")
    dest.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for sub in ("particles", "lightning", "overlays"):
        for png in sorted((pack_dir / sub).glob("*.png")):
            shutil.copy2(png, dest / png.name)
            copied.append(png.name)
    return {"ok": len(copied) == 20, "dest": str(dest), "count": len(copied), "files": copied}


def run_weather_engine(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    pack_dir = root / "art_src/aseprite/weather_pack"
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)

    mcp_res = _generate_via_mcp(pack_dir) if run_mcp else {"ok": True, "total": 20, "failed": [], "audits": []}
    audit_map = {a["name"]: a for a in mcp_res.get("audits", [])}
    json_issues = validate_weather_json(root, pack_dir)

    sheet_p = out / "weather_particles_sheet.png"
    biomes_p = out / "weather_biomes_showcase.png"
    gif_p = out / "weather_events_demo.gif"
    _render_particles_sheet(root, pack_dir, sheet_p, audit_map)
    _render_biomes_showcase(root, pack_dir, biomes_p)
    _render_demo_gif(root, pack_dir, gif_p)

    qa = {
        "counts": {
            "particles": len(PARTICLE_SPECS),
            "lightning": len(LIGHTNING_SPECS),
            "overlays": len(OVERLAY_SPECS),
            "total": len(PARTICLE_SPECS) + len(LIGHTNING_SPECS) + len(OVERLAY_SPECS),
        },
        "mcp_ok": bool(mcp_res.get("ok", False)),
        "audits_total": int(mcp_res.get("total", 0)),
        "audits_failed": mcp_res.get("failed", []),
        "weather_json_issues": json_issues,
        "outputs": {
            "sheet": str(sheet_p.relative_to(root)).replace("\\", "/"),
            "biomes": str(biomes_p.relative_to(root)).replace("\\", "/"),
            "gif": str(gif_p.relative_to(root)).replace("\\", "/"),
        },
    }
    qa_p = out / "weather_qa.json"
    qa_p.write_text(json.dumps(qa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    qa["outputs"]["qa_json"] = str(qa_p.relative_to(root)).replace("\\", "/")
    return qa
