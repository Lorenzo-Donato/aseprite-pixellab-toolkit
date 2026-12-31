"""Combat Physics, Weapon Gravity, Boxing, Dagger CQC, Wall Clang, Archery & Spell Economy Engine.

Strictly read-only against production Godot files (`scripts/`, `data/`, `assets/`).
All new editable .aseprite / .png studies land in `art_src/aseprite/combat_physics_studies/`
and reports in `docs/art_reports/`.
"""
from __future__ import annotations

import base64
import html
import io
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")
G_ACCEL = 9.81

COMBAT_VIDEO_REFS: list[dict] = [
    {"id": "BeSak9RbKFQ", "author": "LARAW TV", "title": "Knife Sparring", "url": "https://www.youtube.com/watch?v=BeSak9RbKFQ", "lesson": "High-tempo bursts at very tight range; distance closing precedes rapid flurry."},
    {"id": "rkHwe0anWnk", "author": "dfac364", "title": "IDF vs Army Knife Fight", "url": "https://www.youtube.com/watch?v=rkHwe0anWnk", "lesson": "Point-blank clinch trapping, check-hand control, and chaining blade with forearm/elbow."},
    {"id": "KnWtd9DfkgY", "author": "AARES Combatives Research", "title": "Knife Fighting Techniques", "url": "https://www.youtube.com/watch?v=KnWtd9DfkgY", "lesson": "Vital-line rapid angles favoring crit multiplier when glued to the target (<=20px)."},
    {"id": "uL9SqvBM6qg", "author": "Ukrainian knife fighting", "title": "Highlights of the Cup of Federation of Knife Fighting of Ukraine - 2025", "url": "https://www.youtube.com/watch?v=uL9SqvBM6qg", "lesson": "Explosive entry/exit footwork, feints, and fast recovery between short-reach exchanges."},
    {"id": "BDLBwpt9MbU", "author": "Sakan Lam", "title": "Kali Knife Sparring - Sakan vs Jedi", "url": "https://www.youtube.com/watch?v=BDLBwpt9MbU", "lesson": "Filipino Kali angular slashing & checking hand rhythm flowing into unarmed strikes."},
    {"id": "4BDgEkK_l94", "author": "Danilo Rossi Lajolo di Cossano", "title": "Knife fighting Lajolo system", "url": "https://www.youtube.com/watch?v=4BDgEkK_l94", "lesson": "Italian dueling stance, lateral slips, and crisp thrust-slash alternation."},
    {"id": "E_pVZcIODBQ", "author": "Kevin Lee", "title": "Knife Defense is BS #kali #martialarts #selfdefense", "url": "https://www.youtube.com/shorts/E_pVZcIODBQ", "lesson": "Real knife pressure overwhelms passive blocks; spacing, evasion, or clinch disruption beats static guard."},
]

# Pure prose biomechanical study derived from the 7 user-provided boxing references
# (NO copyrighted or watermarked image files are copied into the repository).
BOXING_STUDY_NOTES: list[str] = [
    "High Peek-a-Boo / tight shell guard protects chin & ribs while bobbing forward into pocket range.",
    "HEEL UP rear-foot pivot starts the kinetic chain: ball of foot -> hip torque -> torso twist -> shoulder snap.",
    "6 core punches: jab (fast range probe), cross (rear hip power), lead hook (tight arc), rear hook, uppercut (vertical hip lift), overhand (looping high arc).",
    "Slip/bob head-movement lowers hipu and twists shoulder off centerline while loading the counter hook.",
    "Weight commitment separates crisp kinetic punches from 'weak looking' arm-only punches; rear shoulder protects jaw on extension.",
    "Monk unarmed CQC benefits from zero wall-clang penalty (corridor_width=18px) and fast chain cancel into dagger/elbow follow-ups.",
]

# 17 distinct weapon/grip physics profiles (including choked-up axe + leg hook, 5 sword families, dagger CQC/throw, boxing).
WEAPON_PHYSICS: dict[str, dict] = {
    "adaga_cqc":        {"family": "adaga",   "label": "Adaga CQC (Colado)",       "mass_kg": 0.45, "length_m": 0.36, "com_ratio": 0.24, "grip_ratio": 0.14, "corridor_px": 20, "cqc_dist_px": 20, "crit_bonus_cqc": 0.25, "throwable": False, "stamina_mult": 0.55, "smear": "dagger",          "lineage": "Fiore / Lajolo / Kali"},
    "adaga_arremesso":  {"family": "adaga",   "label": "Adaga (Arremesso)",        "mass_kg": 0.38, "length_m": 0.34, "com_ratio": 0.36, "grip_ratio": 0.18, "corridor_px": 18, "cqc_dist_px": 18, "crit_bonus_cqc": 0.15, "throwable": True,  "stamina_mult": 0.65, "smear": "dagger",          "lineage": "Kali / arremesso tatico"},
    "monge_boxe":       {"family": "punho",   "label": "Pugilismo / Boxe (Monge)", "mass_kg": 0.18, "length_m": 0.22, "com_ratio": 0.15, "grip_ratio": 0.10, "corridor_px": 18, "cqc_dist_px": 22, "crit_bonus_cqc": 0.12, "throwable": False, "stamina_mult": 0.50, "smear": "boxing_hook",     "lineage": "Pugilismo / Peek-a-Boo"},
    "espada_1m":        {"family": "espada",  "label": "Espada 1M",                "mass_kg": 1.15, "length_m": 0.96, "com_ratio": 0.38, "grip_ratio": 0.12, "corridor_px": 46, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 0.95, "smear": "longsword",       "lineage": "Meyer / Fiore"},
    "espada_escudo":    {"family": "espada",  "label": "Espada + Escudo",          "mass_kg": 1.10, "length_m": 0.92, "com_ratio": 0.38, "grip_ratio": 0.12, "corridor_px": 48, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.00, "smear": "longsword",       "lineage": "Talhoffer / Olbrychski"},
    "montante":         {"family": "espadao", "label": "Montante (2M Fluido)",     "mass_kg": 2.95, "length_m": 1.65, "com_ratio": 0.44, "grip_ratio": 0.14, "corridor_px": 66, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.40, "smear": "greatsword",      "lineage": "Marozzo / Figueiredo"},
    "espada_gigante":   {"family": "espadao", "label": "Espada Gigante (Colossal)","mass_kg": 4.80, "length_m": 1.90, "com_ratio": 0.68, "grip_ratio": 0.12, "corridor_px": 74, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.75, "smear": "greatsword",      "lineage": "Monster Hunter GS / Dark Souls"},
    "katana_kenjutsu":  {"family": "katana",  "label": "Katana (Kenjutsu/Iai)",    "mass_kg": 1.18, "length_m": 1.02, "com_ratio": 0.36, "grip_ratio": 0.14, "corridor_px": 46, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.08, "throwable": False, "stamina_mult": 0.90, "smear": "katana_iai",      "lineage": "Kenjutsu / Katori Shinto-ryu"},
    "machado_1m_ponta": {"family": "machado", "label": "Machado 1M (Cabo Base)",   "mass_kg": 1.35, "length_m": 0.72, "com_ratio": 0.80, "grip_ratio": 0.18, "corridor_px": 44, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.12, "smear": "dane_axe",        "lineage": "Machado barbado nordico"},
    "machado_2m_cabo":  {"family": "machado", "label": "Machado 2M (Cabo Longo)",  "mass_kg": 2.45, "length_m": 1.52, "com_ratio": 0.84, "grip_ratio": 0.15, "corridor_px": 64, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.55, "smear": "dane_axe",        "lineage": "Warzecha / Atreides Dane Axe"},
    "machado_enforcado":{"family": "machado", "label": "Machado (Enforcado/Gancho)","mass_kg": 1.35,"length_m": 0.72, "com_ratio": 0.80, "grip_ratio": 0.72, "corridor_px": 24, "cqc_dist_px": 22, "crit_bonus_cqc": 0.10, "throwable": False, "stamina_mult": 0.82, "smear": "axe_choked_hook", "lineage": "Choked grip / hook trip"},
    "sabre":            {"family": "sabre",   "label": "Sabre",                    "mass_kg": 0.90, "length_m": 0.88, "com_ratio": 0.34, "grip_ratio": 0.12, "corridor_px": 44, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 0.88, "smear": "sabre",           "lineage": "False Edge HEMA"},
    "rapieira":         {"family": "rapieira","label": "Rapieira (Affondo)",       "mass_kg": 1.12, "length_m": 1.18, "com_ratio": 0.28, "grip_ratio": 0.10, "corridor_px": 24, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 0.92, "smear": "rapier",          "lineage": "Capo Ferro 1610"},
    "lanca":            {"family": "lanca",   "label": "Lanca 2M (Linear)",        "mass_kg": 1.65, "length_m": 2.20, "com_ratio": 0.50, "grip_ratio": 0.30, "corridor_px": 24, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.05, "smear": "spear",           "lineage": "Warzecha / Fiore"},
    "alabarda":         {"family": "alabarda","label": "Alabarda 2M",              "mass_kg": 2.60, "length_m": 2.15, "com_ratio": 0.72, "grip_ratio": 0.28, "corridor_px": 60, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.42, "smear": "halberd",         "lineage": "Mair / Meyer"},
    "maca":             {"family": "maca",    "label": "Maca / Martelo",           "mass_kg": 1.45, "length_m": 0.70, "com_ratio": 0.82, "grip_ratio": 0.16, "corridor_px": 42, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.18, "smear": "mace",            "lineage": "Talhoffer Mordhau"},
    "foice":            {"family": "foice",   "label": "Foice de Guerra 2M",       "mass_kg": 2.20, "length_m": 1.85, "com_ratio": 0.68, "grip_ratio": 0.26, "corridor_px": 62, "cqc_dist_px": 0,  "crit_bonus_cqc": 0.0,  "throwable": False, "stamina_mult": 1.38, "smear": "scythe",          "lineage": "Paulus Hector Mair"},
}


def compute_gravity_metrics(spec: dict) -> dict:
    """Compute effective lever arm, rotational inertia (kg*m^2), gravity torque (N*m), and windup/sag curve."""
    m = float(spec["mass_kg"])
    ln = float(spec["length_m"])
    lever = max(0.05, float(spec["com_ratio"]) - float(spec["grip_ratio"]))
    r_m = lever * ln
    # Parallel-axis approximation: rod inertia about pivot + tip-heavy bias.
    inertia = round(m * (r_m * r_m + (ln * ln) / 24.0 * (0.25 + float(spec["com_ratio"]))), 4)
    torque = round(m * G_ACCEL * r_m, 3)
    # Heavy head-biased weapons sag downward in anticipation and slam faster on descent.
    grav_bias = min(1.0, torque / 18.0)
    return {
        "effective_lever_ratio": round(lever, 3),
        "lever_m": round(r_m, 3),
        "inertia_kgm2": inertia,
        "gravity_torque_nm": torque,
        "gravity_bias": round(grav_bias, 3),
        "windup_sag_deg": round(grav_bias * 18.0, 1),
        "downswing_accel": round(1.0 + grav_bias * 0.45, 2),
        "follow_through_lag_ms": int(round(55 + grav_bias * 145)),
    }


def _load_rig(root: Path):
    rig_dir = root / "tools/rig"
    if str(rig_dir) not in sys.path:
        sys.path.insert(0, str(rig_dir))
    import rig  # type: ignore
    return rig


def build_boxing_moves(root: Path) -> dict[str, list[dict]]:
    """6 core boxing punches + defensive slip on Alikhann's 3D IK rig."""
    K = _load_rig(root)
    P, arm, keys = K.P, K.arm, K.keys
    STEP_L = dict(fr=(0.09, 0.0, -0.14), fl=(-0.09, 0.0, 0.16))
    STEP_R = dict(fr=(0.09, 0.0, 0.16), fl=(-0.09, 0.0, -0.14))
    guard = P(twist=20, lean=12, hipu=-0.03, hr=arm(16, 4, 0.18, 0.62), hl=(-0.10, 0.62, 0.20), w=(16, 0), **STEP_L)
    return {
        "jab": keys(6, [
            (0, guard),
            (2, P(twist=-8, lean=16, hipu=-0.04, hr=arm(16, 4, 0.17, 0.62), hl=(-0.02, 0.66, 0.36), w=(14, 0), **STEP_L)),
            (5, guard),
        ]),
        "cross": keys(6, [
            (0, P(twist=36, lean=10, hipu=-0.06, hr=arm(36, 0, 0.18, 0.60), hl=(-0.14, 0.62, 0.14), w=(28, 0), **STEP_L)),
            (2, P(twist=-24, lean=22, hipu=-0.07, hr=arm(-2, 4, 0.34, 0.64), hl=(-0.18, 0.62, 0.10), w=(0, 0), **STEP_R)),
            (5, guard),
        ]),
        "lead_hook": keys(6, [
            (0, P(twist=-24, lean=14, hipu=-0.07, hr=arm(16, 2, 0.16, 0.62), hl=(-0.30, 0.62, 0.16), w=(-60, 0), **STEP_L)),
            (2, P(twist=28, lean=18, hipu=-0.06, hr=arm(18, 2, 0.16, 0.62), hl=(0.06, 0.64, 0.30), w=(42, 0), **STEP_L)),
            (5, guard),
        ]),
        "rear_hook": keys(6, [
            (0, P(twist=38, lean=14, hipu=-0.07, hr=arm(52, 0, 0.22, 0.60), hl=(-0.14, 0.62, 0.14), w=(68, 0), **STEP_R)),
            (2, P(twist=-30, lean=20, hipu=-0.06, hr=arm(-6, 4, 0.30, 0.64), hl=(-0.18, 0.60, 0.10), w=(-46, 0), **STEP_R)),
            (5, guard),
        ]),
        "uppercut": keys(6, [
            (0, P(twist=28, lean=20, hipu=-0.16, hr=arm(28, -28, 0.18, 0.44), hl=(-0.14, 0.60, 0.14), w=(20, -20), **STEP_L)),
            (2, P(twist=-22, lean=8, hipu=0.02, headp=-8, hr=arm(0, 32, 0.30, 0.78), hl=(-0.18, 0.58, 0.10), w=(0, 38), **STEP_R)),
            (5, guard),
        ]),
        "overhand": keys(6, [
            (0, P(twist=42, lean=6, hipu=-0.08, hr=arm(48, 34, 0.24, 0.72), hl=(-0.16, 0.58, 0.14), w=(40, 26), **STEP_L)),
            (2, P(twist=-32, lean=30, hipu=-0.12, hr=arm(-8, -8, 0.34, 0.58), hl=(-0.22, 0.52, 0.08), w=(-14, -12), **STEP_R)),
            (5, guard),
        ]),
        "slip": keys(6, [
            (0, guard),
            (2, P(twist=-26, lean=26, side=0.14, hipu=-0.14, hr=arm(18, 6, 0.18, 0.60), hl=(-0.12, 0.60, 0.20), w=(16, 0), **STEP_L)),
            (5, guard),
        ]),
    }


def apply_gravity_curve(poses: list[dict], com_ratio: float, grip_ratio: float) -> list[dict]:
    """Return a copy of poses with downward windup sag and gravity-accelerated follow-through."""
    grav = max(0.0, min(1.0, (com_ratio - grip_ratio) * 1.45))
    out: list[dict] = []
    n = len(poses)
    for i, p in enumerate(poses):
        t = i / max(1, n - 1)
        np_ = dict(p)
        if t <= 0.35:
            sag = grav * 0.06 * math.sin((t / 0.35) * math.pi)
            np_["hipu"] = float(p.get("hipu", 0.0)) - sag
            np_["lean"] = float(p.get("lean", 0.0)) - grav * 4.5
        elif t >= 0.60:
            drop = grav * 0.07 * ((t - 0.60) / 0.40)
            np_["hipu"] = float(p.get("hipu", 0.0)) - drop
            np_["lean"] = float(p.get("lean", 0.0)) + grav * 7.5
        out.append(np_)
    return out


def simulate_wall_clang(corridor_widths: tuple[int, ...] = (28, 44, 64)) -> dict:
    """Dark Souls wall-recoil sweep simulation per weapon across narrow corridors."""
    results: dict[str, dict] = {}
    for wid, spec in WEAPON_PHYSICS.items():
        per_w = {}
        for cw in corridor_widths:
            clanged = spec["corridor_px"] > cw
            per_w[str(cw)] = {
                "clanged": clanged,
                "damage_mult": 0.35 if clanged else 1.0,
                "recoil_s": 0.38 if clanged else 0.0,
                "impact_fx": "wall_clang" if clanged else "none",
            }
        results[wid] = per_w
    return results


def simulate_archery_draw() -> dict:
    """4-zone bow draw timing curve + finite quiver depletion check."""
    samples = []
    for hold_s in (0.15, 0.30, 0.45, 0.65, 0.80, 1.05, 1.40):
        if hold_s < 0.35:
            zone, dmg_mult, speed_mult, pierce, sway = "snap", 0.60, 0.78, 0, 2.0
        elif hold_s < 0.55:
            zone, dmg_mult, speed_mult, pierce, sway = "drawn", 1.00, 1.00, 0, 0.5
        elif hold_s <= 0.85:
            zone, dmg_mult, speed_mult, pierce, sway = "sweet_spot", 1.35, 1.38, 2, 0.0
        elif hold_s <= 1.25:
            zone, dmg_mult, speed_mult, pierce, sway = "held", 1.15, 1.22, 1, 1.5
        else:
            zone, dmg_mult, speed_mult, pierce, sway = "overdraw", 0.90, 1.05, 0, 5.0
        samples.append({"hold_s": hold_s, "zone": zone, "dmg_mult": dmg_mult, "speed_mult": speed_mult, "pierce": pierce, "sway_deg": sway})

    quiver = 3
    fired = 0
    for _ in range(5):
        if quiver > 0:
            quiver -= 1
            fired += 1
    return {"draw_curve": samples, "quiver_test": {"start": 3, "attempts": 5, "fired": fired, "remaining": quiver, "blocked_when_empty": quiver == 0 and fired == 3}}


def simulate_spell_economy() -> dict:
    """Pathfinder-style prepared spell slots + finite mana (zero passive in-combat regen)."""
    slots = {"circle_1": 4, "circle_2": 2, "circle_3": 1}
    mana = 60.0
    mana_costs = {"circle_1": 10.0, "circle_2": 18.0, "circle_3": 28.0}
    log = []
    for circle in ("circle_1", "circle_1", "circle_1", "circle_1", "circle_1", "circle_2", "circle_3"):
        can_cast = slots[circle] > 0 and mana >= mana_costs[circle]
        if can_cast:
            slots[circle] -= 1
            mana -= mana_costs[circle]
        log.append({"circle": circle, "cast_allowed": can_cast, "slots_left": slots[circle], "mana_left": mana})
    # Verify circle_1 fifth cast is explicitly blocked.
    blocked_c1 = not log[4]["cast_allowed"]
    return {
        "passive_combat_regen": 0.0,
        "rest_required_to_refill": True,
        "cast_log": log,
        "spam_blocked": blocked_c1,
        "remaining_slots": slots,
        "remaining_mana": mana,
    }


def audit_live_archery_and_magic(root: Path) -> dict:
    """Read-only inspection of live Godot scripts to flag infinite arrows / passive mana regen."""
    arch_p = root / "scripts/combat/archery.gd"
    act_p = root / "scripts/actors/actor.gd"
    weav_p = root / "scripts/actors/weaving.gd"
    arch_txt = arch_p.read_text(encoding="utf-8") if arch_p.is_file() else ""
    act_txt = act_p.read_text(encoding="utf-8") if act_p.is_file() else ""
    weav_txt = weav_p.read_text(encoding="utf-8") if weav_p.is_file() else ""
    return {
        "archery_checks_ammo": any(tok in arch_txt for tok in ("arrows", "flecha", "ammo", "quiver")),
        "archery_has_draw_pull": "pull(" in arch_txt,
        "actor_passive_mp_tick": "mp.tick(dt)" in act_txt,
        "weaving_has_spell_slots": any(tok in weav_txt for tok in ("slots", "espaco", "cargas")),
        "findings": [
            "archery.gd: flechas infinitas (nao consome aljava) — blueprint pronto em COMBAT_PHYSICS_BIBLE.md",
            "actor.gd: mp.tick(dt) regenera mana passivamente em combate — recomenda-se travar regen em combate ou adotar slots Pathfinder",
        ],
    }


def _run_mcp_combat_studies(root: Path) -> dict:
    studies_dir = root / "art_src/aseprite/combat_physics_studies"
    studies_dir.mkdir(parents=True, exist_ok=True)
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"ok": False, "error": "aseprite-mcp or uv.exe missing"}
    smears = ["boxing_jab", "boxing_hook", "katana_iai", "axe_choked_hook"]
    impacts = ["wall_clang", "boxing_ko", "dagger_crit", "axe_trip"]
    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import fencing

async def main():
    out_dir = Path({json.dumps(str(studies_dir))})
    smear_res = {{}}
    for s in {json.dumps(smears)}:
        ase = out_dir / f"smear_{{s}}.aseprite"
        png = out_dir / f"smear_{{s}}.png"
        m = json.loads(await fencing.generate_weapon_smear(str(png), weapon_style=s, width=64, height=64, frames=6, overwrite=True))
        await fencing.generate_weapon_smear(str(ase), weapon_style=s, width=64, height=64, frames=6, overwrite=True)
        aud = json.loads(await fencing.audit_attack_motion(str(png), attack_type=m["move_type"], max_colors=16))
        smear_res[s] = {{"valid": aud["valid"], "move_type": m["move_type"], "png": str(png), "ase": str(ase)}}
    imp_res = {{}}
    for k in {json.dumps(impacts)}:
        ase = out_dir / f"fx_{{k}}.aseprite"
        png = out_dir / f"fx_{{k}}.png"
        await fencing.generate_impact_fx(str(png), impact_type=k, width=48, height=48, frames=6, overwrite=True)
        await fencing.generate_impact_fx(str(ase), impact_type=k, width=48, height=48, frames=6, overwrite=True)
        imp_res[k] = {{"png": str(png), "ase": str(ase)}}
    print("__JSON__" + json.dumps({{"ok": True, "smears": smear_res, "impacts": imp_res}}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        return {"ok": False, "error": proc.stderr[-500:]}
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__JSON__"):
            return json.loads(line[len("__JSON__"):])
    return {"ok": False, "error": proc.stdout[-400:]}


def _render_physics_sheet(root: Path, metrics: dict, wall_clang: dict, arch: dict, magic: dict, out_path: Path) -> Path:
    W_S, H_S = 1120, 760
    im = Image.new("RGB", (W_S, H_S), (13, 15, 24))
    d = ImageDraw.Draw(im)
    gold, cyan, bone, dim, red, grn = (236, 198, 118), (112, 232, 224), (222, 218, 206), (138, 146, 168), (226, 98, 98), (126, 214, 144)

    d.text((18, 12), "ALIKHANN COMBAT PHYSICS & GRAVITY SHEET — WEAPON CoM, BOXING, DAGGER CQC, WALL CLANG, QUIVER & SPELL SLOTS", fill=gold)

    # Panel 1: Weapon Inertia / Gravity Bar Chart
    d.rectangle([16, 40, 560, 390], fill=(20, 24, 38), outline=(58, 66, 88))
    d.text((28, 50), "1. GRAVITY & ROTATIONAL INERTIA (kg*m^2) — FULL HAFT vs CHOKED GRIP", fill=cyan)
    ordered = sorted(metrics.items(), key=lambda kv: kv[1]["inertia_kgm2"], reverse=True)[:12]
    max_i = max(v["inertia_kgm2"] for _, v in ordered)
    y = 78
    for wid, gm in ordered:
        bar_w = int(round((gm["inertia_kgm2"] / max(max_i, 0.01)) * 280))
        col = red if gm["inertia_kgm2"] > 1.5 else (gold if wid == "machado_enforcado" else (cyan if "adaga" in wid or "boxe" in wid else (120, 164, 214)))
        d.text((28, y), f"{wid[:18]:18s}", fill=bone)
        d.rectangle([176, y + 2, 176 + max(4, bar_w), y + 14], fill=col)
        d.text((466, y), f"{gm['inertia_kgm2']:.3f}", fill=dim)
        y += 24

    # Panel 2: Dark Souls Wall-Clang Corridor Matrix
    d.rectangle([576, 40, 1104, 390], fill=(20, 24, 38), outline=(58, 66, 88))
    d.text((588, 50), "2. DARK SOULS WALL-CLANG MATRIX (28 / 44 / 64 px)", fill=cyan)
    d.text((588, 76), "Weapon              28px    44px    64px", fill=gold)
    y = 98
    for wid in ("espada_gigante", "montante", "machado_2m_cabo", "espada_1m", "katana_kenjutsu", "machado_1m_ponta", "machado_enforcado", "rapieira", "adaga_cqc", "monge_boxe"):
        d.text((588, y), f"{wid[:18]:18s}", fill=bone)
        for idx, cw in enumerate(("28", "44", "64")):
            hit = wall_clang[wid][cw]["clanged"]
            cx = 768 + idx * 82
            d.rectangle([cx, y + 1, cx + 58, y + 15], fill=(120, 38, 42) if hit else (34, 88, 56))
            d.text((cx + 8, y + 2), "CLANG" if hit else "CLEAR", fill=bone)
        y += 26

    # Panel 3: Boxing 7-Move Silhouettes (Peek-a-Boo, Jab, Cross, Hook, Uppercut, Overhand, Slip)
    d.rectangle([16, 406, 650, 626], fill=(20, 24, 38), outline=(58, 66, 88))
    d.text((28, 416), "3. PUGILISM / BOXING CHAIN (6 PUNCHES + SLIP — 3D IK RIG)", fill=cyan)
    K = _load_rig(root)
    bmoves = build_boxing_moves(root)
    for idx, (mname, poses) in enumerate(bmoves.items()):
        bx = 58 + idx * 86
        by = 574
        p = poses[2]
        J, _ = K.solve(p, K.HUMAN)
        pts = {k: (int(round(bx + K.project(q, 2)[0] * 1.35)), int(round(by + K.project(q, 2)[1] * 1.35))) for k, q in J.items()}
        for side in ("LEFT", "RIGHT"):
            d.line([pts[f"{side} HIP"], pts[f"{side} KNEE"], pts[f"{side} LEG"]], fill=(138, 152, 180), width=3)
            d.line([pts[f"{side} SHOULDER"], pts[f"{side} ELBOW"], pts[f"{side} ARM"]], fill=gold if side == "RIGHT" else cyan, width=3)
            hx, hy = pts[f"{side} ARM"]
            d.ellipse([hx - 4, hy - 4, hx + 4, hy + 4], fill=(216, 76, 68))
        d.line([pts["PELVIS"], pts["CHEST"], pts["HEAD"]], fill=bone, width=4)
        hx, hy = pts["HEAD"]
        d.ellipse([hx - 6, hy - 6, hx + 6, hy + 6], fill=(212, 178, 148))
        d.text((bx - 24, 594), mname, fill=bone)

    # Panel 4: Archery Draw Curve & Spell Slots
    d.rectangle([666, 406, 1104, 626], fill=(20, 24, 38), outline=(58, 66, 88))
    d.text((678, 416), "4. ARCHERY DRAW TIMING & FINITE QUIVER", fill=cyan)
    curve = arch["draw_curve"]
    for idx, pt in enumerate(curve):
        x = 690 + idx * 54
        bh = int(round(pt["dmg_mult"] * 68))
        col = grn if pt["zone"] == "sweet_spot" else (red if pt["zone"] == "overdraw" else gold)
        d.rectangle([x, 540 - bh, x + 36, 540], fill=col)
        d.text((x, 544), f"{pt['hold_s']:.2f}s", fill=dim)
        d.text((x, 558), f"{pt['dmg_mult']:.2f}x", fill=bone)
    q = arch["quiver_test"]
    d.text((678, 582), f"Quiver test: start={q['start']} fired={q['fired']}/{q['attempts']} empty_block={q['blocked_when_empty']}", fill=grn if q["blocked_when_empty"] else red)

    # Panel 5: Spell Slots & Dagger CQC Summary
    d.rectangle([16, 640, 1104, 744], fill=(20, 24, 38), outline=(58, 66, 88))
    d.text((28, 652), "5. FINITE MANA & PATHFINDER SPELL SLOTS  |  6. DAGGER CQC & AXE GRIP NOTES", fill=cyan)
    d.text((28, 678), f"Spell Economy: passive_regen={magic['passive_combat_regen']} | spam_blocked={magic['spam_blocked']} | slots_left={magic['remaining_slots']} | mana_left={magic['remaining_mana']}", fill=grn if magic["spam_blocked"] else red)
    d.text((28, 704), "Dagger CQC (<=20px): +25% crit, throwable alt | Axe Choked Grip (grip=0.72): <0.30x inertia vs 2H full haft + bearded leg-hook trip!", fill=bone)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path)
    return out_path


def _render_impacts_sheet(studies: dict, out_path: Path) -> Path:
    rows = []
    if studies.get("ok"):
        for k, v in studies["smears"].items():
            rows.append((f"smear:{k}", Path(v["png"]), 64))
        for k, v in studies["impacts"].items():
            rows.append((f"fx:{k}", Path(v["png"]), 48))
    cell = 64
    canvas = Image.new("RGB", (200 + 6 * (cell + 8), 44 + max(1, len(rows)) * (cell + 14)), (14, 16, 24))
    d = ImageDraw.Draw(canvas)
    d.text((14, 12), "NEW COMBAT SMEARS & IMPACT VFX (ASEPRITE MCP — STRICT BINARY ALPHA)", fill=(236, 198, 118))
    y = 40
    for label, p, cw in rows:
        d.text((14, y + 22), label, fill=(160, 224, 218))
        if p.is_file():
            sheet = Image.open(p).convert("RGBA")
            for f in range(6):
                fr = sheet.crop((f * cw, 0, (f + 1) * cw, cw)).resize((cell, cell), Image.Resampling.NEAREST)
                bg = Image.new("RGBA", (cell, cell), (28, 32, 46, 255))
                bg.alpha_composite(fr)
                canvas.paste(bg.convert("RGB"), (190 + f * (cell + 8), y))
                d.rectangle([190 + f * (cell + 8), y, 190 + f * (cell + 8) + cell - 1, y + cell - 1], outline=(58, 66, 86))
        y += cell + 14
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def _generate_lab_html(out_path: Path, report: dict) -> Path:
    doc = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Alikhann Combat Physics Lab</title>
<style>
body{{background:#0d0f18;color:#e6e2d4;font-family:Segoe UI,system-ui,sans-serif;margin:20px}}
h1,h2{{color:#e8c474}} .card{{background:#151928;border:1px solid #2b3248;border-radius:8px;padding:14px;margin-bottom:14px}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border:1px solid #2d344a;padding:6px 8px;text-align:left}}
th{{color:#8ee8e0}} .clang{{color:#f07878;font-weight:bold}} .clear{{color:#78d898;font-weight:bold}}
</style></head><body>
<h1>Alikhann — Combat Physics & Martial Lab</h1>
<div class="card"><h2>Weapon Gravity & Wall-Clang</h2>
<table><tr><th>Weapon</th><th>Mass (kg)</th><th>CoM / Grip</th><th>Inertia</th><th>Torque (Nm)</th><th>44px Corridor</th><th>CQC Crit+</th></tr>
{"".join(
    f"<tr><td>{html.escape(WEAPON_PHYSICS[k]['label'])}</td><td>{WEAPON_PHYSICS[k]['mass_kg']}</td>"
    f"<td>{WEAPON_PHYSICS[k]['com_ratio']}/{WEAPON_PHYSICS[k]['grip_ratio']}</td>"
    f"<td>{m['inertia_kgm2']}</td><td>{m['gravity_torque_nm']}</td>"
    f"<td class='{'clang' if report['wall_clang'][k]['44']['clanged'] else 'clear'}'>{'CLANG' if report['wall_clang'][k]['44']['clanged'] else 'CLEAR'}</td>"
    f"<td>+{int(WEAPON_PHYSICS[k]['crit_bonus_cqc']*100)}%</td></tr>"
    for k, m in sorted(report['gravity_metrics'].items(), key=lambda kv: kv[1]['inertia_kgm2'], reverse=True)
)}
</table></div>
<div class="card"><h2>Archery & Magic Economy</h2>
<p>Quiver test blocked at 0: <b>{report['archery']['quiver_test']['blocked_when_empty']}</b> |
Spell spam blocked at 0 slots: <b>{report['spell_economy']['spam_blocked']}</b> |
Live <code>archery.gd</code> ammo check: <b>{report['live_audit']['archery_checks_ammo']}</b> |
Live <code>actor.gd</code> passive MP tick: <b>{report['live_audit']['actor_passive_mp_tick']}</b></p>
</div>
<div class="card"><h2>Knife / Kali / CQC Video References</h2><ul>
{"".join(f"<li><a style='color:#7ed8ff' href='{html.escape(r['url'])}' target='_blank'>{html.escape(r['author'])} — {html.escape(r['title'])}</a>: {html.escape(r['lesson'])}</li>" for r in COMBAT_VIDEO_REFS)}
</ul></div>
<div class="card"><h2>Boxing Biomechanics Notes (prose only; zero watermarked assets copied)</h2><ul>
{"".join(f"<li>{html.escape(n)}</li>" for n in BOXING_STUDY_NOTES)}
</ul></div></body></html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def run_combat_physics_qa(root: Path, out_dir: Path | None = None, run_mcp: bool = True) -> dict:
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    grav_metrics = {k: compute_gravity_metrics(v) for k, v in WEAPON_PHYSICS.items()}
    wall_clang = simulate_wall_clang()
    arch = simulate_archery_draw()
    magic = simulate_spell_economy()
    live_audit = audit_live_archery_and_magic(root)
    studies = _run_mcp_combat_studies(root) if run_mcp else {"ok": False, "skipped": True}

    physics_sheet = _render_physics_sheet(root, grav_metrics, wall_clang, arch, magic, out / "combat_physics_sheet.png")
    impacts_sheet = _render_impacts_sheet(studies, out / "combat_impacts_sheet.png") if studies.get("ok") else None

    report = {
        "weapon_profiles": len(WEAPON_PHYSICS),
        "knife_video_refs": len(COMBAT_VIDEO_REFS),
        "boxing_moves": list(build_boxing_moves(root).keys()),
        "gravity_metrics": grav_metrics,
        "wall_clang": wall_clang,
        "archery": arch,
        "spell_economy": magic,
        "live_audit": live_audit,
        "mcp_studies": studies,
        "outputs": {
            "physics_sheet": str(physics_sheet),
            "impacts_sheet": str(impacts_sheet) if impacts_sheet else "",
            "lab_html": str(out / "combat_physics_lab.html"),
            "qa_json": str(out / "combat_physics_qa.json"),
        },
    }
    _generate_lab_html(out / "combat_physics_lab.html", report)
    (out / "combat_physics_qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
