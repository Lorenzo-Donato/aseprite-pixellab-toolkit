"""Macaquinhos do Caos (Chaos Monkeys) — seeded fuzzing & coherence suite for Alikhann Art Toolkit.

Runs 5 reproducible chaos monkeys:
  1. monkey_rig_morphology: fuzzes archetypes + random body proportions across 8 dirs x all anims.
  2. monkey_equipment_composition: fuzzes ancestry x sex x mixed armor x head/hair/ears/tail composites.
  3. monkey_skin_contrast: audits Monk 1-10 + ancestry skin ramps for monotonic luma and floor contrast.
  4. monkey_reference_pipeline: converts downloaded Wikimedia Commons plates into 80x80 pixel studies.
  5. monkey_aseprite_engine: stress-tests real Aseprite CLI + Lua bridge + aseprite-mcp anatomy checks
     on valid and intentionally fault-injected sprites (height drift, feet slip, E/W asymmetry, half-alpha,
     floating speck, non-ASCII layer names).
  6. monkey_vfx_particles: audits all 11 live assets/fx/*.png sheets and fuzzes all 10 particle presets
     + 6 looping projectile presets + fault-injected VFX strips via aseprite-mcp's vfx.py.
  7. monkey_fencing_qa: audits all 13 Monster Hunter / HEMA weapon archetypes across 8 directions,
     validates kinetic chains, pairwise distinctness, weight-to-tempo coherence, and fuzzes aseprite-mcp
     fencing.py smear generation + fault-injected audit_attack_motion.
"""
from __future__ import annotations

import base64
import json
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from . import aseprite_cli, proportions, reference_library

DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
MIRROR_PAIRS = ((2, 6, "E_W"), (1, 7, "SE_SW"), (3, 5, "NE_NW"))
MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")


def _monkey_rig_morphology(root: Path, rng: random.Random, rounds: int) -> dict:
    """Monkey 1: Fuzz 18 archetypes + random morphologies across 8 dirs x all rig.py animations."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from tools.rig import rig as K

    checks = 0
    issues: list[str] = []
    tested_profiles = list(proportions.BODY_ARCHETYPES.items())
    # Add randomized human-diversity morphologies.
    for i in range(max(12, rounds // 2)):
        H = round(rng.uniform(34.0, 82.0), 1)
        hip = round(rng.uniform(0.46, 0.56), 3)
        shoulder = round(rng.uniform(hip + 0.24, min(0.86, hip + 0.34)), 3)
        neck = round(shoulder + rng.uniform(0.012, 0.028), 3)
        head = round(min(0.96, neck + rng.uniform(0.04, 0.12)), 3)
        shw = round(rng.uniform(0.10, 0.17), 3)
        hipw = round(rng.uniform(0.05, min(0.105, shw * 0.78)), 3)
        uarm = round(rng.uniform(0.16, 0.205), 3)
        farm = round(rng.uniform(0.155, 0.195), 3)
        thigh = round(rng.uniform(0.21, 0.28), 3)
        shin = round(rng.uniform(0.20, 0.27), 3)
        headr = round(rng.uniform(0.07, 0.13), 3)
        tested_profiles.append((f"rand_{i:02d}", {
            "H": H, "hip": hip, "shoulder": shoulder, "neck": neck, "head": head,
            "shw": shw, "hipw": hipw, "uarm": uarm, "farm": farm, "thigh": thigh, "shin": shin, "headr": headr,
        }))

    idle_pose = K.ANIMS["idle"][0]
    anim_names = list(K.ANIMS.keys())
    max_ik_err = 0.0
    max_mirror_err = 0.0

    for name, b in tested_profiles:
        # Check mirror symmetry of neutral idle skeleton across E/W, SE/SW, NE/NW.
        proj_by_dir = {}
        for d in range(8):
            J, _ = K.solve(idle_pose, b)
            proj_by_dir[d] = {k: K.project(v, d) for k, v in J.items()}
            for k, pt in proj_by_dir[d].items():
                checks += 1
                if not all(math.isfinite(c) for c in pt):
                    issues.append(f"{name}/idle/{DIRS_8[d]}/{k}: non-finite coordinate")
        for ia, ib, pair in MIRROR_PAIRS:
            pa, pb = proj_by_dir[ia], proj_by_dir[ib]
            dy_head = abs(pa["HEAD"][1] - pb["HEAD"][1])
            dy_hip = abs(pa["PELVIS"][1] - pb["PELVIS"][1])
            max_mirror_err = max(max_mirror_err, dy_head, dy_hip)
            checks += 1
            if max(dy_head, dy_hip) > 1.5:
                issues.append(f"{name}: {pair} idle Y drift {max(dy_head, dy_hip):.2f}px")

        # Sample random poses across all animations to verify finite IK + limb-length sanity.
        sample_anims = rng.sample(anim_names, min(6, len(anim_names)))
        for aname in sample_anims:
            frames = K.ANIMS[aname]
            p = frames[rng.randrange(len(frames))]
            J, _ = K.solve(p, b)
            checks += 1
            for side in ("LEFT", "RIGHT"):
                ua = float(((J[f"{side} ELBOW"] - J[f"{side} SHOULDER"]) ** 2).sum() ** 0.5)
                fa = float(((J[f"{side} ARM"] - J[f"{side} ELBOW"]) ** 2).sum() ** 0.5)
                max_u = b["uarm"] * b["H"] * 1.05
                max_f = b["farm"] * b["H"] * 1.05
                err = max(0.0, ua - max_u, fa - max_f)
                max_ik_err = max(max_ik_err, err)
                if err > 0.25:
                    issues.append(f"{name}/{aname}/{side}: IK stretch +{err:.2f}px")

    return {
        "passed": len(issues) == 0,
        "profiles_tested": len(tested_profiles),
        "checks": checks,
        "max_ik_stretch_px": round(max_ik_err, 4),
        "max_mirror_y_drift_px": round(max_mirror_err, 4),
        "issues": issues[:25],
    }


def _monkey_equipment_composition(root: Path, rng: random.Random, rounds: int) -> dict:
    """Monkey 2: Fuzz ancestry x sex x mixed armor x headgear/ears/beards across 8 dirs."""
    from PIL import Image

    rig = json.loads((root / "data/rig.json").read_text(encoding="utf-8"))
    chars_dir = root / "assets/characters"
    head_dir = chars_dir / "head"
    cache: dict[Path, Image.Image] = {}

    def load_img(path: Path) -> Image.Image | None:
        if not path.is_file():
            return None
        if path not in cache:
            with Image.open(path) as im:
                cache[path] = im.convert("RGBA")
        return cache[path]

    bodies = [b for b in ("human", "human_f", "isok", "isok_f", "goblin", "goblin_f", "amurrun", "amurrun_f", "elfo", "elfo_f", "anao", "anao_f", "halfling", "halfling_f") if (chars_dir / b / "skin0.png").is_file()]
    sets = ["iron", "leather", "robe"]
    armor_parts = ["chest", "legs", "gloves", "boots"]
    anims = ["idle", "walk", "light1", "roll", "block"]
    closed_helms = {"helm_iron", "hood_robe", "helm_black", "hood_ash", "mask_beak"}
    ears_map = {"goblin": "goblin_orelha", "goblin_f": "goblin_orelha", "amurrun": "amurrun_orelha", "amurrun_f": "amurrun_orelha", "elfo": "elfo_orelha", "elfo_f": "elfo_orelha", "halfling": "halfling_orelha", "halfling_f": "halfling_orelha"}

    checks = 0
    issues: list[str] = []
    half_alpha_hits = 0
    speck_hits = 0
    edge_clip_hits = 0
    samples_for_sheet: list[tuple[str, Image.Image]] = []

    n_combos = max(32, min(rounds, 96))
    for i in range(n_combos):
        body = rng.choice(bodies)
        spec = rig["chars"][body]
        while isinstance(spec, str):
            spec = rig["chars"][spec]
        cell = int(spec["cell"])
        fx, fy = int(spec["fx"]), int(spec["fy"])
        anim = rng.choice(anims)
        start, count = spec["anims"][anim][:2]
        frame_idx = rng.randrange(int(count))
        col = int(start) + frame_idx
        d_idx = rng.randrange(8)

        skin_idx = rng.randrange(4) if (chars_dir / body / f"skin3.png").is_file() else 0
        layers = [f"{body}/skin{skin_idx}"]
        mode = rng.choice(["bare", "full", "mixed"])
        if mode == "full":
            s = rng.choice(sets)
            if (chars_dir / body / f"{s}_full.png").is_file():
                layers.append(f"{body}/{s}_full")
        elif mode == "mixed":
            for part in armor_parts:
                s = rng.choice(sets)
                if (chars_dir / body / f"{s}_{part}.png").is_file():
                    layers.append(f"{body}/{s}_{part}")

        canvas = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
        for rel in layers:
            im = load_img(chars_dir / f"{rel}.png")
            if im is None or (col + 1) * cell > im.width or (d_idx + 1) * cell > im.height:
                continue
            sub = im.crop((col * cell, d_idx * cell, (col + 1) * cell, (d_idx + 1) * cell))
            canvas.alpha_composite(sub)

        # Head overlay (face + optional ear/helm).
        head_tag = "bare"
        if "head" in spec and col < len(spec["head"][d_idx]):
            hx, hy, _rot, hframe = spec["head"][d_idx][col]
            is_isok = body.startswith("isok")
            face_name = f"{body}_face0" if (head_dir / f"{body}_face0.png").is_file() else ("human_f_face0" if body.endswith("_f") else "human_face0")
            heads = [face_name]
            helm_choice = rng.choice([None, "helm_iron", "helm_black", "hood_leather"] if is_isok else [None, "helm_iron"])
            if helm_choice:
                h_prefix = body if is_isok else ("human_f" if body.endswith("_f") else "human")
                hp = head_dir / f"{h_prefix}_{helm_choice}.png"
                if hp.is_file():
                    heads.append(f"{h_prefix}_{helm_choice}")
                    head_tag = helm_choice
            if body in ears_map and (helm_choice not in closed_helms):
                ep = f"{ears_map[body]}{min(skin_idx, 3)}"
                if (head_dir / f"{ep}.png").is_file():
                    heads.append(ep)
            for hn in heads:
                him = load_img(head_dir / f"{hn}.png")
                if him is None:
                    continue
                hs = him.height
                if (int(hframe) + 1) * hs <= him.width:
                    hsub = him.crop((int(hframe) * hs, 0, (int(hframe) + 1) * hs, hs))
                    dx = int(round(fx + hx - hs / 2.0))
                    dy = int(round(fy + hy - hs / 2.0))
                    canvas.alpha_composite(hsub, (dx, dy))

        alpha = canvas.getchannel("A")
        hist = alpha.histogram()
        half = sum(hist[1:255])
        bb = alpha.getbbox()
        checks += 1
        if half > 0:
            half_alpha_hits += 1
            issues.append(f"combo {i} ({body}/{mode}/{anim}/{DIRS_8[d_idx]}/{head_tag}): {half} half-alpha px")
        if bb is None:
            issues.append(f"combo {i} ({body}/{mode}/{anim}/{DIRS_8[d_idx]}): empty composite")
            continue
        if bb[0] == 0 or bb[1] == 0 or bb[2] == cell or bb[3] == cell:
            edge_clip_hits += 1
        # Check isolated 1px detached specks on composite.
        adata = alpha.tobytes()
        specks = 0
        for y in range(bb[1], bb[3]):
            for x in range(bb[0], bb[2]):
                if not adata[y * cell + x]:
                    continue
                nb = 0
                for dy in (-1, 0, 1):
                    ny = y + dy
                    if 0 <= ny < cell:
                        for dx in (-1, 0, 1):
                            if dx == 0 and dy == 0:
                                continue
                            nx = x + dx
                            if 0 <= nx < cell and adata[ny * cell + nx]:
                                nb += 1
                if nb == 0:
                    specks += 1
        if specks > 0:
            speck_hits += 1
            if len(issues) < 25:
                issues.append(f"combo {i} ({body}/{mode}/{anim}/{DIRS_8[d_idx]}): {specks} lone speck(s)")

        if len(samples_for_sheet) < 16 and anim == "idle":
            samples_for_sheet.append((f"{body}:{mode}:{DIRS_8[d_idx]}", canvas.copy()))
        elif len(samples_for_sheet) < 16 and i >= n_combos - 16:
            samples_for_sheet.append((f"{body}:{mode}:{DIRS_8[d_idx]}", canvas.copy()))

    return {
        "passed": half_alpha_hits == 0 and speck_hits == 0,
        "combos_tested": n_combos,
        "checks": checks,
        "half_alpha_combos": half_alpha_hits,
        "lone_speck_combos": speck_hits,
        "edge_clip_combos": edge_clip_hits,
        "issues": issues[:25],
        "_samples": samples_for_sheet,
    }


def _monkey_skin_contrast(root: Path) -> dict:
    """Monkey 3: Validate Monk 1-10 + ancestry skin tone ramps and floor contrast."""
    audit = proportions.audit_skin_contrast(root)
    issues = list(audit["warnings"])
    rim_recs = {k: v["needs_collar_or_rim_on"] for k, v in audit["ramps"].items() if v["needs_collar_or_rim_on"]}
    return {
        "passed": len(issues) == 0,
        "checks": audit["ramps_total"] * 4,
        "ramps_total": audit["ramps_total"],
        "monk_scales": audit["monk_scales"],
        "floors": audit["floors"],
        "rim_separation_notes": rim_recs,
        "issues": issues,
    }


def _monkey_reference_pipeline(root: Path, rng: random.Random) -> dict:
    """Monkey 4: Sample downloaded Wikimedia Commons plates -> 80x80 pixel-art studies."""
    cat_path = root / "art_src/references/catalog.json"
    if not cat_path.is_file():
        return {"passed": False, "checks": 0, "issues": ["catalog.json missing; run fetch-refs"], "_studies": []}
    val = reference_library.validate_catalog(root)
    catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    entries = list(catalog.get("entries", []))
    by_cat: dict[str, list[dict]] = {}
    for e in entries:
        by_cat.setdefault(e["category"], []).append(e)

    sampled: list[dict] = []
    for cat, items in sorted(by_cat.items()):
        sampled.extend(rng.sample(items, min(2, len(items))))

    issues: list[str] = []
    if not val["ok"]:
        issues.extend([f"missing:{m}" for m in val.get("missing_files", [])[:5]])
        issues.extend([f"bad_license:{b}" for b in val.get("invalid_licenses", [])[:5]])

    studies_for_sheet: list[tuple[str, object]] = []
    checks = 0
    for e in sampled:
        p = root / e["local_path"]
        checks += 1
        im = reference_library.convert_plate_to_study_80(p)
        alpha = im.getchannel("A")
        hist = alpha.histogram()
        half = sum(hist[1:255])
        if half > 0:
            issues.append(f"{e['id']}: {half} half-alpha px after conversion")
        if alpha.getbbox() is None:
            issues.append(f"{e['id']}: empty study after background removal")
        else:
            studies_for_sheet.append((e["id"], im))

    return {
        "passed": len(issues) == 0,
        "checks": checks,
        "catalog_total_plates": val["total_plates"],
        "category_counts": val["category_counts"],
        "sampled_converted": len(sampled),
        "issues": issues[:20],
        "_studies": studies_for_sheet,
    }


def _monkey_aseprite_engine(root: Path, rng: random.Random) -> dict:
    """Monkey 5: Stress-test Aseprite CLI + Lua bridge + aseprite-mcp anatomy detectors with fault injection."""
    exe = aseprite_cli.find_aseprite()
    if not exe:
        return {"passed": False, "checks": 0, "issues": ["Aseprite CLI not found"]}

    checks = 0
    issues: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        # 5a. Build 3 diverse anatomy templates directly via Aseprite CLI Lua bridge.
        for arch, skin in (("tall_slender", "mst_02"), ("heavy_stout", "mst_09"), ("anao", "anao_ruddy")):
            out = td_path / f"tpl_{arch}.aseprite"
            res = aseprite_cli.create_anatomy_template(out, archetype=arch, skin_ramp=skin, exe=exe)
            checks += 1
            if not res.get("ok"):
                issues.append(f"anatomy_template {arch} failed: {res.get('stderr') or res.get('error')}")
                continue
            ins = aseprite_cli.inspect_file(out, exe=exe)
            checks += 1
            if not ins.get("ok") or ins["data"]["frames"] != 8:
                issues.append(f"inspect {arch} mismatch: {ins}")

        # 5b. Probe aseprite-mcp's own anatomy/lint detectors via uv inside C:\MCP\aseprite-mcp.
        mcp_ok = False
        mcp_detail = {}
        if MCP_DIR.is_dir() and UV_EXE.is_file():
            # Build clean + intentionally faulty 8-dir sheets to prove detectors catch real bugs.
            from PIL import Image, ImageDraw
            def mk(cx=40, feet=64, h=50, sh=14):
                im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                top = feet - h
                d.ellipse([cx - 5, top, cx + 5, top + 10], fill=(210, 160, 110, 255))
                d.rectangle([cx - sh // 2, top + 11, cx + sh // 2, feet - 14], fill=(100, 110, 130, 255))
                d.rectangle([cx - 5, feet - 13, cx + 5, feet], fill=(60, 50, 44, 255))
                return im

            clean = Image.new("RGBA", (80, 640), (0, 0, 0, 0))
            for row in range(8):
                clean.alpha_composite(mk(), (0, row * 80))
            clean_p = td_path / "clean.png"
            clean.save(clean_p)

            faulty = clean.copy()
            faulty.paste((0, 0, 0, 0), (0, 2 * 80, 80, 3 * 80))
            faulty.alpha_composite(mk(feet=71, h=39, sh=28), (0, 2 * 80))
            faulty_p = td_path / "faulty.png"
            faulty.save(faulty_p)

            # Also check live Alikhann human/skin0.png + isok_f/skin0.png through MCP coherence tool!
            probe = f"""
import asyncio, json
from aseprite_mcp.tools import anatomy
async def main():
    c = json.loads(await anatomy.check_direction_coherence(r"{clean_p}", 8, cell_width=80, cell_height=80))
    f = json.loads(await anatomy.check_direction_coherence(r"{faulty_p}", 8, cell_width=80, cell_height=80))
    h = json.loads(await anatomy.check_direction_coherence(r"{root / 'assets/characters/human/skin0.png'}", 8, cell_width=80, cell_height=80))
    i = json.loads(await anatomy.check_direction_coherence(r"{root / 'assets/characters/isok_f/skin0.png'}", 8, cell_width=80, cell_height=80))
    print(json.dumps({{
        "clean_coherent": c["coherent"],
        "faulty_coherent": f["coherent"],
        "faulty_warnings": len(f["warnings"]),
        "human_summary": h["summary"],
        "isok_f_summary": i["summary"],
    }}))
asyncio.run(main())
"""
            proc = subprocess.run(
                [str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe],
                capture_output=True, text=True, timeout=60,
            )
            checks += 1
            if proc.returncode == 0 and proc.stdout.strip():
                mcp_detail = json.loads(proc.stdout.strip().splitlines()[-1])
                mcp_ok = bool(mcp_detail["clean_coherent"]) and not bool(mcp_detail["faulty_coherent"])
                if not mcp_ok:
                    issues.append(f"aseprite-mcp detector did not separate clean vs faulty: {mcp_detail}")
            else:
                issues.append(f"aseprite-mcp probe failed: {proc.stderr[-300:]}")
        else:
            issues.append("aseprite-mcp directory or uv.exe not found")

    return {
        "passed": len(issues) == 0,
        "checks": checks,
        "mcp_fault_injection_ok": mcp_ok,
        "mcp_detail": mcp_detail,
        "issues": issues,
    }


def _monkey_vfx_particles(root: Path, rng: random.Random) -> dict:
    """Monkey 6: Audit live assets/fx/*.png + fuzz all 10 particle & 6 projectile presets via aseprite-mcp."""
    from . import vfx_engine

    live = vfx_engine.audit_project_vfx(root)
    checks = live["total_sheets"]
    issues: list[str] = []
    if live["total_sheets"] < 10:
        issues.append(f"Expected >= 10 live FX sheets, found {live['total_sheets']}")

    mcp_ok = False
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        seed_base = rng.randint(1, 9999)
        probe = f"""
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import vfx

async def main():
    with tempfile.TemporaryDirectory() as td:
        pdir = Path(td)
        ok_p = 0
        ok_pr = 0
        bad = []
        for idx, preset in enumerate(sorted(vfx.PARTICLE_PRESETS)):
            sz = [32, 48, 64][idx % 3]
            fr = [5, 6, 8][idx % 3]
            out = pdir / f"{{preset}}.png"
            await vfx.generate_particle_vfx(str(out), preset=preset, width=sz, height=sz, frames=fr, seed={seed_base} + idx, overwrite=True)
            aud = json.loads(await vfx.audit_vfx_sheet(str(out), max_colors=16))
            if aud["valid"]:
                ok_p += 1
            else:
                bad.append((preset, aud["warnings"]))
        for idx, preset in enumerate(sorted(vfx.PROJECTILE_PRESETS)):
            sz = [24, 32, 40][idx % 3]
            fr = [4, 6, 8][idx % 3]
            out = pdir / f"proj_{{preset}}.png"
            await vfx.generate_projectile_vfx(str(out), preset=preset, width=sz, height=sz, frames=fr, seed={seed_base} + 100 + idx, overwrite=True)
            aud = json.loads(await vfx.audit_vfx_sheet(str(out), max_colors=16, expect_loop=True))
            if aud["valid"]:
                ok_pr += 1
            else:
                bad.append((preset, aud["warnings"]))
        # Fault injection: half-alpha + edge bleed must be flagged.
        fault = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
        fault.putpixel((0, 0), (255, 120, 40, 128))
        fault.putpixel((15, 15), (255, 255, 255, 255))
        fp = pdir / "fault.png"
        fault.save(fp)
        faud = json.loads(await vfx.audit_vfx_sheet(str(fp), max_colors=8))
        print(json.dumps({{
            "particle_ok": ok_p,
            "particle_total": len(vfx.PARTICLE_PRESETS),
            "proj_ok": ok_pr,
            "proj_total": len(vfx.PROJECTILE_PRESETS),
            "fault_caught": not faud["valid"],
            "bad": bad,
        }}))

asyncio.run(main())
"""
        proc = subprocess.run(
            [str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe],
            capture_output=True, text=True, timeout=90,
        )
        checks += 17
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            mcp_ok = (
                mcp_summary["particle_ok"] == mcp_summary["particle_total"]
                and mcp_summary["proj_ok"] == mcp_summary["proj_total"]
                and bool(mcp_summary["fault_caught"])
            )
            if not mcp_ok:
                issues.append(f"VFX monkey failures: {mcp_summary}")
        else:
            issues.append(f"VFX probe failed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {
        "passed": len(issues) == 0,
        "checks": checks,
        "live_sheets_audited": live["total_sheets"],
        "live_half_alpha_report": live["half_alpha_sheets"],
        "mcp_vfx_ok": mcp_ok,
        "mcp_summary": mcp_summary,
        "issues": issues,
    }


def _monkey_fencing_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 7: Audit 13 HEMA weapon archetypes + fuzz aseprite-mcp fencing.py smears & fault injection."""
    from . import fencing_engine

    qa = fencing_engine.audit_fencing_qa(root, run_mcp_studies=False)
    checks = qa["tip_points_projected"] + qa["rear_occlusion_checks"] + qa["held_sprite_parity"]["weapons_checked"]
    issues = list(qa["kinetic_issues"]) + list(qa["arc_issues"])
    if not qa["distinctness"]["all_distinct"]:
        issues.append(f"Closest weapon pair too similar: {qa['distinctness']}")
    if qa["weight_tempo"]["inversions"]:
        issues.append(f"Weight/tempo inversions: {qa['weight_tempo']['inversions']}")

    mcp_ok = False
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import fencing

async def main():
    with tempfile.TemporaryDirectory() as td:
        pdir = Path(td)
        ok_s = 0
        bad = []
        for idx, style in enumerate(sorted(fencing.WEAPON_SMEARS)):
            sz = [48, 64][idx % 2]
            fr = [5, 6][idx % 2]
            out = pdir / f"{style}.png"
            meta = json.loads(await fencing.generate_weapon_smear(str(out), weapon_style=style, width=sz, height=sz, frames=fr, overwrite=True))
            aud = json.loads(await fencing.audit_attack_motion(str(out), attack_type=meta["move_type"], max_colors=16))
            if aud["valid"]:
                ok_s += 1
            else:
                bad.append((style, aud["warnings"]))
        # Fault injection: half-alpha + edge bleed + non-dissipating tail.
        fault = Image.new("RGBA", (96, 32), (0, 0, 0, 0))
        fault.putpixel((0, 0), (255, 220, 120, 128))
        for y in range(4, 28):
            for x in range(68, 92):
                fault.putpixel((x, y), (255, 255, 255, 255))
        fp = pdir / "fault.png"
        fault.save(fp)
        faud = json.loads(await fencing.audit_attack_motion(str(fp), attack_type="slash", max_colors=12))
        print(json.dumps({"smears_ok": ok_s, "smears_total": len(fencing.WEAPON_SMEARS), "fault_caught": not faud["valid"], "bad": bad}))

asyncio.run(main())
"""
        proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=90)
        checks += 11
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            mcp_ok = mcp_summary["smears_ok"] == mcp_summary["smears_total"] and bool(mcp_summary["fault_caught"])
            if not mcp_ok:
                issues.append(f"Fencing MCP smear failures: {mcp_summary}")
        else:
            issues.append(f"Fencing MCP probe failed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {
        "passed": len(issues) == 0,
        "checks": checks,
        "archetypes": qa["archetypes_count"],
        "min_distinctness": qa["distinctness"]["min_pairwise_distance"],
        "closest_pair": qa["distinctness"]["closest_pair"],
        "mcp_fencing_ok": mcp_ok,
        "mcp_summary": mcp_summary,
        "issues": issues[:20],
    }


def _render_chaos_sheet(
    root: Path,
    out_dir: Path,
    comp_samples: list[tuple[str, object]],
    ref_studies: list[tuple[str, object]],
) -> tuple[Path, Path]:
    from PIL import Image, ImageDraw

    out_dir.mkdir(parents=True, exist_ok=True)
    cell = 80
    scale = 2
    tile = cell * scale
    cols = 8
    rows_comp = 2
    rows_skin = 1
    rows_ref = 1
    sheet_w = cols * tile + 20
    sheet_h = (rows_comp * (tile + 18)) + 132 + (rows_ref * (tile + 26)) + 36
    canvas = Image.new("RGBA", (sheet_w, sheet_h), (18, 15, 22, 255))
    draw = ImageDraw.Draw(canvas)

    # Section 1: Chaos composite characters over Trov floor.
    floor_im = None
    fp = root / "art_src/tex_floor_trove.png"
    if fp.is_file():
        with Image.open(fp) as fraw:
            floor_im = fraw.convert("RGBA")

    draw.text((10, 6), "Macaquinhos do Caos — Composicoes Aleatorias (2x)", fill=(235, 184, 94, 255))
    for idx, (label, spr) in enumerate(comp_samples[:16]):
        r, c = divmod(idx, cols)
        ox = 10 + c * tile
        oy = 22 + r * (tile + 18)
        if floor_im is not None:
            for ty in range(0, tile, floor_im.height):
                for tx in range(0, tile, floor_im.width):
                    crop = floor_im.crop((0, 0, min(floor_im.width, tile - tx), min(floor_im.height, tile - ty)))
                    canvas.alpha_composite(crop, (ox + tx, oy + ty))
        else:
            draw.rectangle([ox, oy, ox + tile, oy + tile], fill=(42, 46, 38, 255))
        spr_2x = spr.resize((tile, tile), Image.Resampling.NEAREST)
        canvas.alpha_composite(spr_2x, (ox, oy))
        draw.text((ox + 2, oy + tile + 2), label[:22], fill=(220, 212, 196, 255))

    # Section 2: Monk Skin Tone 1-10 ramps on Trov, Sewer, and Chapel floor strips.
    sy = 22 + rows_comp * (tile + 18) + 10
    draw.text((10, sy), "Escala Monk MST-01..10 (4 tons) sobre pisos: Trov / Esgotos / Capela", fill=(235, 184, 94, 255))
    sy += 26
    floor_paths = [("Trov", root / "art_src/tex_floor_trove.png"), ("Esg", root / "art_src/tex_floor_sewer.png"), ("Cap", root / "art_src/tex_floor_chapel.png")]
    monk_ids = [f"mst_{i:02d}" for i in range(1, 11)]
    swatch_w = (sheet_w - 20) // 10
    for fi, (fname, fpath) in enumerate(floor_paths):
        fy0 = sy + fi * 30
        if fpath.is_file():
            with Image.open(fpath) as fl:
                fl_rgba = fl.convert("RGBA")
                for tx in range(10, sheet_w - 10, fl_rgba.width):
                    cw = min(fl_rgba.width, sheet_w - 10 - tx)
                    canvas.alpha_composite(fl_rgba.crop((0, 0, cw, min(28, fl_rgba.height))), (tx, fy0))
        for mi, mid in enumerate(monk_ids):
            ramp = proportions.SKIN_TONE_RAMPS[mid]["ramp"]
            mx = 10 + mi * swatch_w + 6
            step_w = max(8, (swatch_w - 18) // 4)
            for si, hx in enumerate(ramp):
                rgb = proportions.hex_to_rgb(hx)
                draw.rectangle([mx + si * step_w, fy0 + 5, mx + (si + 1) * step_w - 1, fy0 + 23], fill=(*rgb, 255))
            if fi == 0:
                draw.text((mx, fy0 - 11), mid.upper(), fill=(210, 200, 182, 255))

    # Section 3: Wikimedia Commons reference -> 80x80 pixel-art study thumbnails.
    ry = sy + 100
    draw.text((10, ry), "Referencias Wikimedia Commons -> Estudos 80x80 (2x)", fill=(235, 184, 94, 255))
    ry += 18
    for idx, (rid, st_im) in enumerate(ref_studies[:cols]):
        ox = 10 + idx * tile
        draw.rectangle([ox, ry, ox + tile - 2, ry + tile - 2], fill=(32, 30, 38, 255))
        canvas.alpha_composite(st_im.resize((tile, tile), Image.Resampling.NEAREST), (ox, ry))
        draw.text((ox + 2, ry + tile + 2), rid, fill=(210, 200, 182, 255))

    sheet_path = out_dir / "chaos_monkeys_sheet.png"
    canvas.save(sheet_path, "PNG")
    b64 = base64.b64encode(sheet_path.read_bytes()).decode("ascii")
    html_path = out_dir / "chaos_lab.html"
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Alikhann — Macaquinhos do Caos Lab</title>
<style>
  body {{ background:#121018; color:#e8dec8; font-family:system-ui,sans-serif; margin:20px; }}
  h1 {{ color:#ebb85e; margin-bottom:6px; }}
  .bar {{ display:flex; gap:10px; margin:12px 0; }}
  button {{ background:#262130; color:#e8dec8; border:1px solid #8a6d3b; padding:6px 12px; cursor:pointer; }}
  img {{ image-rendering:pixelated; display:block; border:1px solid #594a30; }}
</style>
</head>
<body>
<h1>Alikhann — Macaquinhos do Caos Lab</h1>
<div class="bar">
  <button onclick="setZ(0.5)">Escala 1x real</button>
  <button onclick="setZ(1)">Escala 2x</button>
  <button onclick="setZ(2)">Escala 4x</button>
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


def _monkey_animatic_engine(root: Path, rng: random.Random) -> dict:
    """Monkey 8: Fuzz 5 acting rigs, audit live assets/cine/*.png, and test aseprite-mcp animatic tools."""
    from . import animatic_engine

    issues: list[str] = []
    checks = 0
    for sid in ("lift_ally", "channel_ritual", "blasphemous_idle", "standoff_dolly", "ally_shield_brace"):
        sd = animatic_engine.render_acting_scene(sid)
        checks += sd["frames_count"]
        if sd["nan_detected"]:
            issues.append(f"{sid}: NaN detected in projected joint")
        if sd["images"][0].size != (animatic_engine.W, animatic_engine.H):
            issues.append(f"{sid}: bad frame size {sd['images'][0].size}")
        if sid == "lift_ally":
            checks += 1
            if not sd["contact_dists_h"] or min(sd["contact_dists_h"]) > 0.45:
                issues.append(f"lift_ally: contact distance too wide ({sd['contact_dists_h']})")
        if sid == "channel_ritual":
            checks += 1
            if len(sd["arcane_heights"]) < 2 or sd["arcane_heights"][-1] <= sd["arcane_heights"][0]:
                issues.append(f"channel_ritual: arcane orb did not rise ({sd['arcane_heights']})")

    cine = animatic_engine.audit_existing_cine(root)
    checks += cine["summary"]["total"]
    if cine["summary"]["total"] < 5:
        issues.append(f"Expected >= 5 live cine plates, found {cine['summary']['total']}")

    mcp_ok = False
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        probe = f"""
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from aseprite_mcp.tools import animatic

async def main():
    with tempfile.TemporaryDirectory() as td:
        pdir = Path(td)
        sb = pdir / "sb.aseprite"
        r1 = json.loads(await animatic.create_animatic_storyboard(str(sb), [{{"name":"a","frames":2}},{{"name":"b","frames":2}}], width=320, height=180, overwrite=True))
        src = pdir / "src"
        src.mkdir()
        for i in range(3):
            im = Image.new("RGB", (640, 360), (18, 26, 44))
            dr = ImageDraw.Draw(im)
            dr.rectangle([0, 180, 640, 360], fill=(32, 42, 60))
            ox = 200 + i * 80
            dr.ellipse([ox-30, 130, ox+30, 190], fill=(95, 240, 230))
            im.save(src / f"{{i+1:03d}}.png")
        ase = pdir / "pix.aseprite"
        stp = pdir / "pix_strip.png"
        r2 = json.loads(await animatic.pixelize_render_sequence(str(src), str(ase), width=320, height=180, colors=24, dither="bayer", export_strip=str(stp), overwrite=True))
        aud = json.loads(await animatic.audit_animatic_film(str(stp), frame_count=3, max_colors=32))
        bad = Image.new("RGB", (300, 170), (0, 0, 0))
        px = bad.load()
        for y in range(170):
            for x in range(300):
                px[x, y] = ((x*7)%255, (y*11)%255, ((x+y)*5)%255)
        bp = pdir / "bad.png"
        bad.save(bp)
        faud = json.loads(await animatic.audit_animatic_film(str(bp), expected_width=320, expected_height=180, max_colors=48))
        print(json.dumps({{
            "sb_ok": bool(r1.get("ok")),
            "pix_ok": bool(r2.get("ok")),
            "aud_valid": bool(aud.get("valid")),
            "fault_caught": not faud.get("valid"),
        }}))

asyncio.run(main())
"""
        proc = subprocess.run(
            [str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe],
            capture_output=True, text=True, timeout=90,
        )
        checks += 4
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            mcp_ok = all(bool(mcp_summary.get(k)) for k in ("sb_ok", "pix_ok", "aud_valid", "fault_caught"))
            if not mcp_ok:
                issues.append(f"Animatic MCP probe failed: {mcp_summary}")
        else:
            issues.append(f"Animatic probe failed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {
        "passed": len(issues) == 0,
        "checks": checks,
        "live_cine_plates": cine["summary"]["total"],
        "live_cine_valid": cine["summary"]["valid"],
        "mcp_animatic_ok": mcp_ok,
        "mcp_summary": mcp_summary,
        "issues": issues,
    }


def _monkey_combat_physics(root: Path, rng: random.Random) -> dict:
    """Monkey 9: Verify weapon gravity/inertia order, choked axe, wall-clang, boxing IK, finite quiver/slots & impact FX."""
    from . import combat_physics_engine as cpe

    issues: list[str] = []
    gm = {k: cpe.compute_gravity_metrics(v) for k, v in cpe.WEAPON_PHYSICS.items()}
    checks = len(gm)

    # Inertia ordering checks
    if not (gm["espada_gigante"]["inertia_kgm2"] > gm["montante"]["inertia_kgm2"] > gm["espada_1m"]["inertia_kgm2"] > gm["adaga_cqc"]["inertia_kgm2"] > gm["monge_boxe"]["inertia_kgm2"]):
        issues.append("Unexpected sword/dagger/boxing inertia ordering")
    if not (gm["machado_enforcado"]["inertia_kgm2"] < gm["machado_2m_cabo"]["inertia_kgm2"] * 0.45):
        issues.append(f"Choked axe inertia too high vs 2H full haft: {gm['machado_enforcado']['inertia_kgm2']} vs {gm['machado_2m_cabo']['inertia_kgm2']}")
    checks += 2

    # Dark Souls wall-clang checks in 44px corridor
    wc = cpe.simulate_wall_clang()
    if not wc["espada_gigante"]["44"]["clanged"] or wc["adaga_cqc"]["44"]["clanged"] or wc["monge_boxe"]["44"]["clanged"]:
        issues.append("Wall-clang corridor 44px invariant failed")
    checks += 3

    # Finite quiver & Pathfinder spell slots
    arch = cpe.simulate_archery_draw()
    magic = cpe.simulate_spell_economy()
    if not arch["quiver_test"]["blocked_when_empty"]:
        issues.append("Quiver failed to block empty bow shot")
    if not magic["spam_blocked"]:
        issues.append("Spell economy failed to block exhausted spell slot")
    checks += 2

    # Boxing IK poses NaN check
    bmoves = cpe.build_boxing_moves(root)
    K = cpe._load_rig(root)
    for mname, poses in bmoves.items():
        gposes = cpe.apply_gravity_curve(poses, 0.25, 0.10)
        for p in gposes:
            J, _ = K.solve(p, K.HUMAN)
            for xy in J.values():
                if not all(math.isfinite(float(v)) for v in xy):
                    issues.append(f"NaN in boxing move {mname}")
            checks += 1

    # Fuzz aseprite-mcp new smears + impact FX presets
    mcp_ok = False
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import fencing

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        ok_s = 0
        for s in ("boxing_jab", "boxing_hook", "katana_iai", "axe_choked_hook"):
            out = p / f"{s}.png"
            m = json.loads(await fencing.generate_weapon_smear(str(out), weapon_style=s, width=64, height=64, frames=6, overwrite=True))
            aud = json.loads(await fencing.audit_attack_motion(str(out), attack_type=m["move_type"], max_colors=16))
            if aud["valid"]:
                ok_s += 1
        ok_i = 0
        for fx in ("wall_clang", "boxing_ko", "dagger_crit", "axe_trip"):
            out = p / f"{fx}.png"
            await fencing.generate_impact_fx(str(out), impact_type=fx, width=48, height=48, frames=6, overwrite=True)
            im = Image.open(out).convert("RGBA")
            if all(a in (0, 255) for a in im.getchannel("A").tobytes()):
                ok_i += 1
        print(json.dumps({"smears_ok": ok_s, "impacts_ok": ok_i}))

asyncio.run(main())
"""
        proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=90)
        checks += 8
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            mcp_ok = mcp_summary["smears_ok"] == 4 and mcp_summary["impacts_ok"] == 4
            if not mcp_ok:
                issues.append(f"Combat physics MCP probe failed: {mcp_summary}")
        else:
            issues.append(f"Combat physics probe failed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {
        "passed": len(issues) == 0,
        "checks": checks,
        "mcp_combat_ok": mcp_ok,
        "mcp_summary": mcp_summary,
        "issues": issues,
    }


def _monkey_customization_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 10: Validate 72 distinct faces, 8 Kobold frills, 12 hairs, 12 accessories + aseprite-mcp head QA."""
    from . import customization_engine as ce

    issues: list[str] = []
    checks = 0
    # 1. Verify all 72 faces are pairwise distinct per species+gender.
    for sp in ce.SPECIES_LIST:
        for g in ce.GENDERS:
            hashes = set()
            for st in ce.FACE_STYLES:
                im = ce.generate_face_strip(sp, g, st)
                checks += 1
                if im.size != (448, 56):
                    issues.append(f"{sp}_{g}_{st}: bad size {im.size}")
                if not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
                    issues.append(f"{sp}_{g}_{st}: half-alpha")
                hashes.add(im.tobytes())
            if len(hashes) != len(ce.FACE_STYLES):
                issues.append(f"{sp}_{g}: duplicate face styles ({len(hashes)}/{len(ce.FACE_STYLES)})")

    # 2. Verify all 8 Kobold frills & 10 tintable hairs are pure grayscale, binary alpha, 448x56.
    for fid in ce.KOBOLD_FRILLS:
        im = ce.generate_kobold_frill(fid)
        checks += 1
        if im.size != (448, 56):
            issues.append(f"{fid}: bad size")
        px = im.load()
        for y in range(56):
            for x in range(448):
                r, g, b, a = px[x, y]
                if a not in (0, 255) or (a > 0 and not (r == g == b)):
                    issues.append(f"{fid}: bad alpha/grayscale at ({x},{y})")
                    break
            else:
                continue
            break

    for hid in ce.NEW_HAIRS:
        im = ce.generate_hair_or_cap(hid)
        checks += 1
        if im.size != (448, 56) or not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
            issues.append(f"{hid}: bad size or alpha")
    for aid in ce.NEW_ACCESSORIES:
        im = ce.generate_accessory(aid)
        checks += 1
        if im.size != (448, 56) or not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
            issues.append(f"{aid}: bad size or alpha")

    # 3. Call aseprite-mcp customization.audit_head_strip + fault injection.
    mcp_ok = False
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from aseprite_mcp.tools import customization

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        ok_im = Image.new("RGBA", (448, 56), (0, 0, 0, 0))
        d = ImageDraw.Draw(ok_im)
        for i in range(8):
            d.ellipse([i*56+21, 20, i*56+35, 34], fill=(140,140,140,255), outline=(30,30,30,255))
        op = p / "ok.png"; ok_im.save(op)
        bad_im = ok_im.copy(); bad_im.putpixel((28, 28), (200, 80, 60, 128))
        bp = p / "bad.png"; bad_im.save(bp)
        r1 = json.loads(await customization.audit_head_strip(str(op), check_grayscale=True, check_symmetry=True))
        r2 = json.loads(await customization.audit_head_strip(str(bp), check_grayscale=True))
        print(json.dumps({"ok_valid": r1["valid"], "fault_caught": not r2["valid"]}))

asyncio.run(main())
"""
        proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=60)
        checks += 2
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            mcp_ok = bool(mcp_summary.get("ok_valid")) and bool(mcp_summary.get("fault_caught"))
            if not mcp_ok:
                issues.append(f"Customization MCP probe failed: {mcp_summary}")
        else:
            issues.append(f"Customization probe failed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {"passed": len(issues) == 0, "checks": checks, "mcp_customization_ok": mcp_ok, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_chaos_arena(root: Path, rng: random.Random) -> dict:
    """Monkey 11: Fuzz 16-fighter combinatorial roster across all 9 species + aseprite-mcp lighting.py relighting & diorama."""
    from . import chaos_arena_engine as cae

    issues: list[str] = []
    roster = cae.forge_chaos_roster(root, seed=rng.randint(1, 9999), count=16)
    checks = len(roster)
    species_seen = {r["species"] for r in roster}
    if len(species_seen) != 9:
        issues.append(f"Expected 9 species in roster, got {len(species_seen)}")
    sigs = {(r["species"], r["gender"], r["face"], r["frill"], r["hair"], r["acc"], r["weapon"]) for r in roster}
    if len(sigs) != len(roster):
        issues.append("Duplicate fighters found in chaos roster")
    for r in roster[:4]:
        im = cae.render_fighter_sprite(root, r, dir_idx=0, canvas_sz=84)
        checks += 1
        if im.size != (84, 84) or not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
            issues.append(f"{r['id']}: bad fighter sprite size/alpha")

    mcp_ok = False
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from aseprite_mcp.tools import lighting

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        sp = p / "sp.png"
        im = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([18, 12, 30, 42], fill=(140, 146, 162, 255), outline=(22, 18, 24, 255))
        im.save(sp)
        lit = p / "lit.png"
        await lighting.apply_pixel_lighting(str(sp), str(lit), lights=[{"x":4,"y":20,"color":"#ffb458","radius":40,"intensity":1.6}], cast_shadow={"dx":4,"dy":0,"squash":0.35}, overwrite=True)
        lim = Image.open(lit).convert("RGBA")
        bin_ok = all(a in (0, 255) for a in lim.getchannel("A").tobytes())
        luma_ok = sum(lim.getpixel((19, 24))[:3]) > sum(lim.getpixel((29, 24))[:3])
        dio = p / "dio.png"
        r2 = json.loads(await lighting.compose_battle_diorama(str(dio), sprites=[{"path":str(sp),"x":110,"y":142},{"path":str(sp),"x":210,"y":142,"flip_x":True}], lights=[{"x":60,"y":100,"color":"#ff9642","radius":140,"intensity":1.4}], overwrite=True))
        print(json.dumps({"bin_ok": bin_ok, "luma_ok": luma_ok, "dio_ok": bool(r2.get("ok"))}))

asyncio.run(main())
"""
        proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=60)
        checks += 3
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            mcp_ok = all(bool(mcp_summary.get(k)) for k in ("bin_ok", "luma_ok", "dio_ok"))
            if not mcp_ok:
                issues.append(f"Lighting MCP probe failed: {mcp_summary}")
        else:
            issues.append(f"Lighting probe failed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {"passed": len(issues) == 0, "checks": checks, "mcp_lighting_ok": mcp_ok, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_dwarf_craft_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 12: Verify Warcraft/LOTR heroic dwarf proportions, 8 monumental grayscale beards, 8 sculpted faces & 8-dir bodies."""
    from . import dwarf_craft_engine as dce

    issues: list[str] = []
    checks = 0

    # 1. Proportions invariants: dwarf shoulders massively wider than human, female NOT shrunken thin human.
    hm = proportions.BODY_ARCHETYPES["humano"]
    dm = proportions.BODY_ARCHETYPES["dwarf_heroic_m"]
    df = proportions.BODY_ARCHETYPES["dwarf_heroic_f"]
    di = proportions.BODY_ARCHETYPES["dwarf_ironbreaker"]
    checks += 4
    if not (dm["shw"] >= 0.20 and dm["shoulder_width_px"] >= 21 and dm["shw"] > hm["shw"] * 1.5):
        issues.append(f"dwarf_heroic_m shoulders too narrow: {dm['shw']} / {dm['shoulder_width_px']}px")
    if not (df["shw"] >= 0.175 and df["shoulder_width_px"] >= 19 and df["shw"] > hm["shw"] * 1.3):
        issues.append(f"dwarf_heroic_f shoulders too narrow (looks shrunken human?): {df['shw']}")
    if not (di["shw"] >= dm["shw"]):
        issues.append("dwarf_ironbreaker should be at least as broad as dwarf_heroic_m")

    # 2. Validate 8 monumental beards (448x56, binary alpha, pure grayscale, distinct, chest height >= 16px in S).
    beard_hashes = set()
    for bid in dce.DWARF_BEARDS:
        bim = dce.generate_dwarf_beard(bid)
        checks += 1
        if bim.size != (448, 56):
            issues.append(f"{bid}: bad size {bim.size}")
        px = bim.load()
        for y in range(56):
            for x in range(448):
                r, g, b, a = px[x, y]
                if a not in (0, 255) or (a > 0 and not (r == g == b)):
                    issues.append(f"{bid}: bad alpha/grayscale at ({x},{y})")
                    break
            else:
                continue
            break
        s_crop = bim.crop((0, 0, 56, 56)).getchannel("A").getbbox()
        if not s_crop or (s_crop[3] - s_crop[1]) < 16:
            issues.append(f"{bid}: beard too short in S ({s_crop})")
        beard_hashes.add(bim.tobytes())
    if len(beard_hashes) != len(dce.DWARF_BEARDS):
        issues.append(f"Duplicate dwarf beards ({len(beard_hashes)}/{len(dce.DWARF_BEARDS)})")

    # 3. Validate 8 sculpted faces (4M + 4F, 448x56, binary alpha, distinct).
    face_hashes = set()
    for g in ("m", "f"):
        for st in dce.DWARF_FACE_STYLES:
            fim = dce.generate_dwarf_face(g, st)
            checks += 1
            if fim.size != (448, 56) or not all(a in (0, 255) for a in fim.getchannel("A").tobytes()):
                issues.append(f"anao_{g}_{st}: bad size/alpha")
            face_hashes.add(fim.tobytes())
    if len(face_hashes) != 8:
        issues.append(f"Duplicate dwarf faces ({len(face_hashes)}/8)")

    # 4. Validate 8-dir heroic dwarf body sheets (640x80, binary alpha, measured shoulder width > human).
    bm = dce.build_dwarf_body_sheet("m")
    bf = dce.build_dwarf_body_sheet("f")
    checks += 2
    for lbl, bsheet in (("anao_heroico_m", bm), ("anao_heroico_f", bf)):
        if bsheet.size != (640, 80) or not all(a in (0, 255) for a in bsheet.getchannel("A").tobytes()):
            issues.append(f"{lbl}: bad size/alpha")
    m_shw = dce._measure_shoulder_width(bm, dir_idx=0)
    f_shw = dce._measure_shoulder_width(bf, dir_idx=0)
    if m_shw < 24 or f_shw < 20:
        issues.append(f"Body pixel shoulder span too narrow: M={m_shw}px, F={f_shw}px")

    return {"passed": len(issues) == 0, "checks": checks, "measured_m_px": m_shw, "measured_f_px": f_shw, "issues": issues}


def _monkey_pixel_craft_detail(root: Path, rng: random.Random) -> dict:
    """Monkey 13: Probe aseprite-mcp detail.py (analyze_pixel_craft_quality + refine_pixel_craft sel-out + fault injection)."""
    issues: list[str] = []
    checks = 0
    mcp_summary: dict = {}
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"passed": False, "checks": 1, "issues": ["aseprite-mcp or uv.exe not found"]}

    probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from aseprite_mcp.tools import detail

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        bad = p / "bad.png"
        im = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([12, 10, 35, 38], fill=(160, 120, 96, 255), outline=(0, 0, 0, 255))
        im.save(bad)
        flat_out = p / "refined.png"
        ase_out = p / "refined.aseprite"
        r_ref = json.loads(await detail.refine_pixel_craft(str(bad), str(flat_out), light_dir="top_left", overwrite=True))
        r_ase = json.loads(await detail.refine_pixel_craft(str(bad), str(ase_out), light_dir="top_left", overwrite=True))
        im.putpixel((20, 20), (255, 0, 255, 128))
        im.putpixel((24, 24), (10, 250, 10, 255))
        im.save(bad)
        r_fault = json.loads(await detail.analyze_pixel_craft_quality(str(bad)))
        with Image.open(flat_out) as rim:
            bin_ok = all(a in (0, 255) for a in rim.convert("RGBA").getchannel("A").tobytes())
        print(json.dumps({
            "fault_caught": not r_fault["valid"],
            "score_improved": r_ref["after_score"] > r_ref["before_score"],
            "sel_out_pos": r_ref["after_metrics"]["sel_out_ratio"] > 0.0,
            "bin_ok": bin_ok,
            "ase_ok": bool(r_ase["ok"]) and ase_out.is_file(),
            "before": r_ref["before_score"],
            "after": r_ref["after_score"],
        }))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=60)
    checks += 5
    if proc.returncode == 0 and proc.stdout.strip():
        mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
        ok = all(bool(mcp_summary.get(k)) for k in ("fault_caught", "score_improved", "sel_out_pos", "bin_ok", "ase_ok"))
        if not ok:
            issues.append(f"detail.py MCP probe failed: {mcp_summary}")
    else:
        issues.append(f"detail.py probe crashed: {proc.stderr[-300:]}")
    return {"passed": len(issues) == 0, "checks": checks, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_blood_bleed_poison_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 14: Fuzz aseprite-mcp 16+ Blood, Bleed, Poison & Ground-Decal Engine + real actor blood colors."""
    from . import blood_engine as be

    issues: list[str] = []
    colors = be.extract_actor_blood_colors(root)
    checks = len(colors)
    if len(colors) < 4:
        issues.append(f"Expected >= 4 distinct real blood colors from actors.json, got {len(colors)}")

    mcp_summary: dict = {}
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"passed": False, "checks": checks + 1, "issues": ["aseprite-mcp or uv.exe not found"]}

    probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import blood

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        fx_ok = 0
        for et, tm in (("arterial_spray", "crimson"), ("bleed_rupture", "crimson"), ("poison_bubbles", "venom"), ("poison_blood_mix", "crimson")):
            fp = p / f"{et}.png"
            await blood.generate_blood_fx(str(fp), effect_type=et, width=64, height=64, frames=6, tint_mode=tm, overwrite=True)
            aud = json.loads(await blood.audit_blood_fx(str(fp), expected_frames=6, cell_width=64, cell_height=64, max_colors=24))
            if aud["valid"]:
                fx_ok += 1
        gp = p / "gray.png"
        await blood.generate_blood_fx(str(gp), effect_type="bleed_rupture", frames=4, tint_mode="grayscale", overwrite=True)
        g_aud = json.loads(await blood.audit_blood_fx(str(gp), expected_frames=4, cell_width=64, cell_height=64, check_grayscale=True))
        dp = p / "pool.png"
        await blood.generate_ground_decal(str(dp), decal_type="blood_pool", width=64, height=48, frames=4, overwrite=True)
        d_aud = json.loads(await blood.audit_blood_fx(str(dp), expected_frames=4, cell_width=64, cell_height=48))
        ase = p / "spray.aseprite"
        r_ase = json.loads(await blood.generate_blood_fx(str(ase), effect_type="crit_execution", frames=4, overwrite=True))
        # Fault injection: half-alpha + edge bleed + non-gray pixel
        with Image.open(gp) as raw:
            bad = raw.convert("RGBA")
        bad.putpixel((12, 12), (240, 40, 40, 128))
        bad.putpixel((0, 8), (200, 200, 200, 255))
        bp = p / "bad.png"
        bad.save(bp)
        b_aud = json.loads(await blood.audit_blood_fx(str(bp), expected_frames=4, cell_width=64, cell_height=64, check_grayscale=True))
        print(json.dumps({
            "fx_ok": fx_ok,
            "gray_ok": bool(g_aud["valid"]),
            "decal_ok": bool(d_aud["valid"]),
            "ase_ok": bool(r_ase["ok"]) and ase.is_file(),
            "fault_caught": (not b_aud["valid"]) and b_aud["half_alpha_pixels"] >= 1 and b_aud["non_gray_pixels"] >= 1 and 1 in b_aud["edge_bleed_frames"],
        }))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=90)
    checks += 8
    if proc.returncode == 0 and proc.stdout.strip():
        mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
        ok = mcp_summary.get("fx_ok") == 4 and all(bool(mcp_summary.get(k)) for k in ("gray_ok", "decal_ok", "ase_ok", "fault_caught"))
        if not ok:
            issues.append(f"blood.py MCP probe failed: {mcp_summary}")
    else:
        issues.append(f"blood.py probe crashed: {proc.stderr[-300:]}")
    return {"passed": len(issues) == 0, "checks": checks, "actor_blood_colors": len(colors), "mcp_summary": mcp_summary, "issues": issues}


def _monkey_hair_qa_strands(root: Path, rng: random.Random) -> dict:
    """Monkey 15: Verify 12 revisited multi-strand hairs + probe aseprite-mcp hair.py (audit, enhance, 3D complex + fault injection)."""
    from . import customization_engine as ce

    issues: list[str] = []
    checks = 0
    seen = set()
    for hid in ce.NEW_HAIRS:
        im = ce.generate_hair_or_cap(hid)
        checks += 1
        if im.size != (448, 56) or not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
            issues.append(f"{hid}: bad size/alpha")
        if not hid.startswith("fungo_cab_"):
            px = im.load()
            for y in range(56):
                for x in range(448):
                    r, g, b, a = px[x, y]
                    if a > 0 and not (r == g == b):
                        issues.append(f"{hid}: non-gray ({r},{g},{b}) at ({x},{y})")
                        break
                else:
                    continue
                break
        seen.add(im.tobytes())
    if len(seen) != len(ce.NEW_HAIRS):
        issues.append(f"Duplicate revisited hairs ({len(seen)}/{len(ce.NEW_HAIRS)})")

    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"passed": False, "checks": checks + 1, "issues": ["aseprite-mcp or uv.exe not found"]}

    probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from aseprite_mcp.tools import hair

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        ok_c = 0
        for sid in ("cab_tranca_coroa", "cab_valquiria", "cab_cacheados_volumosos"):
            r = json.loads(await hair.generate_complex_hair(str(p / f"{sid}.png"), style_id=sid, overwrite=True))
            if r["valid"] and r["hair_score"] >= 65.0:
                ok_c += 1
        bad = Image.new("RGBA", (448, 56), (0, 0, 0, 0))
        d = ImageDraw.Draw(bad)
        for i in range(8):
            ox = i * 56
            rx = 10 if i in (0, 4) else 8
            d.ellipse([ox + 28 - rx, 12, ox + 28 + rx, 32], fill=(128, 128, 128, 255), outline=(30, 30, 30, 255))
            bad.putpixel((ox + 10, 10), (140, 140, 140, 255))
        bp = p / "bad.png"; bad.save(bp)
        fa = json.loads(await hair.audit_hair_strip(str(bp)))
        enh = json.loads(await hair.enhance_hair_strands(str(bp), str(p / "enh.png"), overwrite=True))
        print(json.dumps({
            "complex_ok": ok_c,
            "fault_caught": (not fa["valid"]) and "flat_helmet_blob" in fa["weirdness_flags"] and "detached_floating_specks" in fa["weirdness_flags"],
            "enhanced": enh["after_score"] > enh["before_score"] and enh["after_metrics"]["detached_specks"] == 0,
            "before": enh["before_score"],
            "after": enh["after_score"],
        }))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=90)
    checks += 5
    mcp_summary: dict = {}
    if proc.returncode == 0 and proc.stdout.strip():
        mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
        ok = mcp_summary.get("complex_ok") == 3 and bool(mcp_summary.get("fault_caught")) and bool(mcp_summary.get("enhanced"))
        if not ok:
            issues.append(f"hair.py MCP probe failed: {mcp_summary}")
    else:
        issues.append(f"hair.py probe crashed: {proc.stderr[-300:]}")
    return {"passed": len(issues) == 0, "checks": checks, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_cavalry_mounts_stables_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 16: Fuzz aseprite-mcp cavalry.py (3 mount types, multi-species pelvis fit, 5 stable props & fault injection)."""
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"passed": False, "checks": 1, "issues": ["aseprite-mcp or uv.exe not found"]}

    probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import cavalry

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        m_ok = 0
        for mt in ("warhorse", "mountain_pony", "strider_avian"):
            r = json.loads(await cavalry.generate_mount_rig_sheet(str(p / f"{mt}.png"), mount_type=mt, gait="gallop", frames=4, directions=8, overwrite=True))
            miou = r["audit"]["metrics"].get("mirror_iou", {})
            if r["ok"] and r["audit"]["valid"] and r["audit"]["metrics"].get("diag_se_ne_delta", 0) >= 0.10 and all(v >= 0.90 for v in miou.values()):
                m_ok += 1
        drops = {}
        r_ok = 0
        for sp, mt in (("elfo", "strider_avian"), ("dwarf_heroic_m", "mountain_pony"), ("halfling", "strider_avian")):
            r = json.loads(await cavalry.compose_mounted_rider(str(p / f"{sp}.png"), mount_type=mt, species=sp, frames=4, directions=8, overwrite=True))
            if r["ok"] and r["audit"]["valid"]:
                r_ok += 1
                drops[sp] = r["fit_report"]["stirrup_drop_px"]
        p_ok = 0
        for pt in cavalry.STABLE_PROPS:
            r = json.loads(await cavalry.generate_stable_prop(str(p / f"{pt}.png"), prop_type=pt, overwrite=True))
            if r["ok"] and r["unique_colors"] <= 32:
                p_ok += 1
        ase = p / "rider.aseprite"
        r_ase = json.loads(await cavalry.compose_mounted_rider(str(ase), mount_type="warhorse", species="humano", frames=2, overwrite=True))
        # Fault injection
        good = p / "warhorse.png"
        with Image.open(good) as raw:
            bad = raw.convert("RGBA")
        bad.putpixel((20, 20), (255, 0, 0, 128))
        bad.putpixel((0, 10), (255, 255, 255, 255))
        bad_p = p / "bad.png"; bad.save(bad_p)
        fa = json.loads(await cavalry.audit_mounted_sprite(str(bad_p), cell_width=112, cell_height=96, directions=8, frames=4))
        print(json.dumps({
            "mounts_ok": m_ok,
            "riders_ok": r_ok,
            "props_ok": p_ok,
            "stirrup_order_ok": drops.get("elfo", 0) > drops.get("halfling", 99) and drops.get("elfo", 0) > drops.get("dwarf_heroic_m", 99),
            "ase_ok": bool(r_ase["ok"]) and ase.is_file(),
            "fault_caught": (not fa["valid"]) and any("half_alpha" in x for x in fa["issues"]),
        }))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=120)
    issues: list[str] = []
    mcp_summary: dict = {}
    if proc.returncode == 0 and proc.stdout.strip():
        mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
        ok = (
            mcp_summary.get("mounts_ok") == 3
            and mcp_summary.get("riders_ok") == 3
            and mcp_summary.get("props_ok") == 5
            and bool(mcp_summary.get("stirrup_order_ok"))
            and bool(mcp_summary.get("ase_ok"))
            and bool(mcp_summary.get("fault_caught"))
        )
        if not ok:
            issues.append(f"cavalry.py MCP probe failed: {mcp_summary}")
    else:
        issues.append(f"cavalry.py probe crashed: {proc.stderr[-300:]}")
    return {"passed": len(issues) == 0, "checks": 14, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_weather_particles_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 17: Fuzz aseprite-mcp weather.py (10 particles, 4 lightning variants, 5 tileable overlays, fault injection & live assets/weather)."""
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"passed": False, "checks": 1, "issues": ["aseprite-mcp or uv.exe not found"]}

    issues: list[str] = []
    checks = 0
    probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import weather

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        pt_ok = 0
        for wt in weather.WEATHER_PARTICLE_TYPES:
            out = p / f"{wt}.png"
            r = json.loads(await weather.generate_weather_particle_strip(str(out), weather_type=wt, width=32, height=32, frames=6, overwrite=True))
            aud = json.loads(await weather.audit_weather_fx(str(out), expected_frames=6, cell_width=32, cell_height=32, max_colors=16))
            if r["ok"] and aud["valid"]:
                pt_ok += 1
        lt_ok = 0
        for var in weather.LIGHTNING_VARIANTS:
            w, h, n = (64, 48, 6) if var == "ground_scorch" else ((96, 64, 6) if var == "sheet_flash_arc" else (64, 128, 8))
            out = p / f"{var}.png"
            r = json.loads(await weather.generate_lightning_event(str(out), variant=var, width=w, height=h, frames=n, overwrite=True))
            aud = json.loads(await weather.audit_weather_fx(str(out), expected_frames=n, cell_width=w, cell_height=h, allow_top_entry=var in ("sky_strike", "fork_bolt"), max_colors=24))
            if r["ok"] and aud["valid"]:
                lt_ok += 1
        ov_ok = 0
        for ov in weather.WEATHER_OVERLAY_TYPES:
            out = p / f"{ov}.png"
            r = json.loads(await weather.generate_weather_tile_overlay(str(out), weather_type=ov, width=64, height=64, frames=6, overwrite=True))
            aud = json.loads(await weather.audit_weather_fx(str(out), expected_frames=6, cell_width=64, cell_height=64, check_tileable=True, check_loop=True, max_colors=16))
            if r["ok"] and aud["valid"]:
                ov_ok += 1
        ase = p / "wx.aseprite"
        ra = json.loads(await weather.generate_lightning_event(str(ase), variant="sky_strike", frames=4, overwrite=True))
        # Fault injection: half-alpha + edge bleed + vanished last frame
        good = p / "snow_flake.png"
        with Image.open(good) as raw:
            bad = raw.convert("RGBA")
        bad.putpixel((8, 8), (220, 240, 255, 128))
        bad.putpixel((0, 8), (255, 255, 255, 255))
        for y in range(32):
            for x in range(32 * 5, 32 * 6):
                bad.putpixel((x, y), (0, 0, 0, 0))
        bad_p = p / "bad.png"
        bad.save(bad_p)
        fa = json.loads(await weather.audit_weather_fx(str(bad_p), expected_frames=6, cell_width=32, cell_height=32, check_loop=True))
        print(json.dumps({
            "particles_ok": pt_ok,
            "lightning_ok": lt_ok,
            "overlays_ok": ov_ok,
            "ase_ok": bool(ra["ok"]) and ase.is_file(),
            "fault_caught": (not fa["valid"]) and fa["half_alpha_pixels"] >= 1 and 1 in fa["edge_bleed_frames"] and any("Loop discontinuity" in x for x in fa["issues"]),
        }))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=120)
    checks += 21
    mcp_summary: dict = {}
    if proc.returncode == 0 and proc.stdout.strip():
        mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
        ok = (
            mcp_summary.get("particles_ok") == 10
            and mcp_summary.get("lightning_ok") == 4
            and mcp_summary.get("overlays_ok") == 5
            and bool(mcp_summary.get("ase_ok"))
            and bool(mcp_summary.get("fault_caught"))
        )
        if not ok:
            issues.append(f"weather.py MCP probe failed: {mcp_summary}")
    else:
        issues.append(f"weather.py probe crashed: {proc.stderr[-300:]}")

    # Validate data/weather.json & live exported assets/weather/*.png
    from . import weather_engine as we
    pack_dir = root / "art_src/aseprite/weather_pack"
    if pack_dir.is_dir():
        j_issues = we.validate_weather_json(root, pack_dir)
        checks += 1
        issues.extend(j_issues)
    wx_dir = root / "assets/weather"
    if wx_dir.is_dir():
        from PIL import Image
        pngs = sorted(wx_dir.glob("*.png"))
        checks += max(1, len(pngs))
        if len(pngs) < 20:
            issues.append(f"Expected 20 exported assets in assets/weather/, found {len(pngs)}")
        for fp in pngs:
            with Image.open(fp) as raw:
                im = raw.convert("RGBA")
            if not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
                issues.append(f"assets/weather/{fp.name} contains semi-transparent pixels")
    return {"passed": len(issues) == 0, "checks": checks, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_environment_scenery_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 18: Fuzz aseprite-mcp environment.py (trees, crops, 15 produce icons, enterable mountains & live exports)."""
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"passed": False, "checks": 1, "issues": ["aseprite-mcp or uv.exe not found"]}

    issues: list[str] = []
    checks = 0
    probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import environment

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        t_ok = 0
        for tt in environment.TREE_TYPES:
            out = p / f"{tt}.png"
            r = json.loads(await environment.generate_tree_sprite(str(out), tree_type=tt, overwrite=True))
            aud = json.loads(await environment.audit_environment_asset(str(out), max_colors=36))
            if r["ok"] and aud["valid"]:
                t_ok += 1
        c_ok = 0
        for ct in environment.CROP_TYPES:
            out = p / f"{ct}.png"
            r = json.loads(await environment.generate_crop_sprite(str(out), crop_type=ct, stage="ripe", overwrite=True))
            aud = json.loads(await environment.audit_environment_asset(str(out), max_colors=36))
            if r["ok"] and aud["valid"]:
                c_ok += 1
        i_ok = 0
        for it in environment.PRODUCE_ITEMS:
            out = p / f"{it}.png"
            r = json.loads(await environment.generate_produce_icon(str(out), item_type=it, size=28, overwrite=True))
            aud = json.loads(await environment.audit_environment_asset(str(out), category="icon", max_colors=16))
            if r["ok"] and aud["valid"]:
                i_ok += 1
        m_ok = 0
        for mt in environment.MOUNTAIN_TYPES:
            w, h = (128, 96) if mt == "cliff_outcrop" else (240, 196)
            out = p / f"{mt}.png"
            r = json.loads(await environment.generate_mountain_structure(str(out), mountain_type=mt, width=w, height=h, overwrite=True))
            ent = mt in ("cavern_mountain", "mine_mountain", "taltaria_cavern")
            aud = json.loads(await environment.audit_environment_asset(str(out), max_colors=36, check_portal_opening=ent, collision_boxes=r.get("boxes") if ent else None))
            if r["ok"] and aud["valid"]:
                m_ok += 1
        ase = p / "cav.aseprite"
        ra = json.loads(await environment.generate_mountain_structure(str(ase), mountain_type="cavern_mountain", overwrite=True))
        # Fault injection: orphan + cyan + half-alpha + blocked corridor
        with Image.open(p / "cavern_mountain.png") as raw:
            bad = raw.convert("RGBA")
        bad.putpixel((1, 1), (200, 200, 200, 255))
        bad.putpixel((120, 40), (10, 220, 220, 255))
        bad.putpixel((122, 40), (200, 200, 200, 128))
        bad_p = p / "bad.png"
        bad.save(bad_p)
        fa = json.loads(await environment.audit_environment_asset(str(bad_p), check_portal_opening=True, collision_boxes=[[-20, -40, 40, 40]]))
        print(json.dumps({
            "trees_ok": t_ok,
            "crops_ok": c_ok,
            "icons_ok": i_ok,
            "mountains_ok": m_ok,
            "ase_ok": bool(ra["ok"]) and ase.is_file(),
            "fault_caught": (not fa["valid"]) and fa["orphan_pixels"] >= 1 and fa["cyan_pixels"] >= 1 and fa["half_alpha_pixels"] >= 1 and fa["corridor_clear"] is False,
        }))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=180)
    checks += 37
    mcp_summary: dict = {}
    if proc.returncode == 0 and proc.stdout.strip():
        mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
        ok = (
            mcp_summary.get("trees_ok") == 7
            and mcp_summary.get("crops_ok") == 8
            and mcp_summary.get("icons_ok") == 15
            and mcp_summary.get("mountains_ok") == 5
            and bool(mcp_summary.get("ase_ok"))
            and bool(mcp_summary.get("fault_caught"))
        )
        if not ok:
            issues.append(f"environment.py MCP probe failed: {mcp_summary}")
    else:
        issues.append(f"environment.py probe crashed: {proc.stderr[-300:]}")

    from . import environment_engine as ee
    pack_dir = root / "art_src/aseprite/environment_pack"
    if pack_dir.is_dir():
        j_issues = ee.validate_environment_json(root, pack_dir)
        checks += 1
        issues.extend(j_issues)
        from PIL import Image
        for spec in ee.TREE_SPECS + ee.CROP_SPECS + ee.MOUNTAIN_SPECS:
            stem = spec[0]
            fp = root / "assets/objects" / f"{stem}.png"
            checks += 1
            if not fp.is_file():
                issues.append(f"Missing exported assets/objects/{stem}.png")
            else:
                with Image.open(fp) as raw:
                    im = raw.convert("RGBA")
                if not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
                    issues.append(f"assets/objects/{stem}.png has semi-transparent pixels")
        for stem, _it in ee.PRODUCE_SPECS:
            fp = root / "assets/icons/food" / f"{stem}.png"
            checks += 1
            if not fp.is_file():
                issues.append(f"Missing exported assets/icons/food/{stem}.png")
            else:
                with Image.open(fp) as raw:
                    im = raw.convert("RGBA")
                if im.size != (28, 28):
                    issues.append(f"assets/icons/food/{stem}.png size {im.size} != (28, 28)")
    return {"passed": len(issues) == 0, "checks": checks, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_nitpick_feedback_loop_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 19: Fuzz detail.nitpick_refine_loop (palette clamp, sel-out lift, orphans, cyan) & 4 hero landmarks."""
    if not (MCP_DIR.is_dir() and UV_EXE.is_file()):
        return {"passed": False, "checks": 1, "issues": ["aseprite-mcp or uv.exe not found"]}

    issues: list[str] = []
    checks = 0
    probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import detail, environment

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        # Bloated >90 color sprite + pure black outline + orphan + stray cyan + half-alpha
        src = p / "bloated.png"
        im = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
        for y in range(10, 38):
            for x in range(12, 36):
                if x in (12, 35) or y in (10, 37):
                    im.putpixel((x, y), (0, 0, 0, 255))
                else:
                    im.putpixel((x, y), (100 + (x % 12) * 8, 80 + (y % 12) * 6, 70 + ((x + y) % 5) * 4, 255))
        im.putpixel((2, 2), (200, 200, 200, 255))
        im.putpixel((20, 20), (10, 220, 220, 255))
        im.putpixel((22, 22), (180, 120, 90, 128))
        im.save(src)
        npk = json.loads(await detail.nitpick_refine_loop(str(src), str(p / "out.png"), max_colors=32, allow_cyan=False, overwrite=True))
        lm_ok = 0
        for lm in environment.LANDMARK_TYPES:
            out = p / f"{lm}.png"
            r = json.loads(await environment.generate_landmark_structure(str(out), landmark_type=lm, overwrite=True))
            is_p = lm == "ruin_mountain_portal"
            aud = json.loads(await environment.audit_environment_asset(str(out), max_colors=36, check_portal_opening=is_p, collision_boxes=r.get("boxes") if is_p else None))
            if r["ok"] and aud["valid"]:
                lm_ok += 1
        print(json.dumps({
            "npk_valid": bool(npk["valid"]),
            "clamped": npk["before_colors"] > 90 and npk["after_colors"] <= 32,
            "score_up": npk["after_score"] > npk["before_score"],
            "clean": npk["silhouette_orphans"] == 0 and npk["cyan_pixels"] == 0,
            "landmarks_ok": lm_ok,
        }))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=180)
    checks += 8
    mcp_summary: dict = {}
    if proc.returncode == 0 and proc.stdout.strip():
        mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
        ok = (
            bool(mcp_summary.get("npk_valid"))
            and bool(mcp_summary.get("clamped"))
            and bool(mcp_summary.get("score_up"))
            and bool(mcp_summary.get("clean"))
            and mcp_summary.get("landmarks_ok") == 4
        )
        if not ok:
            issues.append(f"nitpick feedback probe failed: {mcp_summary}")
    else:
        issues.append(f"nitpick feedback probe crashed: {proc.stderr[-300:]}")

    from . import nitpick_refinement_engine as nre
    for stem, *_ in nre.LANDMARK_SPECS:
        fp = root / "assets/objects" / f"{stem}.png"
        checks += 1
        if fp.is_file():
            from PIL import Image
            with Image.open(fp) as raw:
                im = raw.convert("RGBA")
            if not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
                issues.append(f"assets/objects/{stem}.png has semi-transparent pixels")
        elif (root / "art_src/aseprite/nitpick_pack").is_dir():
            issues.append(f"Missing exported landmark assets/objects/{stem}.png")
    return {"passed": len(issues) == 0, "checks": checks, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_cutscene_pose_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 20: Narrative pose silhouette QA, 180-deg sequence continuity, fault injection, and live cine/script audit."""
    from . import cutscene_pose_engine as cpe

    issues: list[str] = []
    checks = 0
    _ = rng

    # 1. Audit live Alikhann scripts in data/cutscenes.json (read-only)
    if (root / "data/cutscenes.json").is_file():
        sq = cpe.audit_cutscene_scripts(root)
        checks += sq.get("total", 0)
        if sq.get("issues"):
            issues.extend([f"script:{x}" for x in sq["issues"]])

    # 2. Verify generated pose packs if present
    poses_dir = root / "art_src/aseprite/cutscene_poses"
    if poses_dir.is_dir():
        from PIL import Image
        for stem, *_ in cpe.POSE_PACK_SPECS:
            png = poses_dir / f"{stem}.png"
            ase = poses_dir / f"{stem}.aseprite"
            checks += 2
            if not png.is_file() or not ase.is_file():
                issues.append(f"Missing cutscene pose asset: {stem}")
                continue
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            if im.size != (320, 640) or not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
                issues.append(f"Invalid pose strip size/alpha: {stem}")

    # 3. MCP cutscene & pose fault-injection probe
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import cutscene

async def main():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        p_ok = p / "pose_ok.png"
        await cutscene.generate_cutscene_pose_sprite(str(p_ok), pose="lantern_raise", species="amurrun", directions=8, frames=2, overwrite=True)
        aud_ok = json.loads(await cutscene.audit_pose_silhouette(str(p_ok)))
        bad_im = Image.open(p_ok).convert("RGBA")
        bad_im.putpixel((0, 0), (200, 100, 80, 255))
        bad_im.putpixel((30, 30), (160, 160, 160, 128))
        p_bad = p / "pose_bad.png"; bad_im.save(p_bad)
        aud_bad = json.loads(await cutscene.audit_pose_silhouette(str(p_bad)))

        s1 = p / "s1.png"
        r1 = json.loads(await cutscene.compose_cutscene_shot(str(s1), {
            "id": "s1", "backdrop": "trove_gate", "camera": "static",
            "actors": [
                {"id": "a", "species": "human", "pose": "inspect_letter", "dir": "E", "x": 112, "y": 134},
                {"id": "b", "species": "dwarf", "pose": "lantern_raise", "dir": "W", "x": 208, "y": 134},
            ],
        }, frames=4, overwrite=True))
        s1_aud = json.loads(await cutscene.audit_cutscene_qa(str(s1), metadata_json=json.dumps(r1["shot_meta"]), frame_count=4, max_colors=64))
        bad_m = json.loads(json.dumps(r1["shot_meta"]))
        bad_m["actors"][0]["head_bbox"] = [100, 145, 116, 165]
        bad_m["actors"][0]["facing_x"] = -1.0
        s1_bad = json.loads(await cutscene.audit_cutscene_qa(str(s1), metadata_json=json.dumps(bad_m), frame_count=4, max_colors=64))

        s2_flip = p / "s2_flip.png"
        r2_flip = json.loads(await cutscene.compose_cutscene_shot(str(s2_flip), {
            "id": "s2_flip", "backdrop": "mist_road", "camera": "static",
            "actors": [
                {"id": "b", "species": "dwarf", "pose": "lantern_raise", "dir": "E", "x": 112, "y": 132},
                {"id": "a", "species": "human", "pose": "oath_salute", "dir": "W", "x": 208, "y": 132},
            ],
        }, frames=4, overwrite=True))
        seq_bad = json.loads(await cutscene.audit_cutscene_sequence([str(s1), str(s2_flip)], shot_metas=[r1["shot_meta"], r2_flip["shot_meta"]], max_colors=64))
        print(json.dumps({
            "pose_ok": bool(aud_ok["valid"]),
            "pose_fault_caught": (not aud_bad["valid"]) and any("half_alpha" in x for x in aud_bad["issues"]) and any("edge_bleed" in x for x in aud_bad["issues"]),
            "shot_ok": bool(s1_aud["valid"]),
            "sub_eyeline_caught": (not s1_bad["valid"]) and any("subtitle_occludes_actor" in x for x in s1_bad["issues"]) and any("broken_eyeline" in x for x in s1_bad["issues"]),
            "rule180_caught": any("180_rule_violation" in x for x in seq_bad["sequence_issues"]),
        }))

asyncio.run(main())
"""
        proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=180)
        checks += 5
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            if not all(bool(mcp_summary.get(k)) for k in ("pose_ok", "pose_fault_caught", "shot_ok", "sub_eyeline_caught", "rule180_caught")):
                issues.append(f"cutscene pose QA probe failed: {mcp_summary}")
        else:
            issues.append(f"cutscene pose QA probe crashed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {"passed": len(issues) == 0, "checks": checks, "mcp_summary": mcp_summary, "issues": issues}


def _monkey_dragon_great_beast_qa(root: Path, rng: random.Random) -> dict:
    """Monkey 21: Dragon & Great Beast 160x160 (~128px) taxonomy, 8-dir packs, open references & fault injection."""
    from . import dragon_engine as de

    issues: list[str] = []
    checks = 0
    _ = rng

    # 1. Open-license dragon/anatomy reference catalog check
    refs = de._audit_reference_library(root)
    if refs["present"]:
        checks += 3
        if refs["total_dragon_refs"] < 24:
            issues.append(f"Too few dragon references: {refs['total_dragon_refs']}<24")

    # 2. Validate generated 8 archetype packs if present
    arch_dir = root / "art_src/aseprite/dragon_pack/archetypes"
    if arch_dir.is_dir():
        from PIL import Image
        for stem, *_ in de.ARCHETYPE_PACK_SPECS:
            png = arch_dir / f"{stem}.png"
            ase = arch_dir / f"{stem}.aseprite"
            checks += 2
            if not png.is_file() or not ase.is_file():
                issues.append(f"Missing dragon pack asset: {stem}")
                continue
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            if im.size != (160 * 4, 160 * 8) or not all(a in (0, 255) for a in im.getchannel("A").tobytes()):
                issues.append(f"Invalid dragon sheet size/alpha: {stem}")

    # 3. MCP taxonomy + 8-dir generation + fault-injection probe
    mcp_summary: dict = {}
    if MCP_DIR.is_dir() and UV_EXE.is_file():
        probe = """
import asyncio, json, tempfile
from pathlib import Path
from PIL import Image
from aseprite_mcp.tools import dragon

async def main():
    cat = json.loads(await dragon.list_dragon_catalog())
    tax_ok = (
        len(cat["archetypes"]) == 8
        and cat["archetypes"]["western_dragon"]["legs"] == 4
        and cat["archetypes"]["wyvern"]["legs"] == 2
        and cat["archetypes"]["long_chinese"]["claws"] == 5
        and cat["archetypes"]["ryu_japanese"]["claws"] == 3
        and cat["archetypes"]["yong_korean"]["claws"] == 4
    )
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        ok_n = 0
        for arch in ("western_dragon", "wyvern", "long_chinese"):
            out = p / f"{arch}.png"
            res = json.loads(await dragon.generate_dragon_sprite(str(out), archetype=arch, animation="idle", frames=2, directions=8, overwrite=True))
            aud = json.loads(await dragon.audit_dragon_sprite(str(out), archetype=arch, metadata_json=json.dumps(res)))
            if aud["valid"] and aud["dragon_score"] >= 90.0:
                ok_n += 1
        # Fault injection: half-alpha + edge bleed + taxonomy violation
        src = p / "wyvern.png"
        bad = Image.open(src).convert("RGBA")
        bad.putpixel((0, 0), (220, 80, 40, 255))
        bad.putpixel((80, 80), (140, 140, 140, 128))
        bp = p / "bad.png"; bad.save(bp)
        fb = json.loads(await dragon.audit_dragon_sprite(str(bp), archetype="wyvern"))
        fa = json.loads(await dragon.audit_dragon_sprite(str(src), archetype="wyvern", metadata_json=json.dumps({"archetype": "wyvern", "legs": 4, "wings": 2, "claws": 3, "limbs": 6})))
        print(json.dumps({
            "tax_ok": tax_ok,
            "ok_n": ok_n,
            "fault_alpha_bleed": (not fb["valid"]) and any("half_alpha" in x for x in fb["issues"]) and any("edge_bleed" in x for x in fb["issues"]),
            "fault_anatomy": (not fa["valid"]) and any("anatomy_rule" in x for x in fa["issues"]),
        }))

asyncio.run(main())
"""
        proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", probe], capture_output=True, text=True, timeout=180)
        checks += 6
        if proc.returncode == 0 and proc.stdout.strip():
            mcp_summary = json.loads(proc.stdout.strip().splitlines()[-1])
            ok = (
                bool(mcp_summary.get("tax_ok"))
                and mcp_summary.get("ok_n") == 3
                and bool(mcp_summary.get("fault_alpha_bleed"))
                and bool(mcp_summary.get("fault_anatomy"))
            )
            if not ok:
                issues.append(f"dragon QA probe failed: {mcp_summary}")
        else:
            issues.append(f"dragon QA probe crashed: {proc.stderr[-300:]}")
    else:
        issues.append("aseprite-mcp or uv.exe not found")

    return {"passed": len(issues) == 0, "checks": checks, "mcp_summary": mcp_summary, "issues": issues}


def run_chaos(root: Path, out_dir: Path | None = None, seed: int = 42, rounds: int = 120) -> dict:
    rng = random.Random(seed)
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)

    m1 = _monkey_rig_morphology(root, rng, rounds)
    m2 = _monkey_equipment_composition(root, rng, rounds)
    m3 = _monkey_skin_contrast(root)
    m4 = _monkey_reference_pipeline(root, rng)
    m5 = _monkey_aseprite_engine(root, rng)
    m6 = _monkey_vfx_particles(root, rng)
    m7 = _monkey_fencing_qa(root, rng)
    m8 = _monkey_animatic_engine(root, rng)
    m9 = _monkey_combat_physics(root, rng)
    m10 = _monkey_customization_qa(root, rng)
    m11 = _monkey_chaos_arena(root, rng)
    m12 = _monkey_dwarf_craft_qa(root, rng)
    m13 = _monkey_pixel_craft_detail(root, rng)
    m14 = _monkey_blood_bleed_poison_qa(root, rng)
    m15 = _monkey_hair_qa_strands(root, rng)
    m16 = _monkey_cavalry_mounts_stables_qa(root, rng)
    m17 = _monkey_weather_particles_qa(root, rng)
    m18 = _monkey_environment_scenery_qa(root, rng)
    m19 = _monkey_nitpick_feedback_loop_qa(root, rng)
    m20 = _monkey_cutscene_pose_qa(root, rng)
    m21 = _monkey_dragon_great_beast_qa(root, rng)

    comp_samples = m2.pop("_samples", [])
    ref_studies = m4.pop("_studies", [])
    sheet_path, html_path = _render_chaos_sheet(root, out, comp_samples, ref_studies)

    monkeys = {
        "rig_morphology": m1,
        "equipment_composition": m2,
        "skin_contrast": m3,
        "reference_pipeline": m4,
        "aseprite_engine": m5,
        "vfx_particles": m6,
        "fencing_qa": m7,
        "animatic_engine": m8,
        "combat_physics": m9,
        "customization_qa": m10,
        "chaos_arena_lighting": m11,
        "dwarf_craft_qa": m12,
        "pixel_craft_detail": m13,
        "blood_bleed_poison_qa": m14,
        "hair_qa_strands": m15,
        "cavalry_mounts_stables_qa": m16,
        "weather_particles_qa": m17,
        "environment_scenery_qa": m18,
        "nitpick_feedback_loop_qa": m19,
        "cutscene_pose_qa": m20,
        "dragon_great_beast_qa": m21,
    }
    all_passed = all(m["passed"] for m in monkeys.values())
    json_path = out / "chaos_report.json"
    md_path = out / "chaos_report.md"

    def _rel(path: Path) -> str:
        try:
            return str(path.resolve().relative_to(root.resolve())).replace("\\", "/")
        except ValueError:
            return str(path)

    report = {
        "seed": seed,
        "rounds": rounds,
        "status": "PASS" if all_passed else "ISSUES_FOUND",
        "monkeys": monkeys,
        "outputs": {
            "json": _rel(json_path),
            "md": _rel(md_path),
            "sheet": _rel(sheet_path),
            "lab_html": _rel(html_path),
        },
    }
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Alikhann — Relatório dos Macaquinhos do Caos",
        "",
        f"- **Seed:** `{seed}` | **Rounds:** `{rounds}` | **Status:** **`{report['status']}`**",
        "",
        "| Macaquinho | Estado | Checagens | Problemas |",
        "|---|---|---|---|",
    ]
    for k, v in monkeys.items():
        lines.append(f"| `{k}` | {'PASS' if v['passed'] else 'WARN'} | {v['checks']} | {len(v['issues'])} |")
    lines.append("")
    for k, v in monkeys.items():
        if v["issues"]:
            lines.append(f"## Achados — `{k}`")
            for iss in v["issues"]:
                lines.append(f"- {iss}")
            lines.append("")
    if m3.get("rim_separation_notes"):
        lines.append("## Notas de Contraste de Pele (Escala Monk MST-01..10)")
        for rid, floors in m3["rim_separation_notes"].items():
            lines.append(f"- `{rid}`: considerar gola clara ou rim highlight em {', '.join(floors)}")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report
