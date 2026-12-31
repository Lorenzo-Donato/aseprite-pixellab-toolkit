"""VFX & Particle Engine for Alikhann Art Toolkit.

Provides:
  - Non-destructive audit of all live assets/fx/*.png sheets.
  - Editable VFX & looping projectile study pack generation via aseprite-mcp's vfx.py
    into art_src/aseprite/vfx_studies/ (never overwrites production assets/fx/).
  - Visual contact sheet (vfx_contact_sheet.png) + interactive HTML inspector (vfx_lab.html).
  - Non-destructive 8-direction symmetry diagnostic overlay (symmetry_diagnostic.png).
"""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

PARTICLE_STUDIES = [
    ("hit_spark", 64, 8, 55),
    ("slash_arc", 64, 8, 50),
    ("fire_burst", 64, 8, 65),
    ("ice_shatter", 64, 8, 60),
    ("arcane_pulse", 64, 8, 65),
    ("blood_splatter", 64, 8, 55),
    ("poison_cloud", 64, 8, 80),
    ("dust_puff", 64, 8, 70),
]

PROJECTILE_STUDIES = [
    ("fireball", 32, 6, 70),
    ("arcane_bolt", 32, 6, 65),
    ("shadow_orb", 32, 6, 75),
    ("ice_shard", 32, 6, 65),
]


def _detect_grid(w: int, h: int, name: str) -> tuple[int, int, int, int]:
    """Return (cell_w, cell_h, cols, rows) for known Alikhann FX sheets."""
    if name == "impactos":
        return 96, 96, 4, 2
    if w >= h and w % h == 0:
        return h, h, w // h, 1
    return w, h, 1, 1


def audit_project_vfx(root: Path) -> dict:
    """Audit all live assets/fx/*.png sheets without modifying any production file."""
    from PIL import Image

    fx_dir = root / "assets/fx"
    items: list[dict] = []
    half_alpha_sheets: list[str] = []
    edge_bleed_sheets: list[str] = []

    for p in sorted(fx_dir.glob("*.png")):
        with Image.open(p) as raw:
            im = raw.convert("RGBA")
        w, h = im.size
        cw, ch, cols, rows = _detect_grid(w, h, p.stem)
        colors: set[tuple[int, int, int]] = set()
        half_alpha = 0
        areas: list[int] = []
        bleed_frames: list[int] = []

        fi = 0
        for ry in range(rows):
            for rx in range(cols):
                fi += 1
                cell = im.crop((rx * cw, ry * ch, (rx + 1) * cw, (ry + 1) * ch))
                px = cell.load()
                area = 0
                bleed = False
                for y in range(ch):
                    for x in range(cw):
                        r, g, b, a = px[x, y]
                        if a > 0:
                            area += 1
                            colors.add((r, g, b))
                            if a < 255:
                                half_alpha += 1
                            if x == 0 or y == 0 or x == cw - 1 or y == ch - 1:
                                bleed = True
                areas.append(area)
                if bleed:
                    bleed_frames.append(fi)

        if half_alpha > 0:
            half_alpha_sheets.append(p.name)
        if bleed_frames:
            edge_bleed_sheets.append(p.name)
        max_a = max(areas) if areas else 0
        items.append({
            "name": p.name,
            "sheet_size": [w, h],
            "cell_size": [cw, ch],
            "frames": cols * rows,
            "unique_colors": len(colors),
            "half_alpha_pixels": half_alpha,
            "peak_frame": (areas.index(max_a) + 1) if max_a else 0,
            "max_area_px": max_a,
            "edge_bleed_frames": bleed_frames,
            "areas": areas,
        })

    return {
        "total_sheets": len(items),
        "half_alpha_sheets": half_alpha_sheets,
        "edge_bleed_sheets": edge_bleed_sheets,
        "sheets": items,
    }


def build_vfx_studies(root: Path) -> dict:
    """Generate editable .aseprite + horizontal .png VFX studies via aseprite-mcp's vfx.py."""
    if not MCP_DIR.is_dir() or not UV_EXE.is_file():
        return {"ok": False, "error": "aseprite-mcp or uv.exe not found", "studies": []}

    study_dir = root / "art_src/aseprite/vfx_studies"
    study_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "out_dir": str(study_dir),
        "particles": PARTICLE_STUDIES,
        "projectiles": PROJECTILE_STUDIES,
    }
    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import vfx

cfg = json.loads({json.dumps(json.dumps(payload))})
out = Path(cfg["out_dir"])

async def main():
    results = []
    for preset, size, frames, dur in cfg["particles"]:
        ase = out / f"{{preset}}.aseprite"
        png = out / f"{{preset}}.png"
        await vfx.generate_particle_vfx(str(ase), preset=preset, width=size, height=size, frames=frames, duration_ms=dur, overwrite=True)
        await vfx.export_vfx_strip(str(ase), str(png), overwrite=True)
        aud = json.loads(await vfx.audit_vfx_sheet(str(png), max_colors=16, expect_dissipation=True))
        results.append({{"kind": "particle", "preset": preset, "valid": aud["valid"], "summary": aud["summary"], "warnings": aud["warnings"]}})
    for preset, size, frames, dur in cfg["projectiles"]:
        ase = out / f"{{preset}}.aseprite"
        png = out / f"{{preset}}.png"
        await vfx.generate_projectile_vfx(str(ase), preset=preset, width=size, height=size, frames=frames, duration_ms=dur, overwrite=True)
        await vfx.export_vfx_strip(str(ase), str(png), overwrite=True)
        aud = json.loads(await vfx.audit_vfx_sheet(str(png), max_colors=16, expect_loop=True))
        results.append({{"kind": "projectile", "preset": preset, "valid": aud["valid"], "summary": aud["summary"], "warnings": aud["warnings"]}})
    print(json.dumps({{"ok": True, "studies": results}}))

asyncio.run(main())
"""
    proc = subprocess.run(
        [str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script],
        capture_output=True, text=True, timeout=180,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-500:] or proc.stdout[-500:], "studies": []}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def render_vfx_contact_sheet(root: Path, out_dir: Path) -> tuple[Path, Path]:
    """Render live assets/fx/ + new editable VFX studies over real Alikhann floor tiles."""
    from PIL import Image, ImageDraw

    out_dir.mkdir(parents=True, exist_ok=True)
    study_dir = root / "art_src/aseprite/vfx_studies"
    fx_dir = root / "assets/fx"

    live_rows = [
        ("live:impactos (parry)", fx_dir / "impactos.png", 96, 96, 4, 0),
        ("live:impactos (hit)", fx_dir / "impactos.png", 96, 96, 4, 96),
        ("live:fire_explosion", fx_dir / "fire_explosion.png", 96, 96, 8, 0),
        ("live:arcane_hit", fx_dir / "arcane_hit.png", 48, 48, 8, 0),
        ("live:ice_burst", fx_dir / "ice_burst.png", 48, 48, 8, 0),
    ]
    study_rows = [(f"study:{p}", study_dir / f"{p}.png", s, s, n, 0) for p, s, n, _ in PARTICLE_STUDIES]
    proj_rows = [(f"proj:{p}", study_dir / f"{p}.png", s, s, n, 0) for p, s, n, _ in PROJECTILE_STUDIES]
    all_rows = [r for r in (live_rows + study_rows + proj_rows) if r[1].is_file()]

    tile = 96
    max_cols = 8
    sheet_w = max_cols * tile + 200
    sheet_h = 26 + len(all_rows) * (tile + 8) + 12
    canvas = Image.new("RGBA", (sheet_w, sheet_h), (18, 15, 22, 255))
    draw = ImageDraw.Draw(canvas)
    draw.text((12, 6), "Alikhann VFX & Particulas — Live assets/fx vs Novos Estudos Editaveis (Aseprite MCP)", fill=(235, 184, 94, 255))

    floors = {}
    for k, rel in (("trove", "art_src/tex_floor_trove.png"), ("sewer", "art_src/tex_floor_sewer.png"), ("chapel", "art_src/tex_floor_chapel.png")):
        fp = root / rel
        if fp.is_file():
            with Image.open(fp) as fraw:
                floors[k] = fraw.convert("RGBA")

    for r_idx, (label, path, cw, ch, n_show, y_off) in enumerate(all_rows):
        oy = 26 + r_idx * (tile + 8)
        bg_key = ("trove", "sewer", "chapel")[r_idx % 3]
        bg_tile = floors.get(bg_key)
        draw.text((12, oy + tile // 2 - 6), label, fill=(224, 214, 196, 255))
        draw.text((12, oy + tile // 2 + 8), f"{cw}x{ch} ({bg_key})", fill=(156, 146, 134, 255))

        with Image.open(path) as raw:
            sheet = raw.convert("RGBA")
        avail = max(1, (sheet.width // cw))
        count = min(max_cols, n_show, avail)
        scale = 2 if cw <= 48 else 1
        dw, dh = cw * scale, ch * scale
        for c_idx in range(count):
            ox = 190 + c_idx * tile
            if bg_tile is not None:
                for ty in range(0, tile, bg_tile.height):
                    for tx in range(0, tile, bg_tile.width):
                        crop = bg_tile.crop((0, 0, min(bg_tile.width, tile - tx), min(bg_tile.height, tile - ty)))
                        canvas.alpha_composite(crop, (ox + tx, oy + ty))
            else:
                draw.rectangle([ox, oy, ox + tile - 1, oy + tile - 1], fill=(38, 34, 46, 255))
            cell = sheet.crop((c_idx * cw, y_off, (c_idx + 1) * cw, y_off + ch))
            scaled = cell.resize((dw, dh), Image.Resampling.NEAREST) if scale != 1 else cell
            canvas.alpha_composite(scaled, (ox + (tile - dw) // 2, oy + (tile - dh) // 2))

    sheet_path = out_dir / "vfx_contact_sheet.png"
    canvas.save(sheet_path, "PNG")
    b64 = base64.b64encode(sheet_path.read_bytes()).decode("ascii")
    html_path = out_dir / "vfx_lab.html"
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Alikhann — VFX & Particles Lab</title>
<style>
  body {{ background:#121018; color:#e8dec8; font-family:system-ui,sans-serif; margin:20px; }}
  h1 {{ color:#ebb85e; margin-bottom:6px; }}
  .bar {{ display:flex; gap:10px; margin:12px 0; }}
  button {{ background:#262130; color:#e8dec8; border:1px solid #8a6d3b; padding:6px 12px; cursor:pointer; }}
  img {{ image-rendering:pixelated; display:block; border:1px solid #594a30; }}
</style>
</head>
<body>
<h1>Alikhann — VFX & Particles Lab</h1>
<div class="bar">
  <button onclick="setZ(0.5)">Escala 0.5x</button>
  <button onclick="setZ(1)">Escala 1x</button>
  <button onclick="setZ(2)">Escala 2x</button>
</div>
<img id="s" src="data:image/png;base64,{b64}" width="{canvas.width}" height="{canvas.height}">
<script>
const el = document.getElementById('s'), W = {canvas.width}, H = {canvas.height};
function setZ(k) {{ el.style.width = (W * k) + 'px'; el.style.height = (H * k) + 'px'; }}
</script>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")
    return sheet_path, html_path


def render_symmetry_diagnostic(root: Path, out_png: Path) -> dict:
    """Non-destructive visual diff overlay comparing E/W, SE/SW, and NE/NW across 6 bodies."""
    from PIL import Image, ImageDraw, ImageOps

    chars = ["human", "human_f", "isok", "isok_f", "elfo", "anao"]
    pairs = [(2, 6, "E_W"), (1, 7, "SE_SW"), (3, 5, "NE_NW")]
    cell = 80
    scale = 2
    tile = cell * scale
    group_w = tile * 3 + 12  # [A, flipped B, diff overlay]
    sheet_w = len(pairs) * group_w + 110
    sheet_h = 34 + len(chars) * (tile + 18)
    canvas = Image.new("RGBA", (sheet_w, sheet_h), (18, 15, 22, 255))
    draw = ImageDraw.Draw(canvas)
    draw.text((10, 6), "Diagnostico de Simetria 8-Dir (Verde=comum | Magenta=so A | Ciano=so B espelhado)", fill=(235, 184, 94, 255))

    rows_stats = {}
    for r, cid in enumerate(chars):
        p = root / f"assets/characters/{cid}/skin0.png"
        if not p.is_file():
            continue
        with Image.open(p) as raw:
            atlas = raw.convert("RGBA")
        oy = 30 + r * (tile + 18)
        draw.text((10, oy + tile // 2 - 6), cid, fill=(232, 222, 200, 255))
        rows_stats[cid] = {}

        for pi, (ia, ib, pname) in enumerate(pairs):
            ox = 98 + pi * group_w
            fa = atlas.crop((0, ia * cell, cell, (ia + 1) * cell))
            fb = ImageOps.mirror(atlas.crop((0, ib * cell, cell, (ib + 1) * cell)))
            ba, bb = fa.getchannel("A").getbbox(), fb.getchannel("A").getbbox()
            diff = Image.new("RGBA", (cell, cell), (28, 25, 34, 255))
            iou = 0.0
            a_only = b_only = shared = 0
            if ba and bb:
                # Align both silhouettes by bottom-center inside diff cell for fair shape comparison.
                ac = fa.crop(ba)
                bc = fb.crop(bb)
                tw = max(ac.width, bc.width)
                th = max(ac.height, bc.height)
                pa = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
                pb = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
                ax0, ay0 = (cell - ac.width) // 2, cell - 10 - ac.height
                bx0, by0 = (cell - bc.width) // 2, cell - 10 - bc.height
                pa.alpha_composite(ac, (ax0, max(0, ay0)))
                pb.alpha_composite(bc, (bx0, max(0, by0)))
                aa = pa.getchannel("A").load()
                ab = pb.getchannel("A").load()
                dp = diff.load()
                for y in range(cell):
                    for x in range(cell):
                        ha, hb = aa[x, y] > 0, ab[x, y] > 0
                        if ha and hb:
                            dp[x, y] = (72, 210, 120, 255)
                            shared += 1
                        elif ha:
                            dp[x, y] = (232, 74, 178, 255)
                            a_only += 1
                        elif hb:
                            dp[x, y] = (78, 224, 232, 255)
                            b_only += 1
                union = shared + a_only + b_only
                iou = round(shared / union, 4) if union else 0.0
                fa_show, fb_show = pa, pb
            else:
                fa_show, fb_show = fa, fb

            for k, im_part in enumerate((fa_show, fb_show, diff)):
                px_x = ox + k * tile
                draw.rectangle([px_x, oy, px_x + tile - 1, oy + tile - 1], fill=(32, 28, 38, 255))
                canvas.alpha_composite(im_part.resize((tile, tile), Image.Resampling.NEAREST), (px_x, oy))
            draw.text((ox + 2, oy + tile + 2), f"{pname} IoU={iou:.3f} (+{a_only}/-{b_only})", fill=(212, 204, 190, 255))
            rows_stats[cid][pname] = {"iou": iou, "a_only": a_only, "b_only": b_only, "shared": shared}

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, "PNG")
    return {"sheet": str(out_png), "stats": rows_stats}


LEGACY_HALF_ALPHA_FX = (
    "heal_rise.png",
    "mana_spring.png",
    "ice_burst.png",
    "proj_dark.png",
    "proj_ice.png",
)

BAYER_4X4 = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)


def _export_multiframe_aseprite(sheet_path: Path, cell_w: int, cell_h: int, frames: int, out_ase: Path) -> bool:
    """Convert a horizontal strip PNG into an editable multi-frame .aseprite using Aseprite CLI."""
    from PIL import Image
    from . import aseprite_cli
    import tempfile

    exe = aseprite_cli.find_aseprite()
    if not exe:
        return False
    out_ase.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        with Image.open(sheet_path) as raw:
            sheet = raw.convert("RGBA")
        frame_files: list[Path] = []
        for fi in range(frames):
            fp = td_p / f"f_{fi}.png"
            sheet.crop((fi * cell_w, 0, (fi + 1) * cell_w, cell_h)).save(fp, "PNG")
            frame_files.append(fp)
        lines = [
            f"local spr = Sprite({cell_w}, {cell_h}, ColorMode.RGB)",
            'local lyr = spr.layers[1]; lyr.name = "fx"',
        ]
        for _ in range(max(0, frames - 1)):
            lines.append("spr:newFrame()")
        for fi, fp in enumerate(frame_files, start=1):
            esc = fp.as_posix().replace('"', '\\"')
            lines.append(f'local im = Image{{fromFile="{esc}"}}')
            lines.append(f"spr:newCel(lyr, spr.frames[{fi}], im, Point(0, 0))")
            lines.append(f"spr.frames[{fi}].duration = 0.075")
        tag_esc = out_ase.stem.replace('"', '\\"')
        lines.append(f'local t = spr:newTag(1, {frames}); t.name = "{tag_esc}"')
        out_esc = out_ase.resolve().as_posix().replace('"', '\\"')
        lines.append(f'spr:saveAs("{out_esc}")')
        lua_path = td_p / "pack.lua"
        lua_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        proc = subprocess.run([exe, "-b", "--script", str(lua_path)], capture_output=True, text=True, timeout=30)
        return proc.returncode == 0 and out_ase.is_file()


def clean_legacy_vfx(root: Path, out_dir: Path | None = None) -> dict:
    """Convert the 5 legacy semi-transparent assets/fx/*.png sheets to binary alpha via Bayer 4x4 dithering.

    Reads original pixels from art_src/vfx/<name> when available (if same size) or assets/fx/<name>,
    never alters art_src/vfx/, writes editable multi-frame sources to art_src/aseprite/vfx/,
    and produces docs/art_reports/vfx_cleanup_before_after.png + vfx_cleanup_report.json.
    """
    from PIL import Image, ImageDraw

    fx_dir = root / "assets/fx"
    backup_dir = root / "art_src/vfx"
    ase_dir = root / "art_src/aseprite/vfx"
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    ase_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    before_after_rows: list[tuple[str, Image.Image, Image.Image, int, int, int, int]] = []

    for name in LEGACY_HALF_ALPHA_FX:
        dst = fx_dir / name
        if not dst.is_file():
            continue
        with Image.open(dst) as live_raw:
            live_im = live_raw.convert("RGBA")
        # Prefer untouched backup when identical dimensions so repeated runs stay idempotent.
        src_im = live_im
        bkp = backup_dir / name
        if bkp.is_file():
            with Image.open(bkp) as bkp_raw:
                bkp_im = bkp_raw.convert("RGBA")
            if bkp_im.size == live_im.size:
                bkp_half = sum(bkp_im.getchannel("A").histogram()[1:255])
                if bkp_half > 0:
                    src_im = bkp_im

        w, h = src_im.size
        cw, ch, cols, rows = _detect_grid(w, h, dst.stem)
        frames = cols * rows
        src_px = src_im.load()
        cleaned = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dst_px = cleaned.load()

        before_half = before_opaque = after_opaque = 0
        before_cols: set[tuple[int, int, int]] = set()
        after_cols: set[tuple[int, int, int]] = set()

        for y in range(h):
            brow = BAYER_4X4[y & 3]
            for x in range(w):
                r, g, b, a = src_px[x, y]
                if a == 0:
                    continue
                before_opaque += 1
                before_cols.add((r, g, b))
                if a == 255:
                    dst_px[x, y] = (r, g, b, 255)
                    after_opaque += 1
                    after_cols.add((r, g, b))
                else:
                    before_half += 1
                    threshold = (brow[x & 3] + 0.5) / 16.0
                    if a >= 24 and (a / 255.0) >= threshold:
                        dst_px[x, y] = (r, g, b, 255)
                        after_opaque += 1
                        after_cols.add((r, g, b))

        after_half = sum(cleaned.getchannel("A").histogram()[1:255])
        cleaned.save(dst, "PNG")

        ase_path = ase_dir / f"{dst.stem}.aseprite"
        ase_ok = _export_multiframe_aseprite(dst, cw, ch, frames, ase_path)

        results.append({
            "name": name,
            "size": [w, h],
            "cell_size": [cw, ch],
            "frames": frames,
            "before_half_alpha": before_half,
            "after_half_alpha": after_half,
            "before_opaque": before_opaque,
            "after_opaque": after_opaque,
            "before_colors": len(before_cols),
            "after_colors": len(after_cols),
            "aseprite_source": str(ase_path.relative_to(root)).replace("\\", "/") if ase_ok else None,
        })
        before_after_rows.append((name, src_im, cleaned, cw, ch, frames, before_half))

    # Build visual before/after comparison sheet over real Alikhann floor tiles.
    max_cols = 8
    tile = 96
    row_h = tile + 6
    block_h = row_h * 2 + 24
    sheet_w = 210 + max_cols * tile + 12
    sheet_h = 30 + len(before_after_rows) * block_h + 12
    canvas = Image.new("RGBA", (sheet_w, sheet_h), (18, 15, 22, 255))
    draw = ImageDraw.Draw(canvas)
    draw.text((12, 8), "Limpeza de Alfa Binario (Bayer 4x4) — 5 VFX Legados: ANTES (meio-alfa) vs DEPOIS (binario)", fill=(235, 184, 94, 255))

    floors = {}
    for k, rel in (("trove", "art_src/tex_floor_trove.png"), ("sewer", "art_src/tex_floor_sewer.png"), ("chapel", "art_src/tex_floor_chapel.png")):
        fp = root / rel
        if fp.is_file():
            with Image.open(fp) as fraw:
                floors[k] = fraw.convert("RGBA")

    bg_cycle = ("chapel", "trove", "sewer", "trove", "sewer")
    for idx, (name, b_im, a_im, cw, ch, frames, b_half) in enumerate(before_after_rows):
        by = 30 + idx * block_h
        bg_key = bg_cycle[idx % len(bg_cycle)]
        bg_tile = floors.get(bg_key)
        draw.text((12, by + 2), f"{name}  ({cw}x{ch}, {frames}f, {bg_key})  half-alpha: {b_half} -> 0", fill=(235, 200, 118, 255))
        scale = 2 if cw <= 48 else 1
        dw, dh = cw * scale, ch * scale

        n_show = min(max_cols, frames)
        if frames <= max_cols:
            pick = list(range(frames))
        else:
            pick = [round(i * (frames - 1) / (n_show - 1)) for i in range(n_show)]

        for sub_r, (tag_lbl, src_sheet) in enumerate((("ANTES", b_im), ("DEPOIS", a_im))):
            oy = by + 18 + sub_r * row_h
            col_lbl = (224, 128, 128, 255) if sub_r == 0 else (112, 224, 148, 255)
            draw.text((18, oy + tile // 2 - 6), tag_lbl, fill=col_lbl)
            draw.text((18, oy + tile // 2 + 8), "meio-alfa" if sub_r == 0 else "binario", fill=(168, 158, 148, 255))
            for ci, fi in enumerate(pick):
                ox = 200 + ci * tile
                if bg_tile is not None:
                    for ty in range(0, tile, bg_tile.height):
                        for tx in range(0, tile, bg_tile.width):
                            crop = bg_tile.crop((0, 0, min(bg_tile.width, tile - tx), min(bg_tile.height, tile - ty)))
                            canvas.alpha_composite(crop, (ox + tx, oy + ty))
                else:
                    draw.rectangle([ox, oy, ox + tile - 1, oy + tile - 1], fill=(38, 34, 46, 255))
                cell = src_sheet.crop((fi * cw, 0, (fi + 1) * cw, ch))
                scaled = cell.resize((dw, dh), Image.Resampling.NEAREST) if scale != 1 else cell
                canvas.alpha_composite(scaled, (ox + (tile - dw) // 2, oy + (tile - dh) // 2))

    sheet_path = out / "vfx_cleanup_before_after.png"
    canvas.save(sheet_path, "PNG")
    report_path = out / "vfx_cleanup_report.json"
    report = {
        "total_cleaned": len(results),
        "total_before_half_alpha": sum(r["before_half_alpha"] for r in results),
        "total_after_half_alpha": sum(r["after_half_alpha"] for r in results),
        "method": "Bayer 4x4 ordered alpha dithering (a >= 24 and a/255 >= T)",
        "files": results,
        "outputs": {
            "before_after_png": str(sheet_path.relative_to(root)).replace("\\", "/"),
            "report_json": str(report_path.relative_to(root)).replace("\\", "/"),
        },
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def run_vfx_pipeline(root: Path, out_dir: Path | None = None) -> dict:
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    live = audit_project_vfx(root)
    studies = build_vfx_studies(root)
    sheet_p, html_p = render_vfx_contact_sheet(root, out)
    report = {
        "live_audit": live,
        "studies_ok": bool(studies.get("ok")),
        "studies_count": len(studies.get("studies", [])),
        "studies": studies.get("studies", []),
        "error": studies.get("error"),
        "outputs": {
            "sheet": str(sheet_p.relative_to(root)).replace("\\", "/"),
            "lab_html": str(html_p.relative_to(root)).replace("\\", "/"),
            "json": str((out / "vfx_report.json").relative_to(root)).replace("\\", "/"),
        },
    }
    (out / "vfx_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report
