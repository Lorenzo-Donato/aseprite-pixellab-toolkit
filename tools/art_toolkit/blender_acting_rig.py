"""Articulated Blender 5.3 actor bridge for Alikhann cutscenes (headless-safe, zero BF_WORKSHOP edits).

Can be imported outside Blender for scene metadata inspection, or invoked via:
  blender.exe -b --factory-startup --python tools/art_toolkit/blender_acting_rig.py -- \
      --scene lift_ally_3d --out <dir> --frames 8 --samples 10
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

DEMO_SCENES = ("lift_ally_3d", "channel_ritual_3d")


def scene_spec(name: str) -> dict:
    """Pure-Python metadata usable without bpy."""
    specs = {
        "lift_ally_3d": {
            "fps": 8,
            "frames": 8,
            "width": 320,
            "height": 180,
            "palette_hint": "warm_lantern_cobalt_fog",
            "description": "Rescuer kneels beside fallen ally on wet stone by a flickering lantern, grips shoulders, and lifts them upright with slow dolly-in.",
        },
        "channel_ritual_3d": {
            "fps": 8,
            "frames": 8,
            "width": 320,
            "height": 180,
            "palette_hint": "arcane_cyan_slate",
            "description": "Cloaked arcanist in a carved stone ring converges hands, raises an emissive cyan arcane orb (#5ff0e6), and orbits sigil shards.",
        },
    }
    return dict(specs[name])


def _limb_segment(bpy, kit, p0, p1, radius, mat, parent, name):
    from mathutils import Vector
    a, b = Vector(p0), Vector(p1)
    diff = b - a
    length = max(diff.length, 0.02)
    mid = (a + b) * 0.5
    q = diff.normalized().to_track_quat("Z", "Y").to_euler()
    return kit.lathe([(radius, -length * 0.5), (radius * 0.85, length * 0.5)], tuple(mid), mat, sides=8, rot=tuple(q), parent=parent)


def _pose_limb(obj, p0, p1):
    from mathutils import Vector
    a, b = Vector(p0), Vector(p1)
    diff = b - a
    length = max(diff.length, 0.02)
    obj.location = (a + b) * 0.5
    obj.rotation_euler = diff.normalized().to_track_quat("Z", "Y").to_euler()
    obj.scale = (1.0, 1.0, max(0.2, length / max(obj.get("_rest_len", length), 0.02)))


def _build_actor(bpy, kit, name: str, cloak_hex: str, trim_hex: str, skin_hex: str, at=(0, 0, 0), rot_z=0.0):
    root = kit.empty(at)
    root.name = name
    root.rotation_euler = (0, 0, rot_z)
    cloak_m = kit.mat(cloak_hex, scale=3.5, rough=0.88)
    trim_m = kit.mat(trim_hex, scale=4.0, rough=0.72)
    skin_m = kit.mat(skin_hex, scale=2.0, rough=0.75)

    torso = kit.box((0.46, 0.28, 0.62), (0, 0, 0.82), cloak_m, parent=root, top=1.12)
    mantle = kit.lathe([(0.34, 0.0), (0.31, 0.14), (0.20, 0.24)], (0, 0, 1.26), trim_m, sides=8, parent=root)
    head = kit.ball(0.14, (0, -0.02, 1.56), skin_m, parent=root)
    hood = kit.ball(0.17, (0, 0.03, 1.59), cloak_m, scale=(1.05, 1.15, 1.08), parent=root)
    hem = kit.lathe([(0.34, 0.0), (0.27, 0.38), (0.22, 0.66)], (0, 0, 0.18), cloak_m, sides=9, parent=root, wob=0.08)

    limbs = {}
    for key, r, ln, m in (
        ("l_arm", 0.065, 0.56, trim_m),
        ("r_arm", 0.065, 0.56, trim_m),
        ("l_leg", 0.085, 0.72, cloak_m),
        ("r_leg", 0.085, 0.72, cloak_m),
    ):
        seg = kit.lathe([(r, -ln * 0.5), (r * 0.85, ln * 0.5)], (0, 0, 0.5), m, sides=8, parent=root)
        seg["_rest_len"] = ln
        limbs[key] = seg

    return {"root": root, "torso": torso, "mantle": mantle, "head": head, "hood": hood, "hem": hem, "limbs": limbs}


def _apply_actor_pose(actor: dict, frame: int, lean: float, hip_z: float, l_hand, r_hand, l_foot, r_foot, twist: float = 0.0):
    root = actor["root"]
    root.keyframe_insert("location", frame=frame)
    root.keyframe_insert("rotation_euler", frame=frame)

    torso = actor["torso"]
    torso.location = (0, 0, hip_z)
    torso.rotation_euler = (lean, 0, twist)
    torso.keyframe_insert("location", frame=frame)
    torso.keyframe_insert("rotation_euler", frame=frame)

    sin_l, cos_l = math.sin(lean), math.cos(lean)
    sh_y = -0.58 * sin_l
    sh_z = hip_z + 0.58 * cos_l
    actor["mantle"].location = (0, sh_y, sh_z - 0.10)
    actor["mantle"].rotation_euler = (lean * 0.8, 0, twist)
    actor["mantle"].keyframe_insert("location", frame=frame)
    actor["mantle"].keyframe_insert("rotation_euler", frame=frame)

    head_y = -0.74 * sin_l
    head_z = hip_z + 0.74 * cos_l
    actor["head"].location = (0, head_y - 0.03, head_z)
    actor["hood"].location = (0, head_y + 0.02, head_z + 0.03)
    actor["head"].keyframe_insert("location", frame=frame)
    actor["hood"].keyframe_insert("location", frame=frame)

    actor["hem"].location = (0, 0.04, max(0.02, hip_z - 0.64))
    actor["hem"].scale = (1.0 + max(0.0, 0.78 - hip_z) * 0.6, 1.0, max(0.55, hip_z / 0.82))
    actor["hem"].keyframe_insert("location", frame=frame)
    actor["hem"].keyframe_insert("scale", frame=frame)

    sh_l = (-0.28, sh_y, sh_z)
    sh_r = (0.28, sh_y, sh_z)
    hp_l = (-0.14, 0.0, hip_z)
    hp_r = (0.14, 0.0, hip_z)
    for k, a, b in (("l_arm", sh_l, l_hand), ("r_arm", sh_r, r_hand), ("l_leg", hp_l, l_foot), ("r_leg", hp_r, r_foot)):
        seg = actor["limbs"][k]
        _pose_limb(seg, a, b)
        seg.keyframe_insert("location", frame=frame)
        seg.keyframe_insert("rotation_euler", frame=frame)
        seg.keyframe_insert("scale", frame=frame)


def _build_lift_ally_3d(bpy, kit, frames: int, samples: int):
    s = kit.scene("DEMO_lift_ally_3d", frames, fog="#18233a", near=7, far=32, most=0.88, sky=("#0c1222", "#314468"), ambient=0.72, seed=21)
    s.render.fps = 8
    s.cycles.samples = samples
    s.cycles.filter_width = 0.55

    # Wet stone plaza + ruined wall backdrop + warm lantern contrast.
    kit.terrain(22, 18, kit.mat("#262f3e", rough=0.45, vary=0.32, scale=1.4), (0, 3, -0.05), 1.0, 0.06, 5.0)
    stone = kit.mat("#495164", vary=0.35, scale=0.9)
    for i in range(-4, 5):
        kit.box((2.1, 1.2, 3.6 + (abs(i) % 2) * 1.1), (i * 2.0, 6.2, -0.1), stone, (0, 0, (i % 3 - 1) * 0.04))
    kit.rock(0.9, (-3.6, 2.2, 0.2), kit.mat("#343c4c", vary=0.3), seed=3)
    kit.rock(0.7, (3.4, 3.0, 0.15), kit.mat("#343c4c", vary=0.3), seed=7)

    # Warm flickering lantern resting on a low stone plinth inside the letterbox safe zone.
    kit.box((0.52, 0.52, 0.26), (-1.45, 0.45, 0.0), kit.mat("#3e4556", vary=0.3))
    _, lam = kit.lantern((-1.45, 0.45, 0.26), size=0.40, color="#ffb458", power=260.0, radius=0.18)
    kit.flicker(lam, frames, amount=0.18, seed=2)
    kit.light("AREA", (2.6, -2.5, 4.2), "#7da8dc", 220.0, (math.radians(48), 0, math.radians(32)), size=2.4)
    kit.light("SUN", (0, 0, 12), "#9ab8e2", 1.2, (math.radians(40), 0, math.radians(-26)))

    rescuer = _build_actor(bpy, kit, "Rescuer", "#2d3d56", "#8d7656", "#c8a082", at=(-0.62, 0.0, 0.0), rot_z=math.radians(82))
    ally = _build_actor(bpy, kit, "Ally", "#5c3430", "#b89a6a", "#a87e64", at=(0.56, 0.05, 0.0), rot_z=math.radians(-84))

    for f in range(1, frames + 1):
        t = (f - 1) / max(1, frames - 1)
        # Curve: kneel/brace (0..0.35), heave lift (0.35..0.78), upright steady (0.78..1.0).
        if t < 0.35:
            u = t / 0.35
            r_hip = 0.76 - 0.24 * u
            r_lean = 0.22 + 0.38 * u
            a_hip = 0.30 + 0.06 * u
            a_lean = 0.88 - 0.14 * u
            grip_x = 0.56
        else:
            u = (t - 0.35) / 0.65
            ease = u * u * (3 - 2 * u)
            r_hip = 0.52 + 0.28 * ease
            r_lean = 0.60 - 0.46 * ease
            a_hip = 0.36 + 0.42 * ease
            a_lean = 0.74 - 0.62 * ease
            grip_x = 0.56 - 0.18 * ease

        rescuer["root"].location = (-0.62 + 0.20 * t, 0.0, 0.0)
        ally["root"].location = (grip_x, 0.05, 0.0)
        _apply_actor_pose(
            rescuer, f, lean=r_lean, hip_z=r_hip,
            l_hand=(-0.20, -0.78, r_hip + 0.34), r_hand=(0.20, -0.78, r_hip + 0.34),
            l_foot=(-0.18, -0.22, 0.02), r_foot=(0.18, 0.24, 0.02),
        )
        _apply_actor_pose(
            ally, f, lean=a_lean, hip_z=a_hip,
            l_hand=(-0.24, -0.46, a_hip + 0.32), r_hand=(0.24, -0.46, a_hip + 0.32),
            l_foot=(-0.16, 0.18, 0.02), r_foot=(0.16, -0.14, 0.02),
        )

    kit.camera((0.0, -5.2, 2.15), (0.0, 0.2, 0.92), lens=35, frames=frames, to=(-0.12, -4.4, 1.92), look_to=(0.0, 0.15, 1.02))
    return s


def _build_channel_ritual_3d(bpy, kit, frames: int, samples: int):
    s = kit.scene("DEMO_channel_ritual_3d", frames, fog="#0e1c2e", near=8, far=36, most=0.90, sky=("#080e1c", "#1d3550"), ambient=0.45, seed=37)
    s.render.fps = 8
    s.cycles.samples = samples
    s.cycles.filter_width = 0.55

    kit.terrain(24, 20, kit.mat("#1c2432", rough=0.5, vary=0.32, scale=1.2), (0, 3, -0.05), 1.0, 0.04, 6.0)
    ring_m = kit.mat("#5ff0e6", emit=5.5, fog=0.15)
    for i in range(12):
        ang = i / 12 * math.tau
        kit.box((0.28, 0.28, 0.06), (math.cos(ang) * 1.65, math.sin(ang) * 1.65, 0.02), ring_m, (0, 0, ang))
    for i in range(-3, 4):
        if i == 0:
            continue
        kit.box((0.9, 0.9, 3.8), (i * 2.2, 5.2 - abs(i) * 0.4, -0.05), kit.mat("#3a4256", vary=0.3))

    caster = _build_actor(bpy, kit, "Caster", "#202438", "#4d6b8a", "#c8b298", at=(0.0, 0.0, 0.0), rot_z=0.0)
    orb = kit.ball(0.16, (0.0, -0.72, 1.05), kit.mat("#4ad8d0", emit=6.5, fog=0.05))
    orb_light = kit.light("POINT", (0.0, -0.82, 1.15), "#5ff0e6", 260.0, radius=0.22)
    shards = [kit.lathe([(0.05, -0.12), (0.08, 0.0), (0.01, 0.14)], (0, 0, 0), ring_m, sides=5) for _ in range(4)]

    kit.light("AREA", (-3.0, -2.5, 4.5), "#9ea8c4", 120.0, (math.radians(46), 0, math.radians(-30)), size=2.5)
    kit.light("SUN", (0, 0, 14), "#88a8dc", 1.0, (math.radians(44), 0, math.radians(24)))

    for f in range(1, frames + 1):
        t = (f - 1) / max(1, frames - 1)
        charge = math.sin(t * math.pi * 0.85)
        orb_z = 0.90 + 0.56 * t
        _apply_actor_pose(
            caster, f, lean=-0.08 + 0.18 * t, hip_z=0.78 + 0.06 * charge,
            l_hand=(-0.34 + 0.12 * (1.0 - t), -0.62, 0.98 + 0.44 * t),
            r_hand=(0.34 - 0.12 * (1.0 - t), -0.62, 0.98 + 0.44 * t),
            l_foot=(-0.20, 0.04, 0.02), r_foot=(0.20, -0.06, 0.02),
        )
        orb.location = (0.0, -0.78, orb_z)
        orb.scale = (0.60 + 0.65 * t, 0.60 + 0.65 * t, 0.60 + 0.65 * t)
        orb.keyframe_insert("location", frame=f)
        orb.keyframe_insert("scale", frame=f)
        orb_light.location = (0.0, -0.88, orb_z + 0.05)
        orb_light.data.energy = 110.0 + 360.0 * t
        orb_light.keyframe_insert("location", frame=f)
        orb_light.data.keyframe_insert("energy", frame=f)
        for idx, sh in enumerate(shards):
            ang = idx / len(shards) * math.tau + t * math.tau
            rad = 0.72 + 0.48 * t
            sh.location = (math.cos(ang) * rad, math.sin(ang) * rad - 0.15, orb_z - 0.12 + math.sin(ang * 2) * 0.18)
            sh.rotation_euler = (0.3 * t, 0.4 * idx, ang)
            sh.keyframe_insert("location", frame=f)
            sh.keyframe_insert("rotation_euler", frame=f)

    kit.camera((0.0, -5.2, 2.05), (0.0, 0.0, 1.05), lens=35, frames=frames, to=(0.75, -4.5, 1.82), look_to=(0.0, 0.0, 1.18))
    return s


def _main() -> int:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", choices=DEMO_SCENES, required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--frames", type=int, default=8)
    parser.add_argument("--samples", type=int, default=8)
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo_root / "art_src/blender"))
    import bpy  # type: ignore
    import kit  # type: ignore

    s = _build_lift_ally_3d(bpy, kit, args.frames, args.samples) if args.scene == "lift_ally_3d" else _build_channel_ritual_3d(bpy, kit, args.frames, args.samples)
    s.cycles.device = "CPU"
    # Safely guard denoiser in case an environment build lacks OpenImageDenoise.
    try:
        s.cycles.use_denoising = True
    except Exception:
        pass
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in range(s.frame_start, s.frame_end + 1):
        s.frame_set(f)
        s.render.filepath = str(out_dir / f"{f:03d}.png")
        bpy.ops.render.render(write_still=True, scene=s.name)
    print(f"RENDERED {args.scene} frames={args.frames} -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
