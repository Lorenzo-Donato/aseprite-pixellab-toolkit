"""Alikhann Narrative Pose & Pixel-Art Cutscene QA Engine (`tools/art_toolkit`).

Produces (isolated from live game assets):
  - 12 expressive 8-direction x 4-frame cutscene pose packs in `art_src/aseprite/cutscene_poses/`
    covering all 5 species silhouettes (`human`, `dwarf`, `amurrun`, `isok`, `elf`).
  - 4 native 320x180 CineScreen pixel-art cutscene shots (.aseprite + 8-col strip PNG)
    in `art_src/aseprite/cutscene_shots/`.
  - Read-only QA over Alikhann's 9 live `assets/cine/*.png` plates and 13 `data/cutscenes.json` scripts.
  - 4 visual deliverables in `docs/art_reports/`:
      * cutscene_poses_catalog_sheet.png
      * cutscene_8dir_turnaround_sheet.png
      * cutscene_qa_shots_sheet.png
      * cutscene_demo_reel.gif
  - Structured report: `docs/art_reports/cutscene_qa.json`.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

CELL_W, CELL_H = 80, 80
SHOT_W, SHOT_H = 320, 180
STRIP_COLS = 8
LETTERBOX_PX = 20
SUBTITLE_BAND_PX = 29  # CineScreen._who starts at 604/720 -> 151/180

POSE_PACK_SPECS: list[tuple[str, str, str, str]] = [
    ("pose_human_inspect_letter", "inspect_letter", "human", "letter"),
    ("pose_human_lift_ally_brace", "lift_ally_brace", "human", "none"),
    ("pose_human_oath_salute", "oath_salute", "human", "sword"),
    ("pose_human_plead_mercy", "plead_mercy", "human", "none"),
    ("pose_human_triumph_rally", "triumph_rally", "human", "sword"),
    ("pose_dwarf_kneel_oath", "kneel_oath", "dwarf", "sword"),
    ("pose_dwarf_exhausted_lean", "exhausted_lean", "dwarf", "sword"),
    ("pose_amurrun_lantern_raise", "lantern_raise", "amurrun", "lantern"),
    ("pose_amurrun_whisper_conspire", "whisper_conspire", "amurrun", "none"),
    ("pose_isok_grieve_collapse", "grieve_collapse", "isok", "candle"),
    ("pose_isok_point_accuse", "point_accuse", "isok", "none"),
    ("pose_elf_channel_arcane", "channel_arcane", "elf", "orb"),
]

TURNAROUND_POSES = (
    "pose_amurrun_lantern_raise",
    "pose_human_inspect_letter",
    "pose_dwarf_kneel_oath",
    "pose_elf_channel_arcane",
)

DIR_NAMES = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")

CUTSCENE_SHOT_SPECS: list[dict] = [
    {
        "id": "shot_01_carta_portao",
        "title": "A Carta no Portão de Trov",
        "backdrop": "trove_gate",
        "camera": "pan_right",
        "is_transition": False,
        "actors": [
            {"id": "mensageiro", "species": "human", "pose": "inspect_letter", "dir": "E", "x": 112, "y": 134, "prop": "letter"},
            {"id": "guarda_anao", "species": "dwarf", "pose": "lantern_raise", "dir": "W", "x": 208, "y": 134, "prop": "lantern"},
        ],
    },
    {
        "id": "shot_02_vigilia_baixa",
        "title": "Vigília na Baixa Alagada",
        "backdrop": "baixa_water",
        "camera": "dolly_in",
        "is_transition": True,
        "actors": [
            {"id": "socorrista", "species": "human", "pose": "lift_ally_brace", "dir": "E", "x": 112, "y": 132, "prop": "none"},
            {"id": "amurrun_luto", "species": "amurrun", "pose": "grieve_collapse", "dir": "W", "x": 208, "y": 132, "prop": "candle"},
        ],
    },
    {
        "id": "shot_03_sombras_neblina",
        "title": "Sombras na Estrada Velha",
        "backdrop": "mist_road",
        "camera": "pan_left",
        "is_transition": True,
        "actors": [
            {"id": "isok_sentinela", "species": "isok", "pose": "point_accuse", "dir": "E", "x": 110, "y": 132, "prop": "none"},
            {"id": "amurrun_esguio", "species": "amurrun", "pose": "whisper_conspire", "dir": "W", "x": 210, "y": 132, "prop": "none"},
        ],
    },
    {
        "id": "shot_04_eco_cascata",
        "title": "Eco da Cascata Arcana",
        "backdrop": "cascade_chasm",
        "camera": "tilt_up",
        "is_transition": True,
        "actors": [
            {"id": "elfo_arcano", "species": "elf", "pose": "channel_arcane", "dir": "SE", "x": 114, "y": 132, "prop": "orb"},
            {"id": "anao_jurado", "species": "dwarf", "pose": "oath_salute", "dir": "SW", "x": 206, "y": 132, "prop": "sword"},
        ],
    },
]

VALID_SCRIPT_VERBS = {
    "musica", "quadro", "emenda", "mundo", "espera", "texto", "fala", "faixa",
    "nome", "corta", "camera", "volta", "escurece", "clareia", "som", "tremor",
    "faz", "poe", "anda", "olha", "pose", "some", "surge", "luzes",
}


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
from aseprite_mcp.tools import cutscene

async def main():
    tasks = json.loads(sys.stdin.read())
    out = []
    for t in tasks:
        fn = getattr(cutscene, t["tool"])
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
        raise RuntimeError(f"aseprite-mcp cutscene batch failed: {proc.stderr[-800:]}")
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__JSON_OUT__"):
            return json.loads(line[len("__JSON_OUT__"):])
    raise RuntimeError(f"Missing JSON output from cutscene batch: {proc.stdout[-400:]}")


def audit_cutscene_scripts(root: Path) -> dict:
    """Read-only structural audit over all 13 live Alikhann cutscenes in data/cutscenes.json."""
    cs_p = root / "data/cutscenes.json"
    if not cs_p.is_file():
        return {"total": 0, "valid": 0, "issues": ["missing data/cutscenes.json"], "poses_used": {}, "scenes": {}}
    cutscenes = json.loads(cs_p.read_text(encoding="utf-8"))
    quadros = json.loads((root / "data/quadros.json").read_text(encoding="utf-8"))
    actors_d = json.loads((root / "data/actors.json").read_text(encoding="utf-8"))
    rig_d = json.loads((root / "data/rig.json").read_text(encoding="utf-8"))

    known_people = set(actors_d.get("npcs", {})) | set(actors_d.get("enemies", {})) | {"jogador", "chefe"}
    known_anims = {a for c in rig_d.get("chars", {}).values() if isinstance(c, dict) for a in c.get("anims", {})}
    issues: list[str] = []
    poses_used: dict[str, int] = {}
    scenes_meta: dict[str, dict] = {}

    for cid, c in sorted(cutscenes.items()):
        c_issues: list[str] = []
        steps = c.get("steps", [])
        est_sec = 0.0
        for s in steps:
            v = str(s.get("v", ""))
            a = s.get("a", [])
            txt = str(s.get("s", ""))
            if v not in VALID_SCRIPT_VERBS:
                c_issues.append(f"unknown_verb:{v}")
            if v in ("quadro", "emenda") and (not a or a[0] not in quadros):
                c_issues.append(f"missing_plate:{a}")
            if v in ("som", "musica") and a and a[0] != "nada" and not list((root / "assets/audio").glob(f"{a[0]}.*")):
                c_issues.append(f"missing_audio:{a[0]}")
            if v in ("fala", "poe", "anda", "olha", "pose", "some", "surge") and (not a or a[0] not in known_people):
                c_issues.append(f"unknown_actor:{a}")
            if v == "pose" and len(a) >= 2:
                poses_used[a[1]] = poses_used.get(a[1], 0) + 1
                if a[1] not in known_anims:
                    c_issues.append(f"unknown_anim:{a[1]}")
            if v in ("texto", "fala"):
                if not (0 < len(txt) <= 150):
                    c_issues.append(f"bad_subtitle_len:{len(txt)}")
                if "\u2014" in txt or "\u2013" in txt:
                    c_issues.append(f"em_dash:{txt[:24]}")
                est_sec += 1.5 + len(txt) * 0.078
            elif v == "espera" and a:
                est_sec += float(a[0])
            elif v in ("escurece", "clareia") and a:
                est_sec += float(a[0])
            elif v == "quadro":
                est_sec += 1.15
        issues.extend([f"{cid}:{x}" for x in c_issues])
        scenes_meta[cid] = {
            "when": c.get("when", ""),
            "steps": len(steps),
            "est_duration_s": round(est_sec, 1),
            "issues": c_issues,
        }

    valid_n = sum(1 for v in scenes_meta.values() if not v["issues"])
    return {
        "total": len(scenes_meta),
        "valid": valid_n,
        "issues": issues,
        "poses_used": dict(sorted(poses_used.items())),
        "scenes": scenes_meta,
    }


def _generate_packs(root: Path, poses_dir: Path, shots_dir: Path) -> tuple[dict, dict, dict, dict]:
    poses_dir.mkdir(parents=True, exist_ok=True)
    shots_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate 12 pose packs (.png + .aseprite)
    gen_tasks: list[dict] = []
    for stem, pose, sp, prop in POSE_PACK_SPECS:
        gen_tasks.append({
            "tool": "generate_cutscene_pose_sprite",
            "args": {
                "output_filename": str(poses_dir / f"{stem}.png"),
                "pose": pose, "species": sp, "directions": 8, "frames": 4,
                "width": CELL_W, "height": CELL_H, "prop": prop, "fps": 6, "overwrite": True,
            },
        })
        gen_tasks.append({
            "tool": "generate_cutscene_pose_sprite",
            "args": {
                "output_filename": str(poses_dir / f"{stem}.aseprite"),
                "pose": pose, "species": sp, "directions": 8, "frames": 4,
                "width": CELL_W, "height": CELL_H, "prop": prop, "fps": 6, "overwrite": True,
            },
        })
    gen_results = _run_mcp_batch(gen_tasks)

    pose_gen: dict[str, dict] = {}
    audit_tasks: list[dict] = []
    for idx, (stem, *_rest) in enumerate(POSE_PACK_SPECS):
        pose_gen[stem] = gen_results[idx * 2]
        audit_tasks.append({
            "tool": "audit_pose_silhouette",
            "args": {
                "filename": str(poses_dir / f"{stem}.png"),
                "cell_width": CELL_W, "cell_height": CELL_H, "expected_dirs": 8, "max_colors": 32,
            },
        })
    audit_results = _run_mcp_batch(audit_tasks)
    pose_audits = {POSE_PACK_SPECS[i][0]: audit_results[i] for i in range(len(POSE_PACK_SPECS))}

    # 2. Compose 4 cutscene shots (.aseprite + 8-col strip PNG)
    shot_tasks: list[dict] = []
    for spec in CUTSCENE_SHOT_SPECS:
        sid = spec["id"]
        shot_tasks.append({
            "tool": "compose_cutscene_shot",
            "args": {
                "output_filename": str(shots_dir / f"{sid}.aseprite"),
                "shot_spec": spec,
                "width": SHOT_W, "height": SHOT_H, "frames": 8, "fps": 8,
                "letterbox_px": LETTERBOX_PX, "subtitle_safe_px": SUBTITLE_BAND_PX,
                "export_strip": str(shots_dir / f"{sid}_strip.png"),
                "overwrite": True,
            },
        })
    shot_gen_list = _run_mcp_batch(shot_tasks)
    shot_gen = {CUTSCENE_SHOT_SPECS[i]["id"]: shot_gen_list[i] for i in range(len(CUTSCENE_SHOT_SPECS))}

    # 3. Run multi-shot sequence Cutscene QA
    strip_files = [str(shots_dir / f"{s['id']}_strip.png") for s in CUTSCENE_SHOT_SPECS]
    shot_metas = [shot_gen[s["id"]]["shot_meta"] for s in CUTSCENE_SHOT_SPECS]
    [seq_qa] = _run_mcp_batch([{
        "tool": "audit_cutscene_sequence",
        "args": {
            "shot_files": strip_files,
            "shot_metas": shot_metas,
            "expected_width": SHOT_W, "expected_height": SHOT_H,
            "strip_cols": STRIP_COLS, "letterbox_px": LETTERBOX_PX,
            "subtitle_band_px": SUBTITLE_BAND_PX, "max_colors": 64,
        },
    }])

    # 4. Read-only QA over Alikhann's 9 live assets/cine/*.png plates
    quadros = json.loads((root / "data/quadros.json").read_text(encoding="utf-8"))
    live_tasks: list[dict] = []
    live_names: list[str] = []
    for name, meta in sorted(quadros.items()):
        p = root / f"assets/cine/{name}.png"
        if not p.is_file():
            continue
        live_names.append(name)
        live_tasks.append({
            "tool": "audit_cutscene_qa",
            "args": {
                "filename": str(p),
                "expected_width": SHOT_W, "expected_height": SHOT_H,
                "strip_cols": STRIP_COLS, "frame_count": int(meta["n"]),
                "letterbox_px": LETTERBOX_PX, "subtitle_band_px": SUBTITLE_BAND_PX,
                "max_colors": 48,
            },
        })
    live_results = _run_mcp_batch(live_tasks) if live_tasks else []
    live_cine = {live_names[i]: live_results[i] for i in range(len(live_names))}
    return pose_gen, pose_audits, {"shots": shot_gen, "sequence": seq_qa}, live_cine


def _render_poses_catalog(poses_dir: Path, pose_gen: dict, pose_audits: dict, out_path: Path) -> None:
    cols, rows = 3, 4
    card_w, card_h = 384, 152
    pad, header_h = 14, 58
    cw = pad + cols * (card_w + pad)
    ch = header_h + rows * (card_h + pad) + pad
    canvas = Image.new("RGBA", (cw, ch), (14, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_t = _ui_font(20, bold=True)
    f_s = _ui_font(12)
    f_l = _ui_font(12, bold=True)
    f_m = _ui_font(10)

    dr.text((pad, 10), "Alikhann — Catálogo de Poses Narrativas (12 Poses × 5 Espécies × 8 Direções)", fill=(240, 198, 112, 255), font=f_t)
    dr.text((pad, 35), "Célula 80×80 · pés em y=64 · PITCH 20° · alfa binário (0/255) · amostras S / SE / E / N", fill=(176, 188, 210, 255), font=f_s)

    for idx, (stem, pose, sp, prop) in enumerate(POSE_PACK_SPECS):
        ox = pad + (idx % cols) * (card_w + pad)
        oy = header_h + (idx // cols) * (card_h + pad)
        dr.rectangle([ox, oy, ox + card_w - 1, oy + card_h - 1], fill=(24, 24, 34, 255), outline=(66, 74, 96, 255))

        png = poses_dir / f"{stem}.png"
        if png.is_file():
            with Image.open(png) as raw:
                sheet = raw.convert("RGBA")
            for k, d_idx in enumerate((0, 1, 2, 4)):
                cell = sheet.crop((0, d_idx * CELL_H, CELL_W, (d_idx + 1) * CELL_H))
                px0 = ox + 10 + k * 91
                py0 = oy + 44
                dr.rectangle([px0, py0, px0 + 84, py0 + 84], fill=(38, 42, 54, 255), outline=(56, 62, 82, 255))
                # Ground anchor line y=64
                dr.line([(px0 + 4, py0 + 66), (px0 + 80, py0 + 66)], fill=(96, 116, 148, 255))
                canvas.alpha_composite(cell, (px0 + 2, py0 + 2))
                dr.text((px0 + 4, py0 + 3), DIR_NAMES[d_idx], fill=(208, 218, 236, 255), font=f_m)

        aud = pose_audits.get(stem, {})
        gen = pose_gen.get(stem, {})
        sc = aud.get("silhouette_score", 0.0)
        ok = bool(aud.get("valid", False))
        loa = gen.get("south_meta", {}).get("line_of_action_deg", 0.0)
        cols_n = aud.get("metrics", {}).get("unique_colors", "?")
        bcol = (44, 134, 84, 255) if ok else (174, 52, 52, 255)

        dr.text((ox + 10, oy + 7), f"{pose} · {sp}", fill=(242, 234, 216, 255), font=f_l)
        dr.text((ox + 10, oy + 24), f"prop: {prop} · LoA: {loa:+.1f}° · {cols_n} cores", fill=(162, 174, 198, 255), font=f_m)
        dr.rectangle([ox + card_w - 102, oy + 9, ox + card_w - 10, oy + 28], fill=bcol)
        dr.text((ox + card_w - 94, oy + 12), f"PASS · {sc:.0f}" if ok else f"WARN · {sc:.0f}", fill=(245, 250, 245, 255), font=f_m)
        dr.text((ox + 10, oy + 132), f"simetria IoU: {aud.get('metrics', {}).get('mean_mirror_iou', '?')} · altura CV: {aud.get('metrics', {}).get('height_cv', '?')}", fill=(148, 164, 190, 255), font=f_m)

    canvas.save(out_path, "PNG")


def _render_turnaround_sheet(poses_dir: Path, pose_audits: dict, out_path: Path) -> None:
    cw = 16 + 170 + 8 * 88
    ch = 58 + len(TURNAROUND_POSES) * 98 + 16
    canvas = Image.new("RGBA", (cw, ch), (14, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_t = _ui_font(19, bold=True)
    f_s = _ui_font(12)
    f_l = _ui_font(12, bold=True)
    f_m = _ui_font(10)

    dr.text((16, 10), "Alikhann — Turnaround 8 Direções (S → SW) de Poses Emblemáticas", fill=(240, 198, 112, 255), font=f_t)
    dr.text((16, 33), "Linha azul = âncora de solo (y=64) · Verificação de espelho SE↔SW, E↔W, NE↔NW", fill=(176, 188, 210, 255), font=f_s)

    for r_idx, stem in enumerate(TURNAROUND_POSES):
        oy = 58 + r_idx * 98
        dr.rectangle([10, oy, cw - 10, oy + 90], fill=(24, 24, 34, 255), outline=(58, 66, 86, 255))
        aud = pose_audits.get(stem, {})
        m = aud.get("metrics", {})
        dr.text((18, oy + 14), stem.replace("pose_", ""), fill=(240, 232, 214, 255), font=f_l)
        dr.text((18, oy + 34), f"score: {aud.get('silhouette_score', '?')} / 100", fill=(116, 214, 168, 255), font=f_m)
        dr.text((18, oy + 50), f"IoU: {m.get('mean_mirror_iou', '?')}", fill=(166, 182, 206, 255), font=f_m)
        dr.text((18, oy + 66), f"SE/SW: {m.get('mirror_ious', {}).get('SE_SW', '?')}", fill=(148, 164, 190, 255), font=f_m)

        png = poses_dir / f"{stem}.png"
        if not png.is_file():
            continue
        with Image.open(png) as raw:
            sheet = raw.convert("RGBA")
        for d_idx in range(8):
            cell = sheet.crop((0, d_idx * CELL_H, CELL_W, (d_idx + 1) * CELL_H))
            cx0 = 180 + d_idx * 88
            cy0 = oy + 5
            dr.rectangle([cx0, cy0, cx0 + 82, cy0 + 80], fill=(38, 42, 54, 255), outline=(56, 62, 82, 255))
            dr.line([(cx0 + 2, cy0 + 64), (cx0 + 80, cy0 + 64)], fill=(86, 126, 174, 255))
            canvas.alpha_composite(cell, (cx0 + 1, cy0))
            dr.text((cx0 + 4, cy0 + 2), DIR_NAMES[d_idx], fill=(214, 224, 240, 255), font=f_m)

    canvas.save(out_path, "PNG")


def _draw_qa_hud(frame: Image.Image, shot_meta: dict) -> Image.Image:
    im = frame.copy()
    dr = ImageDraw.Draw(im)
    w, h = im.size
    lb = int(shot_meta.get("letterbox_px", LETTERBOX_PX))
    sub_y = int(shot_meta.get("subtitle_safe_y", h - SUBTITLE_BAND_PX))
    # Rule of thirds dashed lines
    for frac in (1 / 3, 2 / 3):
        gx = int(round(w * frac))
        gy = lb + int(round((h - 2 * lb) * frac))
        for y in range(lb, h - lb, 6):
            dr.line([(gx, y), (gx, min(h - lb - 1, y + 2))], fill=(180, 152, 86, 180))
        for x in range(0, w, 6):
            dr.line([(x, gy), (min(w - 1, x + 2), gy)], fill=(180, 152, 86, 180))
    # Subtitle safe band boundary (CineScreen y=151)
    for x in range(0, w, 8):
        dr.line([(x, sub_y), (min(w - 1, x + 4), sub_y)], fill=(238, 108, 92, 230))
    # Head safe bounding boxes
    for ac in shot_meta.get("actors", []):
        hb = ac.get("head_bbox", [0, 0, 0, 0])
        if len(hb) == 4:
            dr.rectangle(hb, outline=(104, 228, 168, 255))
    return im


def _render_shots_qa_sheet(shots_dir: Path, shot_bundle: dict, live_cine: dict, scripts_qa: dict, out_path: Path) -> None:
    shot_gen = shot_bundle.get("shots", {})
    seq = shot_bundle.get("sequence", {})
    seq_shots = seq.get("shots", [])

    pad, header_h, row_h = 14, 62, 198
    cw = pad + 3 * (SHOT_W + 10) + 210
    footer_h = 198
    ch = header_h + len(CUTSCENE_SHOT_SPECS) * (row_h + 8) + footer_h
    canvas = Image.new("RGBA", (cw, ch), (14, 14, 22, 255))
    dr = ImageDraw.Draw(canvas)
    f_t = _ui_font(20, bold=True)
    f_s = _ui_font(12)
    f_l = _ui_font(12, bold=True)
    f_m = _ui_font(10)

    seq_ok = bool(seq.get("valid", False))
    seq_sc = seq.get("sequence_score", 0.0)
    dr.text((pad, 10), "Alikhann — Cutscene QA (Planos 320×180 + Regra dos 180° + Auditoria Live)", fill=(240, 198, 112, 255), font=f_t)
    dr.text((pad, 36), f"Sequência: {'PASS' if seq_ok else 'WARN'} · Score {seq_sc:.1f}/100 · HUD: amarelo=terços, vermelho=faixa legenda CineScreen (y=151), verde=cabeça segura", fill=(176, 188, 210, 255), font=f_s)

    for idx, spec in enumerate(CUTSCENE_SHOT_SPECS):
        sid = spec["id"]
        oy = header_h + idx * (row_h + 8)
        dr.rectangle([pad, oy, cw - pad, oy + row_h - 1], fill=(24, 24, 34, 255), outline=(62, 70, 92, 255))
        strip_p = shots_dir / f"{sid}_strip.png"
        meta = shot_gen.get(sid, {}).get("shot_meta", {})
        qa_r = seq_shots[idx] if idx < len(seq_shots) else {}

        if strip_p.is_file():
            with Image.open(strip_p) as raw:
                strip = raw.convert("RGBA")
            for k, fi in enumerate((0, 3, 7)):
                fr = strip.crop((fi * SHOT_W, 0, (fi + 1) * SHOT_W, SHOT_H))
                if k == 1:
                    fr = _draw_qa_hud(fr, meta)
                fx0 = pad + 8 + k * (SHOT_W + 10)
                fy0 = oy + 9
                canvas.alpha_composite(fr, (fx0, fy0))
                dr.rectangle([fx0, fy0, fx0 + SHOT_W - 1, fy0 + SHOT_H - 1], outline=(82, 92, 118, 255))
                dr.text((fx0 + 4, fy0 + 3), f"f{fi + 1}" + (" · QA HUD" if k == 1 else ""), fill=(240, 224, 162, 255), font=f_m)

        rx = pad + 8 + 3 * (SHOT_W + 10) + 4
        sc = qa_r.get("cutscene_score", 0.0)
        gr = qa_r.get("grade", "?")
        ok = bool(qa_r.get("valid", False))
        m = qa_r.get("metrics", {})
        dr.text((rx, oy + 12), spec["title"], fill=(244, 236, 218, 255), font=f_l)
        dr.text((rx, oy + 30), f"{sid} ({spec['camera']})", fill=(156, 170, 194, 255), font=f_m)
        bcol = (44, 134, 84, 255) if ok else (174, 52, 52, 255)
        dr.rectangle([rx, oy + 48, rx + 128, oy + 69], fill=bcol)
        dr.text((rx + 8, oy + 52), f"{'PASS' if ok else 'WARN'} · {sc:.1f} ({gr})", fill=(245, 250, 245, 255), font=f_m)
        dr.text((rx, oy + 78), f"cores: {m.get('unique_colors', '?')} · boil: {m.get('mean_boil_rate', '?')}", fill=(182, 196, 218, 255), font=f_m)
        dr.text((rx, oy + 96), f"safe zone: {m.get('safe_zone_contrast_share', '?')}", fill=(182, 196, 218, 255), font=f_m)
        dr.text((rx, oy + 114), f"fig/ground: {m.get('figure_ground_contrast', '?')}", fill=(182, 196, 218, 255), font=f_m)
        dr.text((rx, oy + 132), f"eyeline: {'OK' if m.get('eyeline_ok') else 'QUEBRADA'}", fill=(116, 216, 168, 255) if m.get("eyeline_ok") else (238, 108, 92, 255), font=f_m)
        dr.text((rx, oy + 150), f"terços: {m.get('thirds_alignment', '?')}", fill=(182, 196, 218, 255), font=f_m)
        dr.text((rx, oy + 168), f"luma legenda: {m.get('subtitle_band_luma', '?')}", fill=(156, 170, 194, 255), font=f_m)

    # Footer: Live Alikhann assets/cine/*.png + 13 data/cutscenes.json summary
    fy = header_h + len(CUTSCENE_SHOT_SPECS) * (row_h + 8) + 6
    dr.rectangle([pad, fy, cw - pad, ch - 12], fill=(20, 22, 32, 255), outline=(62, 70, 92, 255))
    dr.text((pad + 12, fy + 8), f"Auditoria Read-Only — {len(live_cine)} Placas Reais (assets/cine/) & {scripts_qa.get('valid', 0)}/{scripts_qa.get('total', 0)} Roteiros (data/cutscenes.json)", fill=(240, 198, 112, 255), font=f_l)
    col_x = pad + 12
    for idx, (pname, prep) in enumerate(sorted(live_cine.items())):
        col_i = idx % 3
        row_i = idx // 3
        tx = col_x + col_i * 380
        ty = fy + 34 + row_i * 26
        ok = bool(prep.get("valid"))
        pm = prep.get("metrics", {})
        c_txt = (118, 218, 170, 255) if ok else (238, 168, 104, 255)
        dr.text((tx, ty), f"{pname:16s}  {'PASS' if ok else 'FLAG'}  {prep.get('cutscene_score', 0):5.1f} ({prep.get('grade', '?')})  cores={pm.get('unique_colors', '?')}  boil={pm.get('mean_boil_rate', '?')}", fill=c_txt, font=f_m)

    pu = scripts_qa.get("poses_used", {})
    poses_txt = ", ".join(f"{k}({v}×)" for k, v in pu.items()) or "nenhuma"
    dr.text((pad + 12, fy + 126), f"Poses usadas hoje nos 13 roteiros reais: {poses_txt}  →  +12 novas poses narrativas prontas no toolkit!", fill=(182, 206, 232, 255), font=f_s)
    dr.text((pad + 12, fy + 150), f"Issues em roteiros live: {len(scripts_qa.get('issues', []))} · Regra dos 180° nos 4 planos: {'PASS' if not seq.get('sequence_issues') else ', '.join(seq.get('sequence_issues', []))}", fill=(148, 216, 174, 255) if not scripts_qa.get("issues") else (238, 118, 96, 255), font=f_s)
    canvas.save(out_path, "PNG")


def _render_demo_reel_gif(shots_dir: Path, out_path: Path) -> None:
    frames: list[Image.Image] = []
    f_lbl = _ui_font(16, bold=True)
    for spec in CUTSCENE_SHOT_SPECS:
        sp = shots_dir / f"{spec['id']}_strip.png"
        if not sp.is_file():
            continue
        with Image.open(sp) as raw:
            strip = raw.convert("RGBA")
        for fi in range(8):
            fr = strip.crop((fi * SHOT_W, 0, (fi + 1) * SHOT_W, SHOT_H))
            big = fr.resize((SHOT_W * 2, SHOT_H * 2), Image.Resampling.NEAREST)
            dr = ImageDraw.Draw(big)
            dr.text((16, 10), spec["title"], fill=(242, 214, 134, 255), font=f_lbl)
            frames.append(big)
    if frames:
        frames[0].save(out_path, format="GIF", save_all=True, append_images=frames[1:], duration=125, loop=0, disposal=2)


def run_cutscene_pose_engine(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    poses_dir = root / "art_src/aseprite/cutscene_poses"
    shots_dir = root / "art_src/aseprite/cutscene_shots"
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)

    scripts_qa = audit_cutscene_scripts(root)
    if run_mcp:
        pose_gen, pose_audits, shot_bundle, live_cine = _generate_packs(root, poses_dir, shots_dir)
    else:
        pose_gen, pose_audits, shot_bundle, live_cine = {}, {}, {"shots": {}, "sequence": {"valid": True, "sequence_score": 0.0, "shots": [], "sequence_issues": []}}, {}

    cat_p = out / "cutscene_poses_catalog_sheet.png"
    turn_p = out / "cutscene_8dir_turnaround_sheet.png"
    qa_sheet_p = out / "cutscene_qa_shots_sheet.png"
    gif_p = out / "cutscene_demo_reel.gif"

    if pose_audits:
        _render_poses_catalog(poses_dir, pose_gen, pose_audits, cat_p)
        _render_turnaround_sheet(poses_dir, pose_audits, turn_p)
    if shot_bundle.get("shots"):
        _render_shots_qa_sheet(shots_dir, shot_bundle, live_cine, scripts_qa, qa_sheet_p)
        _render_demo_reel_gif(shots_dir, gif_p)

    pose_scores = [v.get("silhouette_score", 0.0) for v in pose_audits.values()]
    avg_pose_score = round(sum(pose_scores) / len(pose_scores), 2) if pose_scores else 0.0
    poses_ok = all(v.get("valid", False) for v in pose_audits.values()) if pose_audits else False
    seq_ok = bool(shot_bundle.get("sequence", {}).get("valid", False))
    live_ok = all(v.get("valid", False) for v in live_cine.values()) if live_cine else False

    report = {
        "ok": poses_ok and seq_ok and len(scripts_qa.get("issues", [])) == 0,
        "counts": {
            "poses": len(POSE_PACK_SPECS),
            "species": 5,
            "shots": len(CUTSCENE_SHOT_SPECS),
            "live_cine_plates": len(live_cine),
            "live_cutscenes": scripts_qa.get("total", 0),
        },
        "avg_pose_silhouette_score": avg_pose_score,
        "poses_all_valid": poses_ok,
        "sequence_qa": shot_bundle.get("sequence", {}),
        "live_cine_ok": live_ok,
        "live_cine_plates": {k: {"valid": v.get("valid"), "score": v.get("cutscene_score"), "grade": v.get("grade"), "issues": v.get("issues", []), "metrics": v.get("metrics", {})} for k, v in live_cine.items()},
        "scripts_qa": scripts_qa,
        "pose_audits": {k: {"valid": v.get("valid"), "score": v.get("silhouette_score"), "issues": v.get("issues", []), "metrics": v.get("metrics", {})} for k, v in pose_audits.items()},
        "outputs": {
            "poses_catalog": str(cat_p.relative_to(root)).replace("\\", "/"),
            "turnaround_8dir": str(turn_p.relative_to(root)).replace("\\", "/"),
            "shots_qa_sheet": str(qa_sheet_p.relative_to(root)).replace("\\", "/"),
            "demo_reel_gif": str(gif_p.relative_to(root)).replace("\\", "/"),
        },
    }
    qa_json = out / "cutscene_qa.json"
    qa_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["outputs"]["qa_json"] = str(qa_json.relative_to(root)).replace("\\", "/")
    return report
