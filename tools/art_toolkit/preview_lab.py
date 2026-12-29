"""Sprite Preview Lab: renders composite contact sheets over real floors + standalone HTML inspector."""

import base64
import json
from pathlib import Path

from . import equipment_engine, png_io

BG_FLOORS = [
    ("trove", "art_src/tex_floor_trove.png"),
    ("sewer", "art_src/tex_floor_sewer.png"),
    ("chapel", "art_src/tex_floor_chapel.png"),
]

SAMPLES = [
    ("human", ["human/skin0", "human/iron_full"], ["human_face0"]),
    ("human_f", ["human_f/skin0", "human_f/iron_full"], ["human_f_face0"]),
    ("isok", ["isok/skin0", "isok/leather_full"], ["isok_face0"]),
    ("isok_f", ["isok_f/skin0", "isok_f/leather_full"], ["isok_f_face0"]),
    ("goblin", ["goblin/skin0", "goblin/leather_full"], ["goblin_face0", "goblin_orelha0"]),
    ("amurrun", ["amurrun/skin0", "amurrun/robe_full"], ["amurrun_face0", "amurrun_orelha0"]),
    ("elfo", ["elfo/skin0"], ["human_face0", "elfo_orelha0"]),
    ("anao", ["anao/skin0"], ["human_face0", "human_barba_cheia"]),
    ("halfling", ["halfling/skin0"], ["human_face0", "halfling_orelha0"]),
]


def _draw_cross(w: int, h: int, buf: bytearray, cx: int, cy: int, color: tuple[int, int, int, int]) -> None:
    for d in range(-3, 4):
        png_io.set_pixel(w, h, buf, cx + d, cy, color)
        png_io.set_pixel(w, h, buf, cx, cy + d, color)


def generate_preview(root: Path, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cell = 80
    scale = 2
    tile = cell * scale
    cols = 8
    rows = len(SAMPLES)
    sheet_w = cols * tile
    sheet_h = rows * tile
    canvas = png_io.make_canvas(sheet_w, sheet_h, (24, 22, 30, 255))

    floor_buf = None
    floor_path = root / "art_src/tex_floor_trove.png"
    if floor_path.exists():
        fw, fh, frgba = png_io.read_png(floor_path)
        floor_buf = (fw, fh, frgba)

    rig = json.loads((root / "data/rig.json").read_text(encoding="utf-8"))
    for r_idx, (body_id, layers, heads) in enumerate(SAMPLES):
        spec = rig["chars"][body_id]
        while isinstance(spec, str):
            spec = rig["chars"][spec]
        fx = int(spec["fx"])
        fy = int(spec["fy"])
        for d_idx in range(cols):
            ox, oy = d_idx * tile, r_idx * tile
            if floor_buf is not None:
                fw, fh, frgba = floor_buf
                for ty in range(0, tile, fh):
                    for tx in range(0, tile, fw):
                        sub = png_io.crop(fw, fh, frgba, 0, 0, min(fw, tile - tx), min(fh, tile - ty))
                        png_io.composite(sheet_w, sheet_h, canvas, min(fw, tile - tx), min(fh, tile - ty), sub, ox + tx, oy + ty)
            cw, ch, frame = equipment_engine.compose_character_frame(root, body_id, layers, heads, "idle", 0, d_idx)
            sw, sh, scaled = png_io.scale_nn(cw, ch, frame, scale)
            png_io.composite(sheet_w, sheet_h, canvas, sw, sh, scaled, ox, oy)
            # Mark feet pivot anchor
            _draw_cross(sheet_w, sheet_h, canvas, ox + fx * scale, oy + fy * scale, (255, 220, 80, 255))

    sheet_path = out_dir / "preview_sheet.png"
    png_io.write_png(sheet_path, sheet_w, sheet_h, canvas)

    b64 = base64.b64encode(sheet_path.read_bytes()).decode("ascii")
    html_path = out_dir / "preview_lab.html"
    labels = ", ".join(s[0] for s in SAMPLES)
    html_content = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Alikhann — Sprite Preview Lab (Stray Byte Studios)</title>
<style>
  body {{ background: #121018; color: #e8dec8; font-family: system-ui, sans-serif; margin: 20px; }}
  h1 {{ color: #ebb85e; margin-bottom: 4px; }}
  .bar {{ display: flex; gap: 12px; margin: 14px 0; flex-wrap: wrap; align-items: center; }}
  button {{ background: #262130; color: #e8dec8; border: 1px solid #8a6d3b; padding: 6px 12px; cursor: pointer; }}
  .stage {{ display: inline-block; padding: 12px; border: 1px solid #594a30; overflow: auto; max-width: 96vw; }}
  img {{ image-rendering: pixelated; display: block; }}
  .muted {{ color: #a89f90; font-size: 0.9rem; }}
</style>
</head>
<body>
<h1>Alikhann — Sprite Preview Lab</h1>
<p class="muted">Linhas: {labels} | Colunas: S, SE, E, NE, N, NW, W, SW | Cruz dourada = pivô dos pés (fx, fy)</p>
<div class="bar">
  <button onclick="setZoom(0.5)">Escala 1× real</button>
  <button onclick="setZoom(1)">Escala 2×</button>
  <button onclick="setZoom(2)">Escala 4×</button>
  <button onclick="setBg('#121018')">Fundo escuro</button>
  <button onclick="setBg('#2b3328')">Fundo Trov</button>
  <button onclick="setBg('#4c4850')">Fundo neutro</button>
</div>
<div class="stage" id="stage" style="background:#121018">
  <img id="sheet" src="data:image/png;base64,{b64}" width="{sheet_w}" height="{sheet_h}" alt="Sprite Preview Sheet">
</div>
<script>
const img = document.getElementById('sheet');
const stage = document.getElementById('stage');
const W = {sheet_w}, H = {sheet_h};
function setZoom(k) {{ img.style.width = (W * k) + 'px'; img.style.height = (H * k) + 'px'; }}
function setBg(c) {{ stage.style.background = c; }}
</script>
</body>
</html>
"""
    html_path.write_text(html_content, encoding="utf-8")
    return sheet_path, html_path
