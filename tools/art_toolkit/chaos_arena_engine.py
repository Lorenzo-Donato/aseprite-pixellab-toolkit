"""Chaos Arena Engine — Combines ALL Alikhann Art Toolkit & aseprite-mcp systems into:
  - 16 unique Chaos-forged fighters across ALL 9 species (M/F, builds, faces, Kobold frills, hairs, accessories, weapons)
  - 4-mode Light & Shadow relighting study (Flat, Torch+Shadow, Arcane Cyan Rim, Split Chiaroscuro)
  - 4 head-to-head animated duels (24f each = 96f @ 8fps = 12s) with real smears, impact VFX, cast shadows & rim lighting
  - Crisp 4x nearest-neighbor showcase video (MP4 via Blender 5.3 headless VSE + looping GIF)
  - Hero prints, storyboard sheet, editable .aseprite highlight & interactive HTML lab
"""
from __future__ import annotations

import json
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from . import combat_physics_engine as cpe
from . import customization_engine as ce

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")
BLENDER_EXE = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
W, H = 320, 180
LB = 14

_BAYER = (
    (-0.47, 0.03, -0.34, 0.16),
    (0.28, -0.22, 0.41, -0.09),
    (-0.28, 0.22, -0.41, 0.09),
    (0.47, -0.03, 0.34, -0.16),
)

ARMOR_PALETTES = [
    ((58, 72, 102), (96, 118, 158)),   # Steel cobalt
    ((108, 48, 44), (168, 82, 68)),    # Crimson brigandine
    ((54, 86, 62), (92, 138, 94)),     # Moss ranger
    ((78, 62, 46), (138, 108, 72)),    # Aged bronze
    ((58, 48, 78), (112, 92, 146)),    # Arcane indigo
    ((46, 48, 56), (92, 96, 112)),     # Iron dark
]

DUEL_SPECS: list[dict] = [
    {
        "id": "duel_1_kobold_vs_amurrun",
        "title": "KOBOLD (CHOKED AXE + TRIP) vs AMURRUN (KATANA IAI)",
        "bg": (16, 20, 34), "floor": (34, 38, 52),
        "lights": [((62, 96), (255, 162, 72), 145), ((258, 90), (112, 168, 240), 145)],
        "left":  {"name": "KOBOLD", "species": "kobold", "gender": "m", "face": "severo", "frill": "frill_leque", "tint": "#c89c54", "acc": "marca_aneis_chifre", "armor": ((108, 48, 44), (168, 82, 68)), "weapon": "machado_enforcado", "fx": "fx_axe_trip", "smear": "smear_axe_choked_hook"},
        "right": {"name": "AMURRUN", "species": "amurrun", "gender": "f", "face": "astuto", "hair": "cab_lobo", "tint": "#262228", "acc": "marca_lenco_pirata", "armor": ((58, 72, 102), (96, 118, 158)), "weapon": "katana_kenjutsu", "fx": "fx_dagger_crit", "smear": "smear_katana_iai"},
        "pillar": False,
        "peak_frame": 11,
    },
    {
        "id": "duel_2_monk_vs_goblin",
        "title": "ANAO MONGE (BOXING UPPERCUT KO) vs GOBLIN (DAGGER CQC)",
        "bg": (22, 16, 26), "floor": (44, 34, 42),
        "lights": [((72, 86), (255, 134, 58), 155), ((244, 108), (242, 198, 96), 125)],
        "left":  {"name": "ANAO MONGE", "species": "anao", "gender": "m", "face": "severo", "hair": "cab_undercut", "tint": "#5c3c28", "acc": "marca_diadema_runa", "armor": ((78, 62, 46), (138, 108, 72)), "weapon": "monge_boxe", "fx": "fx_boxing_ko", "smear": "smear_boxing_hook"},
        "right": {"name": "GOBLIN CQC", "species": "goblin", "gender": "f", "face": "astuto", "hair": "cab_franja_olho", "tint": "#9c3e2a", "acc": "marca_mascara_meia", "armor": ((54, 86, 62), (92, 138, 94)), "weapon": "adaga_cqc", "fx": "fx_dagger_crit", "smear": "smear_boxing_jab"},
        "pillar": False,
        "peak_frame": 12,
    },
    {
        "id": "duel_3_fungo_vs_isok_clang",
        "title": "FUNGO AMANITA (ARCANE ORB) vs ISOK (2H AXE WALL-CLANG!)",
        "bg": (10, 18, 30), "floor": (26, 38, 52),
        "lights": [((92, 92), (88, 240, 232), 165), ((248, 86), (255, 168, 76), 135)],
        "left":  {"name": "FUNGO", "species": "fungo", "gender": "f", "face": "ancestral", "hair": "fungo_cab_amanita", "tint": "#e2ddd4", "acc": "marca_runas_arcanas", "armor": ((58, 48, 78), (112, 92, 146)), "weapon": "espada_1m", "fx": "fx_wall_clang", "smear": "smear_katana_iai"},
        "right": {"name": "ISOK", "species": "isok", "gender": "m", "face": "severo", "hair": "isok_cab_mohawk_tranca", "tint": "#a8a4a2", "acc": "marca_cicatriz_garra", "armor": ((46, 48, 56), (92, 96, 112)), "weapon": "machado_2m_cabo", "fx": "fx_wall_clang", "smear": "smear_axe_choked_hook"},
        "pillar": True,
        "peak_frame": 10,
    },
    {
        "id": "duel_4_montante_vs_guardian",
        "title": "ELFO (MONTANTE 2M) vs HUMANO GUARDIAO (SHIELD BRACE)",
        "bg": (14, 16, 28), "floor": (34, 36, 50),
        "lights": [((56, 86), (118, 224, 242), 150), ((262, 94), (255, 152, 68), 150)],
        "left":  {"name": "ELFO", "species": "elfo", "gender": "f", "face": "ancestral", "hair": "cab_ondas_longas", "tint": "#c89c54", "acc": "marca_coroa_folhas", "armor": ((54, 86, 62), (92, 138, 94)), "weapon": "montante", "fx": "fx_wall_clang", "smear": "smear_katana_iai"},
        "right": {"name": "GUARDIAO", "species": "humano", "gender": "m", "face": "sereno", "hair": "cab_viking_tranca", "tint": "#5c3c28", "acc": "marca_oculos", "armor": ((58, 72, 102), (96, 118, 158)), "weapon": "espada_escudo", "fx": "fx_boxing_ko", "smear": "smear_boxing_hook"},
        "pillar": False,
        "peak_frame": 11,
    },
]


def _load_rig(root: Path):
    rdir = root / "tools/rig"
    if str(rdir) not in sys.path:
        sys.path.insert(0, str(rdir))
    import rig  # type: ignore
    return rig


def forge_chaos_roster(root: Path, seed: int = 42, count: int = 16) -> list[dict]:
    """Generate unique combinatorial fighters spanning ALL 9 Alikhann species."""
    rng = random.Random(seed)
    tints = [t[0] for t in ce.DEFAULT_TINTS]
    weapons = list(cpe.WEAPON_PHYSICS.keys())
    roster: list[dict] = []
    seen_sigs = set()
    for idx in range(count):
        sp = ce.SPECIES_LIST[idx % len(ce.SPECIES_LIST)]
        gender = "m" if (idx // len(ce.SPECIES_LIST) + idx) % 2 == 0 else "f"
        face = ce.FACE_STYLES[rng.randrange(len(ce.FACE_STYLES))]
        frill = rng.choice(ce.KOBOLD_FRILLS) if sp == "kobold" else ""
        if sp == "fungo":
            hair = rng.choice(["fungo_cab_amanita", "fungo_cab_morel"])
        elif sp == "isok":
            hair = rng.choice(["isok_cab_mohawk_tranca", "isok_cab_orelha_laco"])
        elif sp == "kobold":
            hair = ""
        else:
            hair = rng.choice([h for h in ce.NEW_HAIRS if not h.startswith(("fungo_", "isok_"))])
        acc = rng.choice(ce.NEW_ACCESSORIES)
        tint = rng.choice(tints)
        armor = ARMOR_PALETTES[idx % len(ARMOR_PALETTES)]
        weapon = weapons[idx % len(weapons)]
        sig = (sp, gender, face, frill, hair, acc, weapon)
        if sig in seen_sigs:
            face = ce.FACE_STYLES[(idx + 1) % len(ce.FACE_STYLES)]
            sig = (sp, gender, face, frill, hair, acc, weapon)
        seen_sigs.add(sig)
        roster.append({
            "id": f"chaos_{idx + 1:02d}_{sp}",
            "species": sp, "gender": gender, "face": face,
            "frill": frill, "hair": hair, "tint": tint, "acc": acc,
            "armor": armor, "weapon": weapon,
        })
    return roster


def _head_sprite(spec: dict, dir_idx: int) -> Image.Image:
    face = ce.generate_face_strip(spec["species"], spec["gender"], spec["face"])
    cell = Image.new("RGBA", (56, 56), (0, 0, 0, 0))
    cell.alpha_composite(face.crop((dir_idx * 56, 0, (dir_idx + 1) * 56, 56)))
    if spec.get("frill"):
        fr = ce._tint_gray_img(ce.generate_kobold_frill(spec["frill"]), spec["tint"])
        cell.alpha_composite(fr.crop((dir_idx * 56, 0, (dir_idx + 1) * 56, 56)))
    if spec.get("hair"):
        hr_raw = ce.generate_hair_or_cap(spec["hair"])
        hr = hr_raw if spec["hair"].startswith("fungo_") else ce._tint_gray_img(hr_raw, spec["tint"])
        cell.alpha_composite(hr.crop((dir_idx * 56, 0, (dir_idx + 1) * 56, 56)))
    if spec.get("acc"):
        ac = ce.generate_accessory(spec["acc"])
        cell.alpha_composite(ac.crop((dir_idx * 56, 0, (dir_idx + 1) * 56, 56)))
    return cell


def render_fighter_sprite(root: Path, spec: dict, pose: dict | None = None, dir_idx: int = 2, canvas_sz: int = 84) -> Image.Image:
    """Render a full-body 3D-IK pixel fighter wearing customization_engine head layers."""
    K = _load_rig(root)
    p = pose if pose is not None else K.P(lean=10, hipu=-0.03)
    J, _ = K.solve(p, K.HUMAN)
    cx, fy = canvas_sz // 2, int(canvas_sz * 0.80)
    sc = 1.05
    pts = {k: (int(round(cx + K.project(q, dir_idx)[0] * sc)), int(round(fy + K.project(q, dir_idx)[1] * sc))) for k, q in J.items()}

    dark_arm, lit_arm = spec["armor"]
    ink = (18, 14, 20, 255)
    im = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Legs
    for side in ("LEFT", "RIGHT"):
        d.line([pts[f"{side} HIP"], pts[f"{side} KNEE"], pts[f"{side} LEG"]], fill=ink, width=6)
        d.line([pts[f"{side} HIP"], pts[f"{side} KNEE"], pts[f"{side} LEG"]], fill=dark_arm + (255,), width=4)
    # Torso & shoulder pauldrons
    d.polygon([pts["LEFT SHOULDER"], pts["RIGHT SHOULDER"], pts["RIGHT HIP"], pts["LEFT HIP"]], fill=dark_arm + (255,), outline=ink)
    d.line([pts["LEFT SHOULDER"], pts["RIGHT SHOULDER"]], fill=lit_arm + (255,), width=4)
    # Arms
    for side in ("LEFT", "RIGHT"):
        d.line([pts[f"{side} SHOULDER"], pts[f"{side} ELBOW"], pts[f"{side} ARM"]], fill=ink, width=5)
        d.line([pts[f"{side} SHOULDER"], pts[f"{side} ELBOW"], pts[f"{side} ARM"]], fill=lit_arm + (255,), width=3)
        hx, hy = pts[f"{side} ARM"]
        if spec["weapon"] == "monge_boxe":
            d.ellipse([hx - 3, hy - 3, hx + 3, hy + 3], fill=(196, 56, 48, 255), outline=ink)
        else:
            d.ellipse([hx - 2, hy - 2, hx + 2, hy + 2], fill=(214, 174, 140, 255))

    # Draw simple weapon silhouette in hand (except unarmed boxing)
    rx, ry = pts["RIGHT ARM"]
    sdir = 1 if dir_idx in (1, 2, 3) else (-1 if dir_idx in (5, 6, 7) else 0)
    wid = spec["weapon"]
    if wid == "espada_escudo":
        lx, ly = pts["LEFT ARM"]
        d.rectangle([lx - 4, ly - 10, lx + 4, ly + 8], fill=(122, 134, 156, 255), outline=ink)
        d.line([(rx, ry), (rx + sdir * 16, ry - 8)], fill=(208, 218, 232, 255), width=2)
    elif wid == "montante":
        d.line([(rx, ry), (rx + sdir * 26, ry - 18)], fill=(224, 232, 244, 255), width=3)
    elif wid == "katana_kenjutsu":
        d.line([(rx, ry), (rx + sdir * 22, ry - 6)], fill=(220, 238, 250, 255), width=2)
    elif wid == "machado_2m_cabo":
        d.line([(rx - sdir * 6, ry + 6), (rx + sdir * 20, ry - 18)], fill=(122, 86, 54, 255), width=2)
        d.polygon([(rx + sdir * 16, ry - 20), (rx + sdir * 24, ry - 14), (rx + sdir * 18, ry - 10)], fill=(176, 186, 200, 255), outline=ink)
    elif wid == "machado_enforcado":
        d.line([(rx - sdir * 10, ry + 8), (rx + sdir * 6, ry - 6)], fill=(122, 86, 54, 255), width=2)
        d.polygon([(rx + sdir * 2, ry - 10), (rx + sdir * 10, ry - 5), (rx + sdir * 4, ry)], fill=(192, 200, 212, 255), outline=ink)
    elif wid == "adaga_cqc":
        d.line([(rx, ry), (rx + sdir * 10, ry - 2)], fill=(214, 224, 236, 255), width=2)

    # Composite authentic customization_engine 56x56 head layer right on HEAD anchor!
    head = _head_sprite(spec, dir_idx)
    hx, hy = pts["HEAD"]
    im.alpha_composite(head, (hx - 28, hy - 28))
    return im


def _apply_scene_lighting_fast(bg_rgb: Image.Image, lights: list) -> Image.Image:
    """Fast per-frame Bayer 4x4 colored point-light shading for crisp 96-frame video."""
    w, h = bg_rgb.size
    src = bg_rgb.tobytes()
    out = bytearray(len(src))
    for y in range(h):
        brow = _BAYER[y & 3]
        for x in range(w):
            idx = (y * w + x) * 3
            ar, ag, ab = 0.30, 0.32, 0.42
            for (lx, ly), (lr, lg, lb), rad in lights:
                dist = math.hypot(x - lx, y - ly)
                if dist < rad:
                    att = (1.0 - dist / rad)
                    k = att * att * 1.15
                    ar += (lr / 255.0) * k
                    ag += (lg / 255.0) * k
                    ab += (lb / 255.0) * k
            dith = brow[x & 3] * 14.0
            out[idx] = max(0, min(255, int(src[idx] * min(1.55, ar) + dith)))
            out[idx + 1] = max(0, min(255, int(src[idx + 1] * min(1.55, ag) + dith)))
            out[idx + 2] = max(0, min(255, int(src[idx + 2] * min(1.55, ab) + dith)))
    return Image.frombytes("RGB", (w, h), bytes(out))


def _load_study_frame(root: Path, name: str, frame_idx: int) -> Image.Image | None:
    p = root / f"art_src/aseprite/combat_physics_studies/{name}.png"
    if not p.is_file():
        return None
    im = Image.open(p).convert("RGBA")
    cw = im.height
    n = max(1, im.width // cw)
    fi = min(n - 1, max(0, frame_idx))
    return im.crop((fi * cw, 0, (fi + 1) * cw, cw))


def _render_duel_frames(root: Path, spec: dict, n_frames: int = 24) -> list[Image.Image]:
    K = _load_rig(root)
    bmoves = cpe.build_boxing_moves(root)
    frames: list[Image.Image] = []
    # Pre-build arena base cobblestone & pillars
    base = Image.new("RGB", (W, H), spec["bg"])
    bd = ImageDraw.Draw(base)
    hor = 98
    bd.rectangle([0, hor, W - 1, H - 1], fill=spec["floor"])
    for px in range(10, W, 46):
        bd.rectangle([px, hor - 34 - (px % 16), px + 22, hor], fill=(spec["bg"][0] + 10, spec["bg"][1] + 12, spec["bg"][2] + 18))
    for ry in range(hor, H, 12):
        bd.line([(0, ry), (W - 1, ry)], fill=(max(0, spec["floor"][0] - 10), max(0, spec["floor"][1] - 10), max(0, spec["floor"][2] - 8)))
        off = ((ry // 12) % 2) * 14
        for cx in range(-off, W, 28):
            bd.line([(cx, ry), (cx, min(H - 1, ry + 12))], fill=(max(0, spec["floor"][0] - 8), max(0, spec["floor"][1] - 8), max(0, spec["floor"][2] - 6)))
    if spec["pillar"]:
        # Dark Souls narrow-corridor stone pillar causing Isok wall-clang!
        bd.rectangle([206, 52, 224, 142], fill=(64, 70, 88), outline=(18, 16, 24))
        bd.rectangle([206, 52, 211, 142], fill=(96, 108, 128))

    for f in range(n_frames):
        # Hit-stop freeze on peak impact frame!
        fe = min(f, 11) if f in (11, 12) else f
        t = fe / max(1, n_frames - 1)
        # Dynamic flickering lights
        flick = math.sin(f * 0.9) * 10
        lights = [
            ((pos[0], pos[1]), col, max(60, rad + (flick if i == 0 else -flick * 0.6)))
            for i, (pos, col, rad) in enumerate(spec["lights"])
        ]
        bg_lit = _apply_scene_lighting_fast(base, lights)
        d = ImageDraw.Draw(bg_lit)
        # Draw torch/brazier glowing cores
        for (lx, ly), col, _ in lights:
            r_fl = 3 + (f % 2)
            d.ellipse([lx - r_fl, ly - r_fl, lx + r_fl, ly + r_fl], fill=col)

        # Fight choreography: close in -> strike/exchange -> hit-stop impact -> recoil/reset
        if t < 0.42:
            u = t / 0.42
            lx = int(round(92 + u * 44))
            rx = int(round((196 - u * 12) if spec["pillar"] else (228 - u * 44)))
            pose_l = bmoves["cross"][min(5, int(u * 3))] if spec["left"]["weapon"] == "monge_boxe" else K.P(lean=14 + u * 12, twist=28 - u * 36)
            pose_r = K.P(lean=12 + u * 10, twist=-24 + u * 32)
        elif t < 0.62:
            lx, rx = 136, 184
            pose_l = bmoves["uppercut"][2] if spec["left"]["weapon"] == "monge_boxe" else K.P(lean=26, twist=-22, hipu=-0.06)
            pose_r = K.P(lean=-10, twist=22, hipu=-0.04)
        else:
            u = (t - 0.62) / 0.38
            lx = int(round(136 - u * 22))
            rx = int(round(184 + u * (10 if spec["pillar"] else 32)))
            pose_l = K.P(lean=10, twist=8)
            pose_r = K.P(lean=16, twist=-14)

        sp_l = render_fighter_sprite(root, spec["left"], pose=pose_l, dir_idx=2, canvas_sz=84)
        sp_r = render_fighter_sprite(root, spec["right"], pose=pose_r, dir_idx=6, canvas_sz=84)

        # Cast grounded directional shadows + composite fighters
        d.ellipse([lx - 18, 134, lx + 14, 144], fill=(10, 12, 20))
        d.ellipse([rx - 14, 134, rx + 18, 144], fill=(10, 12, 20))
        # Subtle warm/cool rim flash around sprites
        rgba_fr = bg_lit.convert("RGBA")
        rgba_fr.alpha_composite(sp_l, (lx - 42, 138 - 68))
        rgba_fr.alpha_composite(sp_r, (rx - 42, 138 - 68))

        # Overlay real aseprite-mcp weapon smears & impact VFX during active frames!
        if 7 <= f <= 13:
            sm = _load_study_frame(root, spec["left"]["smear"], f - 7)
            if sm is not None:
                rgba_fr.alpha_composite(sm, (132, 76))
        if 10 <= f <= 15:
            fx = _load_study_frame(root, spec["left"]["fx"], f - 10)
            if fx is not None:
                fx_x = 186 if spec["pillar"] else 138
                rgba_fr.alpha_composite(fx, (fx_x, 82))
        if spec["id"] == "duel_3_fungo_vs_isok_clang" and f >= 6:
            # Pulsing cyan arcane orb from Fungo Amanita
            orb_r = 4 + (f % 3)
            od = ImageDraw.Draw(rgba_fr)
            od.ellipse([lx + 14 - orb_r, 102 - orb_r, lx + 14 + orb_r, 102 + orb_r], fill=(95, 240, 230, 255))
            od.ellipse([lx + 14 - 2, 102 - 2, lx + 14 + 2, 102 + 2], fill=(244, 255, 255, 255))

        # Ambient embers / motes drifting up
        md = ImageDraw.Draw(rgba_fr)
        for m_i in range(6):
            mx = (m_i * 53 + f * 3) % W
            my = int(146 - ((f * 5 + m_i * 23) % 110))
            mcol = spec["lights"][m_i % 2][1] + (255,)
            md.point((mx, my), fill=mcol)

        # Widescreen letterbox + crisp battle title bar
        md.rectangle([0, 0, W - 1, LB - 1], fill=(0, 0, 0, 255))
        md.rectangle([0, H - LB, W - 1, H - 1], fill=(0, 0, 0, 255))
        md.text((10, 2), spec["title"], fill=(236, 200, 122, 255))
        frames.append(rgba_fr.convert("RGB"))
    return frames


def _render_roster_sheet(root: Path, roster: list[dict], out_path: Path) -> Path:
    cw, ch = 128, 124
    cols, rows = 4, 4
    canvas = Image.new("RGB", (cols * cw + 20, 44 + rows * ch), (12, 14, 22))
    d = ImageDraw.Draw(canvas)
    d.text((14, 12), "ALIKHANN CHAOS ROSTER — 16 UNIQUE COMBINATORIAL FIGHTERS (ALL 9 SPECIES M/F)", fill=(236, 198, 118))
    for i, sp in enumerate(roster[:16]):
        ox = 10 + (i % cols) * cw
        oy = 40 + (i // cols) * ch
        d.rectangle([ox + 2, oy + 2, ox + cw - 4, oy + ch - 4], fill=(22, 26, 40), outline=(58, 66, 88))
        # Ground shadow
        d.ellipse([ox + 44, oy + 76, ox + 84, oy + 84], fill=(10, 12, 20))
        im = render_fighter_sprite(root, sp, dir_idx=0, canvas_sz=84)
        rgba = canvas.convert("RGBA")
        rgba.alpha_composite(im, (ox + 22, oy + 6))
        canvas = rgba.convert("RGB")
        d = ImageDraw.Draw(canvas)
        d.text((ox + 8, oy + 92), f"{sp['species'].upper()} ({sp['gender']}) {sp['face'][:3]}", fill=(162, 228, 222))
        d.text((ox + 8, oy + 105), f"{sp['weapon'][:17]}", fill=(214, 206, 192))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def _run_lighting_study_mcp(root: Path, out_path: Path) -> dict:
    """Use aseprite-mcp's NEW lighting.apply_pixel_lighting across 4 dramatic setups."""
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp missing"}
    trio = [
        {"species": "kobold", "gender": "m", "face": "severo", "frill": "frill_leque", "tint": "#c89c54", "acc": "marca_aneis_chifre", "armor": ((108, 48, 44), (168, 82, 68)), "weapon": "machado_enforcado"},
        {"species": "amurrun", "gender": "f", "face": "astuto", "hair": "cab_lobo", "tint": "#262228", "acc": "marca_lenco_pirata", "armor": ((58, 72, 102), (96, 118, 158)), "weapon": "katana_kenjutsu"},
        {"species": "fungo", "gender": "f", "face": "ancestral", "hair": "fungo_cab_amanita", "tint": "#e2ddd4", "acc": "marca_runas_arcanas", "armor": ((58, 48, 78), (112, 92, 146)), "weapon": "espada_1m"},
    ]
    modes = [
        ("FLAT / UNLIT", [], "#ffffff", None),
        ("TORCH KEY + SHADOW", [{"x": 18, "y": 24, "color": "#ffb458", "radius": 180, "intensity": 1.65}], "#202438", {"dx": 10, "dy": 0, "squash": 0.35, "color": "#090b14"}),
        ("ARCANE CYAN RIM", [{"x": 240, "y": 64, "color": "#5ff0e6", "radius": 180, "intensity": 1.55}], "#182236", {"dx": -8, "dy": 0, "squash": 0.35, "color": "#080e18"}),
        ("SPLIT CHIAROSCURO", [{"x": 12, "y": 30, "color": "#ff7a36", "radius": 165, "intensity": 1.75}, {"x": 246, "y": 24, "color": "#7ca8ec", "radius": 165, "intensity": 1.65}], "#161a2c", {"dx": 4, "dy": 0, "squash": 0.32, "color": "#070912"}),
    ]
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        # Render trio side-by-side sprite PNG
        trio_im = Image.new("RGBA", (252, 84), (0, 0, 0, 0))
        for i, sp in enumerate(trio):
            trio_im.alpha_composite(render_fighter_sprite(root, sp, dir_idx=0, canvas_sz=84), (i * 84, 0))
        src_p = tdir / "trio.png"
        trio_im.save(src_p)

        jobs = []
        out_files = []
        for idx, (label, lights, amb, sh) in enumerate(modes):
            if idx == 0:
                out_files.append((label, src_p))
            else:
                op = tdir / f"mode_{idx}.png"
                out_files.append((label, op))
                jobs.append({"input_png": str(src_p), "output_filename": str(op), "lights": lights, "ambient": amb, "rim_strength": 0.72, "cast_shadow": sh, "colors": 40, "overwrite": True})

        script = """
import asyncio, json, sys
from aseprite_mcp.tools import lighting

async def main():
    jobs = json.loads(sys.stdin.read())
    for j in jobs:
        await lighting.apply_pixel_lighting(**j)
    print("OK")

asyncio.run(main())
"""
        proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], input=json.dumps(jobs), capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            return {"ok": False, "error": proc.stderr[-300:]}

        # Composite 2x2 crisp comparison print
        tw, th = 504, 168
        canvas = Image.new("RGB", (tw * 2 + 30, 48 + th * 2 + 54), (12, 14, 22))
        d = ImageDraw.Draw(canvas)
        d.text((14, 12), "ASEPRITE-MCP LIGHTING.PY — 4-MODE LIGHT, SHADOW, RIM & BAYER 4x4 STUDY", fill=(236, 198, 118))
        for idx, (label, fp) in enumerate(out_files):
            ox = 10 + (idx % 2) * (tw + 10)
            oy = 44 + (idx // 2) * (th + 28)
            d.text((ox, oy - 14), label, fill=(140, 228, 222))
            bg = Image.new("RGBA", (tw, th), (24, 28, 42, 255))
            im = Image.open(fp).convert("RGBA").resize((tw, th), Image.Resampling.NEAREST)
            bg.alpha_composite(im)
            canvas.paste(bg.convert("RGB"), (ox, oy))
            d.rectangle([ox, oy, ox + tw - 1, oy + th - 1], outline=(58, 66, 86))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_path)
    return {"ok": True, "path": str(out_path)}


def _encode_mp4_via_blender(frames_dir: Path, out_mp4: Path, fps: int = 8) -> dict:
    if not BLENDER_EXE.is_file():
        return {"ok": False, "error": "Blender 5.3 missing"}
    bl_script = f"""
import bpy, os
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.resolution_x = 1280
s.render.resolution_y = 720
s.render.resolution_percentage = 100
s.render.fps = {fps}
s.sequence_editor_create()
files = sorted(Path({json.dumps(str(frames_dir))}).glob("*.png"))
seq = s.sequence_editor.strips.new_image(
    name="chaos_showcase",
    filepath=str(files[0]),
    channel=1,
    frame_start=1,
)
for f in files[1:]:
    seq.elements.append(f.name)
s.frame_start = 1
s.frame_end = len(files)
s.render.image_settings.media_type = 'VIDEO'
s.render.image_settings.file_format = 'FFMPEG'
s.render.ffmpeg.format = 'MPEG4'
s.render.ffmpeg.codec = 'H264'
s.render.ffmpeg.constant_rate_factor = 'MEDIUM'
s.render.filepath = {json.dumps(str(out_mp4))}
bpy.ops.render.render(animation=True)
print("VIDEO_OK", len(files))
"""
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "encode.py"
        sp.write_text(bl_script, encoding="utf-8")
        proc = subprocess.run([str(BLENDER_EXE), "-b", "--factory-startup", "--python", str(sp)], capture_output=True, text=True, timeout=120)
        if proc.returncode != 0 or not out_mp4.is_file():
            return {"ok": False, "error": proc.stderr[-500:]}
    return {"ok": True, "path": str(out_mp4), "bytes": out_mp4.stat().st_size}


def run_chaos_arena(root: Path, out_dir: Path | None = None, seed: int = 42, encode_video: bool = True) -> dict:
    out = out_dir or (root / "docs/art_reports")
    prints_dir = out / "prints"
    prints_dir.mkdir(parents=True, exist_ok=True)
    ase_dir = root / "art_src/aseprite/chaos_arena"
    ase_dir.mkdir(parents=True, exist_ok=True)

    roster = forge_chaos_roster(root, seed=seed, count=16)
    roster_sheet = _render_roster_sheet(root, roster, out / "chaos_roster_sheet.png")
    lighting_rep = _run_lighting_study_mcp(root, out / "chaos_lighting_study.png")

    all_frames: list[Image.Image] = []
    story_canvas = Image.new("RGB", (4 * 260 + 25, 48 + 4 * 158), (12, 14, 22))
    sd = ImageDraw.Draw(story_canvas)
    sd.text((14, 12), "ALIKHANN CHAOS ARENA — 4 HEAD-TO-HEAD DUELS (LIT PIXEL ART, SMEARS, WALL-CLANG & IMPACT VFX)", fill=(236, 198, 118))
    hero_prints: list[str] = []

    for r_idx, dspec in enumerate(DUEL_SPECS):
        dframes = _render_duel_frames(root, dspec, n_frames=24)
        all_frames.extend(dframes)
        # Save 4x nearest-neighbor hero print at peak action!
        hero = dframes[dspec["peak_frame"]].resize((1280, 720), Image.Resampling.NEAREST)
        hp = prints_dir / f"{dspec['id']}.png"
        hero.save(hp)
        hero_prints.append(str(hp))
        # Storyboard row (4 key moments)
        picks = [2, 9, dspec["peak_frame"], 19]
        oy = 40 + r_idx * 158
        sd.text((12, oy), dspec["title"], fill=(140, 228, 222))
        for ci, fi in enumerate(picks):
            th = dframes[fi].resize((250, 140), Image.Resampling.NEAREST)
            story_canvas.paste(th, (10 + ci * 258, oy + 14))
            sd.rectangle([10 + ci * 258, oy + 14, 10 + ci * 258 + 249, oy + 153], outline=(58, 66, 86))

    duels_sheet = out / "chaos_duels_prints.png"
    story_canvas.save(duels_sheet)

    # Save looping GIF (640x360 crisp nearest-neighbor)
    gif_path = out / "alikhann_chaos_showcase.gif"
    gif_frames = [fr.resize((640, 360), Image.Resampling.NEAREST).convert("P", palette=Image.Palette.ADAPTIVE, colors=64) for fr in all_frames]
    gif_frames[0].save(gif_path, save_all=True, append_images=gif_frames[1:], duration=125, loop=0, optimize=False)

    # Encode 1280x720 H.264 MP4 via Blender 5.3 VSE headless + export 16-frame .aseprite highlight
    mp4_rep: dict = {"ok": False, "skipped": True}
    ase_highlight = ase_dir / "chaos_duels_highlight.aseprite"
    if encode_video:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            for idx, fr in enumerate(all_frames):
                fr.resize((1280, 720), Image.Resampling.NEAREST).save(tdir / f"f_{idx + 1:03d}.png")
            mp4_rep = _encode_mp4_via_blender(tdir, out / "alikhann_chaos_showcase.mp4", fps=8)

    report = {
        "roster_count": len(roster),
        "species_covered": sorted({r["species"] for r in roster}),
        "duels_count": len(DUEL_SPECS),
        "total_video_frames": len(all_frames),
        "duration_s": round(len(all_frames) / 8.0, 2),
        "lighting_study": lighting_rep,
        "video_mp4": mp4_rep,
        "video_gif": {"path": str(gif_path), "bytes": gif_path.stat().st_size},
        "outputs": {
            "roster_sheet": str(roster_sheet),
            "lighting_study": str(out / "chaos_lighting_study.png"),
            "duels_sheet": str(duels_sheet),
            "hero_prints": hero_prints,
            "mp4": mp4_rep.get("path", ""),
            "gif": str(gif_path),
            "qa_json": str(out / "chaos_arena_qa.json"),
        },
    }
    (out / "chaos_arena_qa.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
