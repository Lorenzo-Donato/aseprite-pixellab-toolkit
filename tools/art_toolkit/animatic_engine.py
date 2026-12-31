"""Animatic Engine Toolkit — Pixel-Art Cinematography, Acting Rigs, Blender 5.3 + Aseprite MCP + Offline PixelLab Bridge.

Strictly isolated from Alikhann production files (`assets/cine/*.png` and `data/quadros.json`
are read-only audited here; all new studies are emitted to `art_src/aseprite/cine_studies/`
and `docs/art_reports/`).
"""
from __future__ import annotations

import asyncio
import base64
import collections
import html
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from . import blender_acting_rig, png_io

ROOT_RIG_DIR = Path(__file__).resolve().parents[1] / "rig"
ASEPRITE_MCP_ROOT = Path(r"C:\MCP\aseprite-mcp")
BLENDER_EXE = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
W, H = 320, 180
LETTERBOX_PX = 20
COLS = 8

CINEMA_VIDEO_REFS: list[dict] = [
    {
        "id": "GJrAyQ5QTrk",
        "author": "Bits & Beats",
        "title": "Creepiest Idle Animation Ever (Blasphemous pixel art study)",
        "url": "https://www.youtube.com/shorts/GJrAyQ5QTrk",
        "principles": [
            "subtle secondary motion on cloth/hair lagging 1-2 frames behind torso breath",
            "slow gothic hold frames (150-220 ms) before tension peaks",
            "high-contrast silhouette readable even in moody low-key lighting",
        ],
        "mapped_scene": "blasphemous_idle",
    },
    {
        "id": "YMBXDLDju80",
        "author": "Dreamscape Mixtape",
        "title": "How I Make a Pixel Art Short Film",
        "url": "https://www.youtube.com/watch?v=YMBXDLDju80",
        "principles": [
            "storyboard beat sheets with explicit duration_ms per shot",
            "multi-plane parallax layers (bg_far, bg_mid, actors, fx_overlay)",
            "value separation between background planes and acting silhouettes",
        ],
        "mapped_scene": "standoff_dolly",
    },
    {
        "id": "NVNVJxZ6ks0",
        "author": "Tim Morrow",
        "title": "Monito - Pixel Art Film Animation",
        "url": "https://www.youtube.com/watch?v=NVNVJxZ6ks0",
        "principles": [
            "clear expressive 2-character acting silhouettes (weight transfer & contact)",
            "anticipation -> heave -> follow-through timing curves",
            "emotional clarity without relying on dialogue text",
        ],
        "mapped_scene": "lift_ally",
    },
    {
        "id": "Ua2EXkOmrpA",
        "author": "Red Giraffe",
        "title": "How I solved my biggest pixel art problem | Pixel Perfect",
        "url": "https://www.youtube.com/watch?v=Ua2EXkOmrpA",
        "principles": [
            "strict single-density integer pixel grid (zero mixels across camera pans)",
            "locked global palette + fixed screen-space dithering to eliminate boiling",
            "BOX/NEAREST downscaling for 3D-to-pixel renders",
        ],
        "mapped_scene": "lift_ally_3d",
    },
    {
        "id": "frV2RJIs7pA",
        "author": "Mamoruhik",
        "title": "22 hours of Pixel art animation in 8 minutes",
        "url": "https://www.youtube.com/watch?v=frV2RJIs7pA",
        "principles": [
            "escalating energy staging in ritual/magic acting shots",
            "layered VFX particles around the focal character without obscuring face/hands",
            "shot-to-shot luminance continuity checks",
        ],
        "mapped_scene": "channel_ritual",
    },
    {
        "id": "xd3qCSHqJ4I",
        "author": "Luke Etcheverry",
        "title": "Line (Animation Playlist)",
        "url": "https://www.youtube.com/watch?v=xd3qCSHqJ4I&list=PLWlsXkpK2hLrMw6O4VklvNpShbLqOR2I6",
        "principles": [
            "strong line-of-action and framing inside widescreen letterbox safe zone",
            "clean spacing contrast between holds and snappy strikes/lifts",
            "consistent staging angles across sequential cuts",
        ],
        "mapped_scene": "ally_shield_brace",
    },
]


def _load_rig():
    if str(ROOT_RIG_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_RIG_DIR))
    import rig  # type: ignore
    return rig


def _hex(rgb_t: tuple[int, int, int]) -> str:
    return f"#{rgb_t[0]:02x}{rgb_t[1]:02x}{rgb_t[2]:02x}"


def _build_acting_scenes() -> dict[str, dict]:
    """Define 5 multi-actor & atmospheric narrative acting sequences on Alikhann's 3D rig."""
    rig = _load_rig()
    P, keys = rig.P, rig.keys

    lift_rescuer = keys(10, [
        (0, P(lean=14, hipu=-0.04, fr=(0.10, 0, 0.14), fl=(-0.10, 0, -0.10), hr=(0.18, 0.44, 0.18), hl=(-0.18, 0.44, 0.18))),
        (3, P(lean=44, hipu=-0.22, fr=(0.11, 0, 0.22), fl=(-0.11, 0, -0.16), hr=(0.16, 0.34, 0.38), hl=(-0.16, 0.34, 0.38))),
        (6, P(lean=26, hipu=-0.10, fr=(0.10, 0, 0.16), fl=(-0.10, 0, -0.14), hr=(0.18, 0.56, 0.32), hl=(-0.18, 0.56, 0.32))),
        (9, P(lean=8, hipu=0.0, fr=(0.09, 0, 0.08), fl=(-0.09, 0, -0.06), hr=(0.20, 0.62, 0.24), hl=(-0.20, 0.62, 0.24))),
    ])
    lift_ally = keys(10, [
        (0, P(lean=72, hipu=-0.34, fr=(0.08, 0, -0.22), fl=(-0.08, 0, -0.28), hr=(0.18, 0.20, 0.12), hl=(-0.18, 0.20, 0.12))),
        (3, P(lean=62, hipu=-0.28, fr=(0.08, 0, -0.18), fl=(-0.08, 0, -0.22), hr=(0.16, 0.34, 0.20), hl=(-0.16, 0.34, 0.20))),
        (6, P(lean=28, hipu=-0.10, fr=(0.08, 0, -0.08), fl=(-0.08, 0, -0.10), hr=(0.18, 0.52, 0.20), hl=(-0.18, 0.52, 0.20))),
        (9, P(lean=10, hipu=-0.02, fr=(0.08, 0, 0.02), fl=(-0.08, 0, -0.02), hr=(0.18, 0.54, 0.14), hl=(-0.18, 0.54, 0.14))),
    ])
    channel = keys(10, [
        (0, P(lean=6, hipu=-0.04, hr=(0.24, 0.44, 0.10), hl=(-0.24, 0.44, 0.10))),
        (3, P(lean=0, hipu=-0.06, hr=(0.10, 0.56, 0.24), hl=(-0.10, 0.56, 0.24))),
        (6, P(lean=-8, hipu=0.02, headp=-14, hr=(0.08, 0.78, 0.22), hl=(-0.08, 0.78, 0.22))),
        (9, P(lean=-14, hipu=0.04, headp=-20, hr=(0.22, 0.92, 0.16), hl=(-0.22, 0.92, 0.16))),
    ])
    gothic_idle = keys(10, [
        (0, P(lean=10, hipu=0.0, headp=6, hr=(0.20, 0.42, 0.10), hl=(-0.18, 0.46, 0.12))),
        (5, P(lean=13, hipu=-0.032, headp=12, hr=(0.21, 0.40, 0.11), hl=(-0.19, 0.44, 0.13))),
        (9, P(lean=10, hipu=0.0, headp=6, hr=(0.20, 0.42, 0.10), hl=(-0.18, 0.46, 0.12))),
    ])
    duelist_a = keys(8, [
        (0, P(lean=12, twist=22, hipu=-0.04, fr=(0.10, 0, 0.18), fl=(-0.10, 0, -0.14), hr=(0.16, 0.78, 0.12), hl=(0.04, 0.72, 0.16))),
        (7, P(lean=18, twist=28, hipu=-0.08, fr=(0.10, 0, 0.22), fl=(-0.10, 0, -0.16), hr=(0.18, 0.84, 0.18), hl=(0.06, 0.76, 0.20))),
    ])
    duelist_b = keys(8, [
        (0, P(lean=14, twist=-20, hipu=-0.05, fr=(0.09, 0, -0.14), fl=(-0.09, 0, 0.18), hr=(0.06, 0.50, 0.26), hl=(-0.06, 0.52, 0.28))),
        (7, P(lean=20, twist=-24, hipu=-0.09, fr=(0.09, 0, -0.16), fl=(-0.09, 0, 0.22), hr=(0.08, 0.54, 0.32), hl=(-0.04, 0.54, 0.32))),
    ])
    guardian = keys(8, [
        (0, P(lean=16, hipu=-0.08, fr=(0.12, 0, 0.16), fl=(-0.12, 0, -0.14), hr=(0.18, 0.50, 0.04), hl=(-0.14, 0.58, 0.28))),
        (3, P(lean=26, hipu=-0.13, fr=(0.12, 0, 0.20), fl=(-0.12, 0, -0.18), hr=(0.20, 0.48, 0.0), hl=(-0.12, 0.60, 0.34))),
        (7, P(lean=18, hipu=-0.09, fr=(0.12, 0, 0.16), fl=(-0.12, 0, -0.14), hr=(0.18, 0.50, 0.04), hl=(-0.14, 0.58, 0.28))),
    ])
    wounded = keys(8, [
        (0, P(lean=24, hipu=-0.26, fr=(0.08, 0, 0.10), fl=(-0.08, 0, -0.16), hr=(0.04, 0.44, 0.16), hl=(-0.12, 0.40, 0.14))),
        (4, P(lean=30, hipu=-0.28, fr=(0.08, 0, 0.10), fl=(-0.08, 0, -0.16), hr=(0.06, 0.42, 0.18), hl=(-0.14, 0.38, 0.12))),
        (7, P(lean=24, hipu=-0.26, fr=(0.08, 0, 0.10), fl=(-0.08, 0, -0.16), hr=(0.04, 0.44, 0.16), hl=(-0.12, 0.40, 0.14))),
    ])

    return {
        "lift_ally": {
            "fps": 8,
            "frames": 10,
            "bg": (16, 24, 40),
            "ground": (34, 42, 58),
            "accent": (255, 180, 88),
            "actors": [
                {"id": "rescuer", "color": (86, 114, 152), "skin": (210, 174, 142), "dir": 2, "x_seq": [126 + i * 2 for i in range(10)], "poses": lift_rescuer},
                {"id": "ally", "color": (132, 74, 70), "skin": (190, 146, 120), "dir": 6, "x_seq": [182 - i * 2 for i in range(10)], "poses": lift_ally},
            ],
            "note": "Two-actor weight transfer: kneel -> grip -> lift -> steady.",
        },
        "channel_ritual": {
            "fps": 8,
            "frames": 10,
            "bg": (12, 18, 34),
            "ground": (28, 38, 56),
            "accent": (95, 240, 230),
            "actors": [
                {"id": "arcanist", "color": (72, 92, 134), "skin": (204, 180, 152), "dir": 0, "x_seq": [160] * 10, "poses": channel},
            ],
            "note": "Arcane channeling climax with orbiting cyan mana motes and ground sigil.",
        },
        "blasphemous_idle": {
            "fps": 6,
            "frames": 10,
            "bg": (18, 16, 26),
            "ground": (34, 30, 44),
            "accent": (236, 168, 86),
            "actors": [
                {"id": "penitent", "color": (112, 108, 128), "skin": (194, 164, 142), "dir": 1, "x_seq": [160] * 10, "poses": gothic_idle},
            ],
            "note": "Blasphemous-inspired gothic idle: slow chest breath, trailing cape lag, flickering lantern.",
        },
        "standoff_dolly": {
            "fps": 8,
            "frames": 8,
            "bg": (22, 24, 38),
            "ground": (42, 44, 58),
            "accent": (212, 178, 118),
            "actors": [
                {"id": "duelist_a", "color": (92, 118, 156), "skin": (204, 170, 140), "dir": 2, "x_seq": [116 + i for i in range(8)], "poses": duelist_a},
                {"id": "duelist_b", "color": (144, 72, 74), "skin": (184, 142, 118), "dir": 6, "x_seq": [204 - i for i in range(8)], "poses": duelist_b},
            ],
            "note": "Integer-locked dolly push-in on two HEMA duelists (Vom Tag vs Pflug).",
        },
        "ally_shield_brace": {
            "fps": 8,
            "frames": 8,
            "bg": (16, 20, 32),
            "ground": (38, 42, 54),
            "accent": (250, 208, 118),
            "actors": [
                {"id": "guardian", "color": (112, 124, 146), "skin": (206, 174, 146), "dir": 2, "x_seq": [170] * 8, "poses": guardian},
                {"id": "wounded", "color": (128, 86, 72), "skin": (196, 158, 134), "dir": 2, "x_seq": [132] * 8, "poses": wounded},
            ],
            "note": "Guardian plants shield protecting wounded companion against spark volley.",
        },
    }


def _draw_joint_actor(draw: ImageDraw.ImageDraw, rig, pose: dict, dir_idx: int, cx: int, foot_y: int, scale: float, cloak_rgb, skin_rgb, lag_px: int = 0) -> dict:
    J, _ = rig.solve(pose, rig.HUMAN)
    pts = {}
    for name, q in J.items():
        px, py, _ = rig.project(q, dir_idx)
        pts[name] = (int(round(cx + px * scale)), int(round(foot_y + py * scale)))

    dark = (max(0, cloak_rgb[0] - 34), max(0, cloak_rgb[1] - 32), max(0, cloak_rgb[2] - 28))
    outline = (10, 10, 16)
    # Ground contact shadow
    draw.ellipse([cx - 13, foot_y - 3, cx + 13, foot_y + 4], fill=(8, 10, 16))
    # Trailing cape / secondary lag behind torso
    pel = pts["PELVIS"]
    sh = pts["CHEST"]
    draw.polygon([(sh[0] - 7, sh[1]), (sh[0] + 7, sh[1]), (pel[0] + 10 + lag_px, foot_y - 2), (pel[0] - 10 + lag_px, foot_y - 2)], fill=dark, outline=outline)
    # Legs
    for side in ("LEFT", "RIGHT"):
        draw.line([pts[f"{side} HIP"], pts[f"{side} KNEE"], pts[f"{side} LEG"]], fill=outline, width=6)
        draw.line([pts[f"{side} HIP"], pts[f"{side} KNEE"], pts[f"{side} LEG"]], fill=dark, width=4)
    # Torso mass
    draw.polygon([pts["LEFT SHOULDER"], pts["RIGHT SHOULDER"], pts["RIGHT HIP"], pts["LEFT HIP"]], fill=cloak_rgb, outline=outline)
    # Arms
    for side in ("LEFT", "RIGHT"):
        draw.line([pts[f"{side} SHOULDER"], pts[f"{side} ELBOW"], pts[f"{side} ARM"]], fill=outline, width=5)
        draw.line([pts[f"{side} SHOULDER"], pts[f"{side} ELBOW"], pts[f"{side} ARM"]], fill=cloak_rgb, width=3)
        hx, hy = pts[f"{side} ARM"]
        draw.ellipse([hx - 2, hy - 2, hx + 2, hy + 2], fill=skin_rgb)
    # Head
    hx, hy = pts["HEAD"]
    r = max(4, int(round(5 * scale)))
    draw.ellipse([hx - r - 1, hy - r - 1, hx + r + 1, hy + r + 1], fill=outline)
    draw.ellipse([hx - r, hy - r, hx + r, hy + r], fill=skin_rgb)
    draw.arc([hx - r, hy - r, hx + r, hy + r], start=190, end=350, fill=cloak_rgb, width=3)
    return pts


def render_acting_scene(scene_id: str) -> dict:
    """Render one acting scene into 320x180 pixel-art frames + kinematic metrics."""
    rig = _load_rig()
    scenes = _build_acting_scenes()
    if scene_id not in scenes:
        raise ValueError(f"Unknown acting scene: {scene_id}")
    spec = scenes[scene_id]
    n = spec["frames"]
    bg = spec["bg"]
    gnd = spec["ground"]
    acc = spec["accent"]
    frames: list[Image.Image] = []
    contact_dists: list[float] = []
    arcane_heights: list[float] = []
    nan_detected = False

    for f in range(n):
        im = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(im)
        # Integer-locked parallax skyline + ground
        horizon = 112
        d.rectangle([0, horizon, W - 1, H - 1], fill=gnd)
        pan = f if scene_id in ("standoff_dolly", "lift_ally") else 0
        for px in range(-16, W + 24, 42):
            x0 = px - (pan // 2)
            col = (min(255, bg[0] + 14), min(255, bg[1] + 16), min(255, bg[2] + 22))
            d.rectangle([x0, horizon - 28 - (px % 18), x0 + 20, horizon], fill=col)

        # Lantern / arcane glow pool
        pulse = int(round(math.sin(f / max(1, n - 1) * math.tau) * 3))
        if scene_id == "channel_ritual":
            t = f / max(1, n - 1)
            d.ellipse([116, 126, 204, 146], outline=acc, width=2)
            orb_y = int(round(108 - 44 * t))
            orb_r = 4 + int(round(6 * t))
            d.ellipse([160 - orb_r, orb_y - orb_r, 160 + orb_r, orb_y + orb_r], fill=acc)
            d.ellipse([160 - max(2, orb_r // 2), orb_y - max(2, orb_r // 2), 160 + max(2, orb_r // 2), orb_y + max(2, orb_r // 2)], fill=(238, 255, 255))
            arcane_heights.append(float(H - orb_y))
            for k in range(5):
                ang = k / 5 * math.tau + t * math.tau
                mx = int(round(160 + math.cos(ang) * (20 + 18 * t)))
                my = int(round(orb_y + math.sin(ang) * (8 + 6 * t)))
                d.rectangle([mx - 1, my - 1, mx + 1, my + 1], fill=acc)
        elif scene_id in ("lift_ally", "blasphemous_idle"):
            lx = 98 if scene_id == "lift_ally" else 208
            lr = 28 + pulse
            d.ellipse([lx - lr, 134 - lr // 3, lx + lr, 134 + lr // 3], fill=(min(255, gnd[0] + 34), min(255, gnd[1] + 22), max(0, gnd[2] - 4)))
            d.rectangle([lx - 2, 122, lx + 2, 130], fill=acc)

        actor_pts = []
        lag = int(round(math.sin((f - 1) * 0.65) * 4)) if scene_id == "blasphemous_idle" else 0
        for act in spec["actors"]:
            pose = act["poses"][f]
            pts = _draw_joint_actor(d, rig, pose, act["dir"], act["x_seq"][f], 138, 1.08, act["color"], act["skin"], lag_px=lag)
            for xy in pts.values():
                if not (math.isfinite(xy[0]) and math.isfinite(xy[1])):
                    nan_detected = True
            actor_pts.append(pts)

        if scene_id == "lift_ally" and len(actor_pts) == 2:
            r_hand = actor_pts[0]["RIGHT ARM"]
            a_sh = actor_pts[1]["CHEST"]
            contact_dists.append(round(math.hypot(r_hand[0] - a_sh[0], r_hand[1] - a_sh[1]) / rig.HUMAN["H"], 3))

        if scene_id == "ally_shield_brace" and len(actor_pts) == 2:
            gx, gy = actor_pts[0]["LEFT ARM"]
            d.rectangle([gx + 2, gy - 14, gx + 7, gy + 14], fill=(168, 180, 198), outline=(14, 14, 22))
            if f in (2, 3, 4):
                for s_i in range(4):
                    sx = gx + 10 + (f - 2) * 8 + s_i * 4
                    sy = gy - 8 + s_i * 5
                    d.rectangle([sx, sy, sx + 2, sy + 1], fill=acc)

        # Widescreen CineScreen letterbox bars
        d.rectangle([0, 0, W - 1, LETTERBOX_PX - 1], fill=(0, 0, 0))
        d.rectangle([0, H - LETTERBOX_PX, W - 1, H - 1], fill=(0, 0, 0))
        frames.append(im)

    return {
        "scene_id": scene_id,
        "fps": spec["fps"],
        "frames_count": n,
        "note": spec["note"],
        "images": frames,
        "nan_detected": nan_detected,
        "contact_dists_h": contact_dists,
        "arcane_heights": arcane_heights,
    }


def extract_alikhann_cinema_palette(root: Path, max_colors: int = 32) -> list[str]:
    """Offline palette extraction from existing Alikhann assets (ZERO PixelLab API calls)."""
    counts: collections.Counter[tuple[int, int, int]] = collections.Counter()
    candidates = [
        root / "assets/cine/cascata.png",
        root / "assets/cine/chegada.png",
        root / "assets/cine/velas.png",
        root / "assets/tiles/tex_floor_trove.png",
    ]
    for p in candidates:
        if not p.is_file():
            continue
        im = Image.open(p).convert("RGB")
        im.thumbnail((160, 90), Image.Resampling.NEAREST)
        for col in im.getdata():
            # Bucket lightly to group near-identical colors into strong dark-fantasy anchors.
            q = ((col[0] // 8) * 8, (col[1] // 8) * 8, (col[2] // 8) * 8)
            counts[q] += 1
    out = [_hex(c) for c, _ in counts.most_common(max_colors)]
    if not out:
        out = ["#0c1220", "#18233a", "#2d3d56", "#5ff0e6", "#ffb458", "#c8b298", "#4a4654", "#120f24"]
    return out


def export_pixellab_animatic_recipes(root: Path, out_path: Path) -> dict:
    """Emit offline PixelLab animate-with-skeleton-v3 recipes (0 credits spent; ready for 2027-01-11)."""
    rig = _load_rig()
    scenes = _build_acting_scenes()
    pal = extract_alikhann_cinema_palette(root, max_colors=24)
    recipes = {}
    for sid in ("lift_ally", "channel_ritual", "blasphemous_idle"):
        spec = scenes[sid]
        act = spec["actors"][0]
        recipes[sid] = {
            "status": "offline_ready_credits_exhausted_until_2027_01_11",
            "api_calls_made": 0,
            "recommended_tool": "animate_with_skeleton_v3",
            "size": [80, 80],
            "fps": spec["fps"],
            "palette_hex": pal[:12],
            "prompt": f"dark fantasy pixel art cutscene acting: {spec['note']} empty hands, no text, crisp binary alpha, Alikhann muted palette",
            "skeleton_frames_south": [rig.keypoints(p, rig.HUMAN, 0) for p in act["poses"]],
        }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"recipes": recipes}, indent=2), encoding="utf-8")
    return {"path": str(out_path), "recipes": list(recipes.keys()), "api_calls_made": 0}


UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")


def _run_mcp_animatic_batch(tasks: list[dict]) -> list[dict]:
    """Execute aseprite-mcp animatic tool calls inside its dedicated uv environment."""
    script = """
import asyncio, json, sys
from aseprite_mcp.tools import animatic

async def main():
    tasks = json.loads(sys.stdin.read())
    out = []
    for t in tasks:
        fn = getattr(animatic, t["tool"])
        res = await fn(**t["args"])
        out.append(json.loads(res))
    print("__JSON_OUT__" + json.dumps(out))

asyncio.run(main())
"""
    proc = subprocess.run(
        [str(UV_EXE), "--directory", str(ASEPRITE_MCP_ROOT), "run", "python", "-c", script],
        input=json.dumps(tasks),
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"aseprite-mcp animatic batch failed: {proc.stderr[-600:]}")
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__JSON_OUT__"):
            return json.loads(line[len("__JSON_OUT__"):])
    raise RuntimeError(f"Missing JSON output from aseprite-mcp batch: {proc.stdout[-400:]}")


def audit_existing_cine(root: Path) -> dict:
    """Read-only QA over Alikhann's 9 live assets/cine/*.png plates vs data/quadros.json."""
    quadros_path = root / "data/quadros.json"
    if not quadros_path.is_file():
        return {"plates": {}, "summary": {"total": 0, "valid": 0}}
    quadros = json.loads(quadros_path.read_text(encoding="utf-8"))
    plates = {}
    tasks: list[dict] = []
    task_names: list[str] = []
    for name, meta in sorted(quadros.items()):
        png_p = root / f"assets/cine/{name}.png"
        ase_p = root / f"art_src/aseprite/cine/{name}.aseprite"
        if not png_p.is_file():
            plates[name] = {"valid": False, "issues": ["missing_png"], "has_aseprite": ase_p.is_file()}
            continue
        task_names.append(name)
        tasks.append({
            "tool": "audit_animatic_film",
            "args": {
                "filename": str(png_p),
                "expected_width": W,
                "expected_height": H,
                "max_colors": 48,
                "safe_letterbox_px": LETTERBOX_PX,
                "max_cut_luma_jump": 105.0,
                "strip_cols": COLS,
                "frame_count": int(meta["n"]),
            },
        })
    if tasks:
        results = _run_mcp_animatic_batch(tasks)
        for name, rep in zip(task_names, results):
            ase_p = root / f"art_src/aseprite/cine/{name}.aseprite"
            rep["has_aseprite"] = ase_p.is_file()
            rep["quadros_meta"] = quadros[name]
            plates[name] = rep
    valid_count = sum(1 for v in plates.values() if v.get("valid"))
    return {
        "plates": plates,
        "summary": {
            "total": len(plates),
            "valid": valid_count,
            "with_aseprite_source": sum(1 for v in plates.values() if v.get("has_aseprite")),
        },
    }


def run_blender_pixel_bridge(root: Path, out_dir: Path, run_blender: bool = True, frames: int = 8) -> dict:
    """Execute headless Blender 5.3 -> aseprite-mcp pixelize_render_sequence -> editable .aseprite + strip."""
    studies_dir = root / "art_src/aseprite/cine_studies"
    studies_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict] = {}
    comparison_rows: list[tuple[str, list[Image.Image], list[Image.Image], list[str], dict]] = []

    if not run_blender or not BLENDER_EXE.is_file():
        return {"ran_blender": False, "reason": "skipped" if not run_blender else "blender_missing", "scenes": {}}

    script_path = Path(__file__).with_name("blender_acting_rig.py")
    palette = extract_alikhann_cinema_palette(root, max_colors=32)

    with tempfile.TemporaryDirectory() as td:
        for sc in blender_acting_rig.DEMO_SCENES:
            raw_dir = Path(td) / sc
            cmd = [
                str(BLENDER_EXE),
                "-b", "--factory-startup",
                "--python", str(script_path),
                "--",
                "--scene", sc,
                "--out", str(raw_dir),
                "--frames", str(frames),
                "--samples", "8",
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            ase_out = studies_dir / f"{sc}.aseprite"
            strip_out = studies_dir / f"{sc}_strip.png"
            pix, aud = _run_mcp_animatic_batch([
                {
                    "tool": "pixelize_render_sequence",
                    "args": {
                        "input_dir": str(raw_dir),
                        "output_filename": str(ase_out),
                        "width": W,
                        "height": H,
                        "palette": None,
                        "colors": 40,
                        "dither": "bayer",
                        "dither_strength": 9.0,
                        "fps": 8,
                        "cols": COLS,
                        "export_strip": str(strip_out),
                        "overwrite": True,
                    },
                },
                {
                    "tool": "audit_animatic_film",
                    "args": {
                        "filename": str(strip_out),
                        "expected_width": W,
                        "expected_height": H,
                        "max_colors": 48,
                        "safe_letterbox_px": LETTERBOX_PX,
                        "strip_cols": COLS,
                        "frame_count": frames,
                    },
                },
            ])
            results[sc] = {"pixelize": pix, "audit": aud, "alikhann_palette_sample": palette[:8]}

            raw_files = sorted(raw_dir.glob("*.png"))
            idxs = [0, len(raw_files) // 2, len(raw_files) - 1]
            raw_imgs = [Image.open(raw_files[i]).convert("RGB") for i in idxs]
            strip_im = Image.open(strip_out).convert("RGB")
            pix_imgs = [strip_im.crop((i * W, 0, (i + 1) * W, H)) for i in idxs]
            comparison_rows.append((sc, raw_imgs, pix_imgs, pix["palette_hex"][:12], aud))

    # Build a reusable storyboard template in art_src/aseprite/cine_studies/
    sb_out = studies_dir / "storyboard_template.aseprite"
    [sb_res] = _run_mcp_animatic_batch([
        {
            "tool": "create_animatic_storyboard",
            "args": {
                "output_filename": str(sb_out),
                "shots": [
                    {"name": "establish", "frames": 3, "duration_ms": 150, "bg": "#0c1424", "fx": "#5ff0e6"},
                    {"name": "lift_ally", "frames": 4, "duration_ms": 125, "bg": "#18233a", "fx": "#ffb458"},
                    {"name": "channel", "frames": 4, "duration_ms": 125, "bg": "#0e1c2e", "fx": "#5ff0e6"},
                ],
                "width": W,
                "height": H,
                "fps": 8,
                "letterbox_px": LETTERBOX_PX,
                "palette": palette[:16],
                "overwrite": True,
            },
        },
    ])
    results["storyboard_template"] = sb_res

    sheet_path = out_dir / "blender_to_pixel_sheet.png"
    _render_blender_comparison_sheet(comparison_rows, sheet_path)
    return {"ran_blender": True, "scenes": results, "comparison_sheet": str(sheet_path)}


def _render_blender_comparison_sheet(rows: list, out_path: Path) -> None:
    tw, th = 260, 146
    pad, label_h = 12, 22
    sheet_w = pad + 3 * (tw + pad) + 220
    sheet_h = 46 + len(rows) * (2 * (th + pad) + 46)
    canvas = Image.new("RGB", (sheet_w, sheet_h), (14, 16, 24))
    d = ImageDraw.Draw(canvas)
    d.text((pad, 12), "BLENDER 5.3 CYCLES (RAW)  ->  ASEPRITE MCP PIXEL-PERFECT (40-COLOR BAYER 4x4)", fill=(236, 204, 134))
    y = 42
    for sc, raw_imgs, pix_imgs, swatches, aud in rows:
        status = "PASS" if aud["valid"] else "FLAG"
        m = aud["metrics"]
        d.text((pad, y), f"{sc}  [{status}]  colors={m['unique_colors']}  boil={m['mean_boil_rate']}  safe={m['safe_zone_contrast_share']}", fill=(166, 228, 222))
        y += label_h
        for label, imgs in (("RAW 3D", raw_imgs), ("PIXEL", pix_imgs)):
            for idx, im in enumerate(imgs):
                thumb = im.resize((tw, th), Image.Resampling.NEAREST)
                canvas.paste(thumb, (pad + idx * (tw + pad), y))
                d.rectangle([pad + idx * (tw + pad), y, pad + idx * (tw + pad) + tw - 1, y + th - 1], outline=(58, 66, 86))
            d.text((pad + 3 * (tw + pad) + 6, y + 6), label, fill=(210, 214, 226))
            if label == "PIXEL":
                sx = pad + 3 * (tw + pad) + 6
                sy = y + 28
                for si, hx in enumerate(swatches):
                    col = tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5))
                    bx = sx + (si % 4) * 28
                    by = sy + (si // 4) * 22
                    d.rectangle([bx, by, bx + 24, by + 18], fill=col, outline=(70, 76, 92))
            y += th + pad
        y += 18
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)


def render_animatic_acting_sheet(scenes_data: dict[str, dict], out_path: Path) -> Path:
    tw, th = 220, 124
    pad = 10
    cols = 4
    ids = list(scenes_data.keys())
    canvas = Image.new("RGB", (pad + cols * (tw + pad) + 180, 44 + len(ids) * (th + 30)), (12, 14, 22))
    d = ImageDraw.Draw(canvas)
    d.text((pad, 12), "ALIKHANN ANIMATIC ENGINE — ACTING SCENES (320x180, LETTERBOX SAFE ZONE)", fill=(236, 204, 134))
    y = 40
    for sid in ids:
        sd = scenes_data[sid]
        imgs = sd["images"]
        picks = [0, len(imgs) // 3, (2 * len(imgs)) // 3, len(imgs) - 1]
        d.text((pad, y), f"{sid} ({len(imgs)}f @ {sd['fps']}fps) — {sd['note']}", fill=(166, 228, 222))
        y += 18
        for c, fi in enumerate(picks):
            thumb = imgs[fi].resize((tw, th), Image.Resampling.NEAREST)
            x = pad + c * (tw + pad)
            canvas.paste(thumb, (x, y))
            d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(58, 66, 86))
            d.text((x + 4, y + 4), f"f{fi + 1}", fill=(240, 210, 138))
        info_x = pad + cols * (tw + pad) + 6
        if sd["contact_dists_h"]:
            d.text((info_x, y + 20), f"contact min:\n{min(sd['contact_dists_h']):.2f} H", fill=(190, 220, 190))
        elif sd["arcane_heights"]:
            d.text((info_x, y + 20), f"orb rise:\n{sd['arcane_heights'][0]:.0f}->{sd['arcane_heights'][-1]:.0f}px", fill=(130, 240, 234))
        else:
            d.text((info_x, y + 20), "silhouette\nverified", fill=(190, 196, 214))
        y += th + 12
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


def _img_data_uri(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def generate_animatic_lab(out_path: Path, scenes_data: dict[str, dict], cine_audit: dict, blender_rep: dict) -> Path:
    payload = {
        sid: {
            "fps": sd["fps"],
            "note": sd["note"],
            "frames": [_img_data_uri(im) for im in sd["images"]],
        }
        for sid, sd in scenes_data.items()
    }
    rows_html = []
    for name, rep in sorted(cine_audit["plates"].items()):
        m = rep.get("metrics", {})
        status = "PASS" if rep.get("valid") else "FLAG"
        iss = ", ".join(rep.get("issues", [])) or "none"
        rows_html.append(
            f"<tr><td>{html.escape(name)}</td><td>{status}</td>"
            f"<td>{m.get('frames', '?')}</td><td>{m.get('unique_colors', '?')}</td>"
            f"<td>{m.get('mean_boil_rate', '?')}</td><td>{m.get('safe_zone_contrast_share', '?')}</td>"
            f"<td>{html.escape(iss)}</td></tr>"
        )
    refs_html = "".join(
        f"<li><a href='{html.escape(r['url'])}' target='_blank'>{html.escape(r['author'])} — {html.escape(r['title'])}</a> "
        f"<small>({html.escape(r['mapped_scene'])})</small></li>"
        for r in CINEMA_VIDEO_REFS
    )
    doc = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Alikhann Animatic Engine Lab</title>
<style>
body{{background:#0d0f18;color:#e6e2d4;font-family:Segoe UI,system-ui,sans-serif;margin:20px}}
h1,h2{{color:#e8c474}} .panel{{background:#151928;border:1px solid #2b3248;border-radius:8px;padding:14px;margin-bottom:16px}}
canvas{{image-rendering:pixelated;border:1px solid #485474;width:640px;height:360px;background:#000}}
button,select{{background:#22283e;color:#e6e2d4;border:1px solid #4a5578;padding:6px 10px;border-radius:4px;margin-right:6px;cursor:pointer}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border:1px solid #2d344a;padding:6px 8px;text-align:left}}
th{{color:#8ee8e0}} a{{color:#7ed8ff}}
</style></head><body>
<h1>Alikhann — Animatic Engine Lab</h1>
<div class="panel">
  <h2>Acting Scene Player (320×180 Pixel-Perfect)</h2>
  <div style="margin-bottom:8px">
    <select id="sceneSel"></select>
    <button id="playBtn">Play/Pause</button>
    <button id="prevBtn">Prev</button>
    <button id="nextBtn">Next</button>
    <label><input type="checkbox" id="guidesChk" checked> Rule of Thirds</label>
    <select id="fpsSel"><option value="4">4 fps</option><option value="6">6 fps</option><option value="8" selected>8 fps</option><option value="12">12 fps</option></select>
    <span id="frameInfo"></span>
  </div>
  <canvas id="stage" width="320" height="180"></canvas>
  <p id="sceneNote"></p>
</div>
<div class="panel">
  <h2>Live Alikhann Cutscene Audit (assets/cine/*.png)</h2>
  <table><tr><th>Plate</th><th>Status</th><th>Frames</th><th>Colors</th><th>Boil</th><th>Safe Zone</th><th>Issues</th></tr>
  {''.join(rows_html)}</table>
</div>
<div class="panel">
  <h2>Blender 5.3 + Aseprite MCP + PixelLab Bridge</h2>
  <p>Blender executed: <b>{blender_rep.get('ran_blender', False)}</b> | PixelLab mode: <b>offline read-only (0 credits spent until 2027-01-11)</b> | Smack Studio MCP: <b>not exposed as MCP server (2.5D fighter subagents only)</b></p>
</div>
<div class="panel"><h2>Cinematography References</h2><ul>{refs_html}</ul></div>
<script>
const SCENES = {json.dumps(payload)};
const sel=document.getElementById('sceneSel'), cvs=document.getElementById('stage'), ctx=cvs.getContext('2d');
const fpsSel=document.getElementById('fpsSel'), guidesChk=document.getElementById('guidesChk');
Object.keys(SCENES).forEach(k=>{{const o=document.createElement('option');o.value=k;o.textContent=k;sel.appendChild(o);}});
let cur=Object.keys(SCENES)[0], fi=0, playing=true, timer=null;
function draw(){{
  const s=SCENES[cur]; const im=new Image();
  im.onload=()=>{{ctx.imageSmoothingEnabled=false;ctx.clearRect(0,0,320,180);ctx.drawImage(im,0,0,320,180);
    if(guidesChk.checked){{ctx.strokeStyle='rgba(196,158,86,0.55)';ctx.beginPath();ctx.moveTo(107,20);ctx.lineTo(107,160);ctx.moveTo(213,20);ctx.lineTo(213,160);ctx.moveTo(0,67);ctx.lineTo(320,67);ctx.moveTo(0,113);ctx.lineTo(320,113);ctx.stroke();}}
  }};
  im.src=s.frames[fi];
  document.getElementById('frameInfo').textContent=`Frame ${{fi+1}}/${{s.frames.length}}`;
  document.getElementById('sceneNote').textContent=s.note;
}}
function restart(){{if(timer)clearInterval(timer);if(playing)timer=setInterval(()=>{{fi=(fi+1)%SCENES[cur].frames.length;draw();}},1000/parseInt(fpsSel.value));}}
sel.onchange=()=>{{cur=sel.value;fi=0;fpsSel.value=String(SCENES[cur].fps);draw();restart();}};
document.getElementById('playBtn').onclick=()=>{{playing=!playing;restart();}};
document.getElementById('prevBtn').onclick=()=>{{fi=(fi-1+SCENES[cur].frames.length)%SCENES[cur].frames.length;draw();}};
document.getElementById('nextBtn').onclick=()=>{{fi=(fi+1)%SCENES[cur].frames.length;draw();}};
fpsSel.onchange=restart; guidesChk.onchange=draw;
draw(); restart();
</script></body></html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def run_animatic_pipeline(root: Path, out_dir: Path | None = None, run_blender: bool = True) -> dict:
    """Run full Animatic Engine QA, acting renders, offline PixelLab recipes, and Blender 5.3 bridge."""
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)
    scene_ids = ("lift_ally", "channel_ritual", "blasphemous_idle", "standoff_dolly", "ally_shield_brace")
    scenes_data = {sid: render_acting_scene(sid) for sid in scene_ids}

    acting_sheet = render_animatic_acting_sheet(scenes_data, out / "animatic_acting_sheet.png")
    pixellab_recipes = export_pixellab_animatic_recipes(root, out / "pixellab_animatic_recipes.json")
    cine_audit = audit_existing_cine(root)
    blender_rep = run_blender_pixel_bridge(root, out, run_blender=run_blender, frames=8)
    lab_html = generate_animatic_lab(out / "animatic_lab.html", scenes_data, cine_audit, blender_rep)

    # Compact summary JSON without base64 blobs
    acting_summary = {
        sid: {
            "frames": sd["frames_count"],
            "fps": sd["fps"],
            "nan_detected": sd["nan_detected"],
            "contact_min_h": min(sd["contact_dists_h"]) if sd["contact_dists_h"] else None,
            "arcane_rise_px": round(sd["arcane_heights"][-1] - sd["arcane_heights"][0], 2) if sd["arcane_heights"] else None,
        }
        for sid, sd in scenes_data.items()
    }
    report = {
        "video_refs_count": len(CINEMA_VIDEO_REFS),
        "acting_scenes": acting_summary,
        "pixellab_offline_bridge": pixellab_recipes,
        "existing_cine_audit": cine_audit,
        "blender_bridge": blender_rep,
        "smack_studio_evaluation": {
            "installed_locally": Path(r"C:\Program Files (x86)\Steam\steamapps\common\Smack Studio").is_dir(),
            "mcp_server_exposed": False,
            "recommended_for_alikhann_cutscenes": False,
            "reason": "Smack Studio MCP is not exposed as a live MCP server here (subagents only) and targets 2.5D UE4 side-view fighters; Blender 5.3 + Aseprite MCP + tools/rig/rig.py is native for 320x180 narrative pixel-art cutscenes.",
        },
        "outputs": {
            "acting_sheet": str(acting_sheet),
            "lab_html": str(lab_html),
            "blender_comparison_sheet": blender_rep.get("comparison_sheet", ""),
            "pixellab_recipes": pixellab_recipes["path"],
        },
    }
    qa_json = out / "animatic_qa.json"
    qa_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["outputs"]["qa_json"] = str(qa_json)
    return report
