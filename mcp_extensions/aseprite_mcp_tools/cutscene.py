"""Alikhann Narrative Pose & Pixel-Art Cutscene QA Engine for aseprite-mcp.

Engine-neutral pure-Pillow + Aseprite CLI implementation providing:
  - 12 expressive 3D-solved narrative cutscene poses (`CUTSCENE_POSES`) projected
    into Alikhann's 8-direction top-down 3/4 space (CELL=80x80, FEET=(40,64), PITCH=20°).
  - 5 distinct anatomical species silhouettes (`human`, `dwarf`, `amurrun`, `isok`, `elf`)
    with volumetric shaded garments, capes/tails with secondary lag, expressive facial
    features, selective dark outlines, and narrative props with Bayer 4x4 pixel lighting.
  - 5 MCP tools:
      * generate_cutscene_pose_sprite
      * audit_pose_silhouette
      * compose_cutscene_shot
      * audit_cutscene_qa
      * audit_cutscene_sequence
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .. import mcp
from .animatic import (
    _import_png_layers_to_aseprite,
    _luma_mean,
    _luma_variance,
    _load_film_frames,
    _pack_strip_image,
    _unique_colors_across,
)
from .reference import rgb

# Alikhann rig projection constants (matching tools/rig/rig.py)
DIR_NAMES = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
DIR_YAW_DEG = (90.0, 45.0, 0.0, -45.0, -90.0, -135.0, 180.0, 135.0)
PITCH_RAD = math.radians(20.0)
CELL_W = 80
CELL_H = 80
FEET_X = 40.0
FEET_Y = 64.0

_BAYER_01 = (
    (0 / 16.0, 8 / 16.0, 2 / 16.0, 10 / 16.0),
    (12 / 16.0, 4 / 16.0, 14 / 16.0, 6 / 16.0),
    (3 / 16.0, 11 / 16.0, 1 / 16.0, 9 / 16.0),
    (15 / 16.0, 7 / 16.0, 13 / 16.0, 5 / 16.0),
)

# 5 distinct species silhouettes and muted Alikhann palettes
CUTSCENE_SPECIES: dict[str, dict] = {
    "human": {
        "H": 48.0, "hip": 0.515, "shoulder": 0.805, "neck": 0.82, "head": 0.925,
        "shw": 0.135, "hipw": 0.072, "uarm": 0.18, "farm": 0.175,
        "thigh": 0.25, "shin": 0.24, "headr": 0.105, "limb_w": 1.0,
        "outline": "#16141e",
        "skin": ("#8f624c", "#c69274", "#e4b998"),
        "tunic": ("#2b384e", "#465a78", "#6f86a8"),
        "cape": ("#3a252a", "#5f3a40", "#87575d"),
        "accent": ("#7a5c28", "#b88e42", "#e2be6c"),
        "boot": ("#221c20", "#3a2f32", "#59484b"),
        "hair": ("#241d1c", "#42332f", "#644e46"),
        "features": "human",
    },
    "dwarf": {
        "H": 41.0, "hip": 0.48, "shoulder": 0.79, "neck": 0.82, "head": 0.935,
        "shw": 0.205, "hipw": 0.108, "uarm": 0.19, "farm": 0.18,
        "thigh": 0.22, "shin": 0.21, "headr": 0.125, "limb_w": 1.38,
        "outline": "#17141b",
        "skin": ("#8d5d47", "#c48d6d", "#e3b292"),
        "tunic": ("#39404b", "#5c6776", "#8d9bae"),
        "cape": ("#3d2420", "#693c30", "#915844"),
        "accent": ("#805b24", "#c4913a", "#ebc36b"),
        "boot": ("#1f1b1e", "#383033", "#584a4c"),
        "hair": ("#5c2818", "#9c4824", "#d17238"),
        "features": "dwarf",
    },
    "amurrun": {
        "H": 49.0, "hip": 0.53, "shoulder": 0.81, "neck": 0.825, "head": 0.925,
        "shw": 0.122, "hipw": 0.068, "uarm": 0.185, "farm": 0.18,
        "thigh": 0.26, "shin": 0.25, "headr": 0.102, "limb_w": 0.92,
        "outline": "#17141e",
        "skin": ("#7d5432", "#ba834e", "#dfb27c"),
        "tunic": ("#29353a", "#3f555c", "#638088"),
        "cape": ("#592e22", "#8e4a32", "#bb6d4b"),
        "accent": ("#7c5a26", "#be8e3e", "#e8c470"),
        "boot": ("#201b1e", "#382f30", "#544748"),
        "hair": ("#4c301c", "#7c502e", "#b57a4a"),
        "features": "amurrun",
    },
    "isok": {
        "H": 48.0, "hip": 0.515, "shoulder": 0.805, "neck": 0.825, "head": 0.92,
        "shw": 0.145, "hipw": 0.078, "uarm": 0.185, "farm": 0.175,
        "thigh": 0.25, "shin": 0.24, "headr": 0.105, "limb_w": 1.08,
        "outline": "#14181e",
        "skin": ("#3a4d45", "#5a7669", "#83a694"),
        "tunic": ("#2e313d", "#4a4e60", "#72788e"),
        "cape": ("#243230", "#3a504c", "#587872"),
        "accent": ("#765c2b", "#ad8b40", "#dac06e"),
        "boot": ("#1d2022", "#313638", "#4d5558"),
        "hair": ("#522d26", "#884a3c", "#be745c"),
        "features": "isok",
    },
    "elf": {
        "H": 53.0, "hip": 0.535, "shoulder": 0.82, "neck": 0.84, "head": 0.935,
        "shw": 0.118, "hipw": 0.064, "uarm": 0.185, "farm": 0.18,
        "thigh": 0.265, "shin": 0.255, "headr": 0.095, "limb_w": 0.88,
        "outline": "#141522",
        "skin": ("#9c7f72", "#d2b4a4", "#eed7ca"),
        "tunic": ("#26344a", "#3d5476", "#6482ae"),
        "cape": ("#1e2940", "#334466", "#587098"),
        "accent": ("#7d6a32", "#bda052", "#ead486"),
        "boot": ("#201e2a", "#353244", "#524e66"),
        "hair": ("#8f7b52", "#c8b27c", "#ece0b4"),
        "features": "elf",
    },
}

# 12 expressive narrative cutscene poses (local coords: r=right, u=up, f=forward)
CUTSCENE_POSES: dict[str, dict] = {
    "kneel_oath": {
        "emotion": "solemn",
        "default_prop": "sword",
        "summary": "Um joelho no chão, mão direita no punho da espada, cabeça baixa em juramento.",
        "keys": [
            {"hipu": -0.25, "hipf": 0.0, "lean": 18, "twist": 6, "headp": 20, "fr": (0.10, 0.0, -0.20), "fl": (-0.10, 0.0, 0.18), "hr": (0.10, 0.34, 0.24), "hl": (-0.12, 0.44, 0.18)},
            {"hipu": -0.27, "hipf": 0.01, "lean": 22, "twist": 8, "headp": 24, "fr": (0.10, 0.0, -0.20), "fl": (-0.10, 0.0, 0.18), "hr": (0.10, 0.32, 0.25), "hl": (-0.10, 0.42, 0.19)},
        ],
    },
    "grieve_collapse": {
        "emotion": "grief",
        "default_prop": "candle",
        "summary": "Ombros arqueados, tronco abatido, mãos cobrindo o rosto em luto.",
        "keys": [
            {"hipu": -0.22, "hipf": -0.02, "lean": 26, "twist": -4, "headp": 28, "fr": (0.11, 0.0, -0.14), "fl": (-0.11, 0.0, 0.08), "hr": (0.09, 0.68, 0.20), "hl": (-0.09, 0.68, 0.20)},
            {"hipu": -0.26, "hipf": -0.03, "lean": 34, "twist": 2, "headp": 34, "fr": (0.11, 0.0, -0.15), "fl": (-0.11, 0.0, 0.08), "hr": (0.08, 0.64, 0.22), "hl": (-0.08, 0.64, 0.22)},
        ],
    },
    "point_accuse": {
        "emotion": "fierce",
        "default_prop": "none",
        "summary": "Avanço firme com braço direito estendido apontando acusação.",
        "keys": [
            {"hipu": -0.02, "hipf": 0.02, "lean": 10, "twist": -14, "headp": -2, "fr": (0.11, 0.0, 0.18), "fl": (-0.11, 0.0, -0.14), "hr": (0.12, 0.72, 0.34), "hl": (-0.20, 0.48, 0.02)},
            {"hipu": -0.04, "hipf": 0.04, "lean": 16, "twist": -20, "headp": -4, "fr": (0.11, 0.0, 0.22), "fl": (-0.11, 0.0, -0.16), "hr": (0.10, 0.75, 0.40), "hl": (-0.22, 0.46, -0.02)},
        ],
    },
    "inspect_letter": {
        "emotion": "focused",
        "default_prop": "letter",
        "summary": "Mãos à altura do peito segurando carta lacrada, cabeça inclinada lendo.",
        "keys": [
            {"hipu": -0.01, "hipf": 0.0, "lean": 10, "twist": 4, "headp": 16, "fr": (0.09, 0.0, 0.04), "fl": (-0.09, 0.0, -0.04), "hr": (0.09, 0.62, 0.24), "hl": (-0.09, 0.62, 0.24)},
            {"hipu": -0.02, "hipf": 0.01, "lean": 14, "twist": -2, "headp": 20, "fr": (0.09, 0.0, 0.04), "fl": (-0.09, 0.0, -0.04), "hr": (0.08, 0.66, 0.26), "hl": (-0.08, 0.64, 0.26)},
        ],
    },
    "lantern_raise": {
        "emotion": "vigilant",
        "default_prop": "lantern",
        "summary": "Braço direito ergue lanterna à frente, iluminando a neblina.",
        "keys": [
            {"hipu": -0.01, "hipf": 0.01, "lean": 6, "twist": 10, "headp": -6, "fr": (0.10, 0.0, 0.10), "fl": (-0.10, 0.0, -0.08), "hr": (0.18, 0.88, 0.24), "hl": (-0.18, 0.46, 0.06)},
            {"hipu": -0.02, "hipf": 0.02, "lean": 8, "twist": 14, "headp": -10, "fr": (0.10, 0.0, 0.12), "fl": (-0.10, 0.0, -0.09), "hr": (0.16, 0.96, 0.28), "hl": (-0.19, 0.44, 0.04)},
        ],
    },
    "channel_arcane": {
        "emotion": "awe",
        "default_prop": "orb",
        "summary": "Tronco arqueado para trás, ambas as mãos erguidas canalizando orbe arcano.",
        "keys": [
            {"hipu": -0.03, "hipf": 0.0, "lean": -4, "twist": 0, "headp": -10, "fr": (0.12, 0.0, 0.08), "fl": (-0.12, 0.0, -0.08), "hr": (0.20, 0.72, 0.18), "hl": (-0.20, 0.72, 0.18)},
            {"hipu": 0.01, "hipf": 0.0, "lean": -12, "twist": 0, "headp": -18, "fr": (0.13, 0.0, 0.08), "fl": (-0.13, 0.0, -0.08), "hr": (0.22, 0.98, 0.16), "hl": (-0.22, 0.98, 0.16)},
        ],
    },
    "lift_ally_brace": {
        "emotion": "determined",
        "default_prop": "none",
        "summary": "Base larga e inclinada para frente, ambos os braços estendidos para erguer aliado.",
        "keys": [
            {"hipu": -0.14, "hipf": 0.02, "lean": 28, "twist": 0, "headp": 6, "fr": (0.13, 0.0, 0.18), "fl": (-0.13, 0.0, -0.14), "hr": (0.15, 0.46, 0.34), "hl": (-0.15, 0.46, 0.34)},
            {"hipu": -0.08, "hipf": 0.01, "lean": 18, "twist": 0, "headp": -4, "fr": (0.13, 0.0, 0.16), "fl": (-0.13, 0.0, -0.12), "hr": (0.16, 0.64, 0.30), "hl": (-0.16, 0.64, 0.30)},
        ],
    },
    "oath_salute": {
        "emotion": "solemn",
        "default_prop": "sword",
        "summary": "Postura ereta, punho direito no peito em saudação de ordem e compromisso.",
        "keys": [
            {"hipu": 0.0, "hipf": 0.0, "lean": 2, "twist": 8, "headp": -2, "fr": (0.09, 0.0, 0.02), "fl": (-0.09, 0.0, -0.04), "hr": (0.04, 0.72, 0.14), "hl": (-0.19, 0.44, 0.04)},
            {"hipu": -0.01, "hipf": 0.0, "lean": 4, "twist": 10, "headp": -4, "fr": (0.09, 0.0, 0.02), "fl": (-0.09, 0.0, -0.04), "hr": (0.02, 0.74, 0.16), "hl": (-0.20, 0.43, 0.04)},
        ],
    },
    "plead_mercy": {
        "emotion": "grief",
        "default_prop": "none",
        "summary": "Joelhos flexionados, palmas abertas à frente e olhar suplicante.",
        "keys": [
            {"hipu": -0.18, "hipf": -0.01, "lean": 20, "twist": 0, "headp": -10, "fr": (0.11, 0.0, -0.10), "fl": (-0.11, 0.0, 0.10), "hr": (0.14, 0.54, 0.28), "hl": (-0.14, 0.54, 0.28)},
            {"hipu": -0.22, "hipf": 0.0, "lean": 24, "twist": 0, "headp": -14, "fr": (0.11, 0.0, -0.12), "fl": (-0.11, 0.0, 0.12), "hr": (0.16, 0.62, 0.34), "hl": (-0.16, 0.62, 0.34)},
        ],
    },
    "whisper_conspire": {
        "emotion": "focused",
        "default_prop": "none",
        "summary": "Inclinação cautelosa lateral com mão próxima ao rosto em confidência.",
        "keys": [
            {"hipu": -0.04, "hipf": 0.01, "lean": 14, "twist": 18, "headp": 4, "fr": (0.09, 0.0, 0.06), "fl": (-0.09, 0.0, -0.06), "hr": (0.06, 0.78, 0.16), "hl": (-0.17, 0.48, 0.10)},
            {"hipu": -0.06, "hipf": 0.02, "lean": 18, "twist": 24, "headp": 6, "fr": (0.09, 0.0, 0.08), "fl": (-0.09, 0.0, -0.06), "hr": (0.04, 0.80, 0.18), "hl": (-0.16, 0.50, 0.12)},
        ],
    },
    "exhausted_lean": {
        "emotion": "grief",
        "default_prop": "sword",
        "summary": "Corpo tombado exausto apoiando peso no punho cravado no chão.",
        "keys": [
            {"hipu": -0.10, "hipf": -0.01, "lean": 24, "twist": -12, "headp": 22, "fr": (0.12, 0.0, 0.08), "fl": (-0.12, 0.0, -0.12), "hr": (0.20, 0.44, 0.18), "hl": (-0.14, 0.42, 0.10)},
            {"hipu": -0.14, "hipf": -0.02, "lean": 30, "twist": -16, "headp": 28, "fr": (0.12, 0.0, 0.10), "fl": (-0.12, 0.0, -0.12), "hr": (0.21, 0.40, 0.20), "hl": (-0.15, 0.38, 0.08)},
        ],
    },
    "triumph_rally": {
        "emotion": "fierce",
        "default_prop": "sword",
        "summary": "Peito aberto, braço direito erguido bem alto em chamado de coragem.",
        "keys": [
            {"hipu": 0.0, "hipf": 0.0, "lean": -4, "twist": -10, "headp": -12, "fr": (0.12, 0.0, 0.14), "fl": (-0.12, 0.0, -0.14), "hr": (0.18, 0.96, 0.16), "hl": (-0.20, 0.52, 0.04)},
            {"hipu": 0.02, "hipf": 0.0, "lean": -8, "twist": -14, "headp": -16, "fr": (0.13, 0.0, 0.16), "fl": (-0.13, 0.0, -0.15), "hr": (0.16, 1.08, 0.18), "hl": (-0.22, 0.56, 0.02)},
        ],
    },
}

SCENE_BACKDROPS = ("trove_gate", "baixa_water", "mist_road", "cascade_chasm")
CAMERA_MOVES = ("static", "pan_left", "pan_right", "dolly_in", "tilt_up", "shake")


# ------------------------------------------------------------------ 3D math
def _vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _vmul(a, s: float):
    return (a[0] * s, a[1] * s, a[2] * s)


def _vdot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vnorm(a) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _rot_r(p, ang: float, piv):
    c, s = math.cos(ang), math.sin(ang)
    qx, qy, qz = p[0] - piv[0], p[1] - piv[1], p[2] - piv[2]
    return (piv[0] + qx, piv[1] + qy * c - qz * s, piv[2] + qy * s + qz * c)


def _rot_u(p, ang: float, piv):
    c, s = math.cos(ang), math.sin(ang)
    qx, qy, qz = p[0] - piv[0], p[1] - piv[1], p[2] - piv[2]
    return (piv[0] + qx * c + qz * s, piv[1] + qy, piv[2] - qx * s + qz * c)


def _ik(a, b, l1: float, l2: float, pole):
    d = _vsub(b, a)
    L = max(_vnorm(d), 1e-6)
    n = _vmul(d, 1.0 / L)
    L2 = min(L, (l1 + l2) * 0.999)
    b_clamped = _vadd(a, _vmul(n, L2))
    x = (l1 * l1 - l2 * l2 + L2 * L2) / (2.0 * L2)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    pn = _vdot(pole, n)
    p = _vsub(pole, _vmul(n, pn))
    pm = _vnorm(p)
    p = _vmul(p, 1.0 / pm) if pm > 1e-6 else (0.0, 0.0, 1.0)
    return _vadd(_vadd(a, _vmul(n, x)), _vmul(p, h)), b_clamped


def _lerp_pose(p0: dict, p1: dict, t: float) -> dict:
    out = {}
    for k in p0:
        a, b = p0[k], p1[k]
        if isinstance(a, tuple):
            out[k] = tuple(x + (y - x) * t for x, y in zip(a, b))
        else:
            out[k] = float(a) + (float(b) - float(a)) * t
    return out


def _solve_pose(pose: dict, sp: dict) -> dict[str, tuple[float, float, float]]:
    hip = (0.0, sp["hip"] + pose["hipu"], pose["hipf"])
    ln = math.radians(pose["lean"])
    tw = math.radians(pose["twist"])

    def torso(q):
        q1 = (q[0], q[1] + pose["hipu"], q[2] + pose["hipf"])
        q2 = _rot_u(q1, tw, (0.0, 0.0, pose["hipf"]))
        return _rot_r(q2, ln, hip)

    J: dict[str, tuple[float, float, float]] = {}
    J["PELVIS"] = hip
    J["CHEST"] = torso((0.0, sp["shoulder"] - 0.05, 0.0))
    J["NECK"] = torso((0.0, sp["neck"], 0.0))
    hd_off = _rot_r((0.0, sp["head"] - sp["neck"], 0.015), math.radians(pose["lean"] * 0.35 + pose["headp"]), (0.0, 0.0, 0.0))
    J["HEAD"] = _vadd(J["NECK"], hd_off)
    ht = math.radians(pose["twist"] * 0.45)
    J["FACE_DIR"] = _rot_u((0.0, 0.0, 1.0), ht, (0.0, 0.0, 0.0))
    for s, sg in (("RIGHT", 1.0), ("LEFT", -1.0)):
        sh = torso((sg * sp["shw"], sp["shoulder"], 0.0))
        J[f"{s} SHOULDER"] = sh
        h = pose["hr"] if sg > 0 else pose["hl"]
        hand = (h[0], h[1] * (sp["shoulder"] / 0.735) + pose["hipu"] * 0.75, h[2] + pose["hipf"])
        J[f"{s} ELBOW"], J[f"{s} ARM"] = _ik(sh, hand, sp["uarm"], sp["farm"], (sg * 0.6, -0.65, -0.55))
        hp = _vadd(hip, _rot_u((sg * sp["hipw"], 0.0, 0.0), tw * 0.3, (0.0, 0.0, 0.0)))
        J[f"{s} HIP"] = hp
        ft = pose["fr"] if sg > 0 else pose["fl"]
        J[f"{s} KNEE"], J[f"{s} LEG"] = _ik(hp, (ft[0], ft[1] + 0.035, ft[2]), sp["thigh"], sp["shin"], (sg * 0.16, 0.0, 1.0))

    scale = sp["H"]
    out: dict[str, tuple[float, float, float]] = {}
    for k, q in J.items():
        if k == "FACE_DIR":
            out[k] = q
        else:
            out[k] = _vmul(q, scale)
    return out


def _project_pt(q: tuple[float, float, float], dir_idx: int) -> tuple[float, float, float]:
    a = math.radians(DIR_YAW_DEG[dir_idx])
    fx, fy = math.cos(a), math.sin(a)
    rx, ry = -fy, fx
    gx = q[0] * rx + q[2] * fx
    gy = q[0] * ry + q[2] * fy
    sx = gx
    sy = gy * math.sin(PITCH_RAD) - q[1] * math.cos(PITCH_RAD)
    sz = gy * math.cos(PITCH_RAD) + q[1] * math.sin(PITCH_RAD)
    return sx, sy, sz


def _rgba(hx: str, a: int = 255) -> tuple[int, int, int, int]:
    r, g, b = rgb(hx)
    return (r, g, b, a)


def _apply_sel_outline(img: Image.Image, out_rgba: tuple[int, int, int, int]) -> Image.Image:
    """Apply crisp 1px 4-connected dark selective outline preserving strictly binary alpha."""
    w, h = img.size
    src = img.load()
    dst = img.copy()
    dp = dst.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] > 0:
                continue
            hit = False
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 0:
                    hit = True
                    break
            if hit:
                dp[x, y] = out_rgba
    return dst


def _binarize_alpha(img: Image.Image) -> Image.Image:
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
            elif a != 255:
                px[x, y] = (r, g, b, 255)
    return img


def _draw_capsule(d: ImageDraw.ImageDraw, p0: tuple[float, float], p1: tuple[float, float], radius: float, col: tuple[int, int, int, int]) -> None:
    r = max(1.0, radius)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / ln * r, dx / ln * r
    d.polygon([
        (p0[0] + nx, p0[1] + ny),
        (p1[0] + nx, p1[1] + ny),
        (p1[0] - nx, p1[1] - ny),
        (p0[0] - nx, p0[1] - ny),
    ], fill=col)
    ir = int(round(r))
    for px, py in (p0, p1):
        ix, iy = int(round(px)), int(round(py))
        d.ellipse([ix - ir, iy - ir, ix + ir, iy + ir], fill=col)


def _draw_shaded_limb(
    d: ImageDraw.ImageDraw,
    p0: tuple[float, float],
    p1: tuple[float, float],
    radius: float,
    ramp: tuple[str, str, str],
) -> None:
    c0, c1, c2 = _rgba(ramp[0]), _rgba(ramp[1]), _rgba(ramp[2])
    _draw_capsule(d, p0, p1, radius, c0)
    # Lit upper-left shifted core (consistent top-left lighting)
    _draw_capsule(d, (p0[0] - 0.5, p0[1] - 0.5), (p1[0] - 0.5, p1[1] - 0.5), max(1.0, radius * 0.72), c1)
    if radius >= 2.2:
        _draw_capsule(d, (p0[0] - 0.9, p0[1] - 0.9), (p1[0] - 0.9, p1[1] - 0.9), max(0.8, radius * 0.36), c2)


def _draw_bayer_glow(im: Image.Image, cx: int, cy: int, rx: int, ry: int, col_dim: tuple[int, int, int, int], col_mid: tuple[int, int, int, int]) -> None:
    w, h = im.size
    px = im.load()
    for y in range(max(1, cy - ry), min(h - 1, cy + ry + 1)):
        for x in range(max(1, cx - rx), min(w - 1, cx + rx + 1)):
            if px[x, y][3] > 0:
                continue
            d2 = ((x - cx) / max(1.0, rx)) ** 2 + ((y - cy) / max(1.0, ry)) ** 2
            if d2 >= 1.0:
                continue
            v = 1.0 - d2
            thr = _BAYER_01[y & 3][x & 3]
            if v > thr + 0.58:
                px[x, y] = col_mid
            elif v > thr + 0.32:
                px[x, y] = col_dim


def _draw_prop(
    prop_img: Image.Image,
    prop_type: str,
    hr: tuple[float, float],
    hl: tuple[float, float],
    frame_idx: int,
    total_frames: int,
    dir_idx: int,
    out_c: tuple[int, int, int, int],
) -> None:
    d = ImageDraw.Draw(prop_img)
    t = frame_idx / max(1, total_frames)
    hx, hy = int(round(hr[0])), int(round(hr[1]))
    lx, ly = int(round(hl[0])), int(round(hl[1]))

    if prop_type == "letter":
        mx, my = (hx + lx) // 2, (hy + ly) // 2
        d.rectangle([mx - 5, my - 4, mx + 5, my + 3], fill=_rgba("#e6d8b4"), outline=out_c)
        d.line([(mx - 4, my - 1), (mx + 4, my - 1)], fill=_rgba("#a8946e"))
        d.rectangle([mx - 1, my - 1, mx + 1, my + 1], fill=_rgba("#b83b36"))
    elif prop_type == "lantern":
        flicker = 1 if frame_idx % 2 == 0 else 0
        # Slight outward offset so the lantern clears the actor's face & beard cleanly
        off_x = 4 if dir_idx in (1, 2, 3) else (-4 if dir_idx in (5, 6, 7) else 3)
        lx_o = max(6, min(prop_img.width - 7, hx + off_x))
        # Handle + iron cage + glowing flame
        d.line([(hx, hy), (lx_o, hy + 5)], fill=out_c, width=1)
        _draw_bayer_glow(prop_img, lx_o, hy + 8, 9 + flicker, 9 + flicker, _rgba("#8a5620"), _rgba("#d8943a"))
        d.rectangle([lx_o - 3, hy + 5, lx_o + 3, hy + 12], fill=_rgba("#3c3944"), outline=out_c)
        d.rectangle([lx_o - 2, hy + 6, lx_o + 2, hy + 11], fill=_rgba("#f0a638"))
        d.rectangle([lx_o - 1, hy + 7, lx_o + 1, hy + 9 + flicker], fill=_rgba("#fff2b4"))
    elif prop_type == "orb":
        bob = int(round(math.sin(t * math.tau) * 2.0))
        # Crown clearly above raised palms so it never covers the caster's eyes
        mx, my = (hx + lx) // 2, max(10, min(hy, ly) - 12 + bob)
        _draw_bayer_glow(prop_img, mx, my, 11, 11, _rgba("#265b7a"), _rgba("#4bc8c8"))
        d.ellipse([mx - 4, my - 4, mx + 4, my + 4], fill=_rgba("#389eb0"), outline=_rgba("#163042"))
        d.ellipse([mx - 2, my - 2, mx + 2, my + 2], fill=_rgba("#e4ffff"))
        # 3 orbiting mana motes
        for k in range(3):
            a = k * (math.tau / 3.0) + t * math.tau
            ox = int(round(mx + math.cos(a) * 9.0))
            oy = int(round(my + math.sin(a) * 5.0))
            if 1 <= ox < prop_img.width - 1 and 1 <= oy < prop_img.height - 1:
                prop_img.putpixel((ox, oy), _rgba("#98f2ec"))
    elif prop_type == "sword":
        # Vertical planted sword or raised blade depending on hand height
        if hy < 26:
            # Raised rally blade
            d.line([(hx - 1, hy), (hx + 5, max(3, hy - 18))], fill=_rgba("#1d2028"), width=4)
            d.line([(hx - 1, hy), (hx + 5, max(3, hy - 18))], fill=_rgba("#bcc6d4"), width=2)
            d.line([(hx - 4, hy - 1), (hx + 4, hy + 1)], fill=_rgba("#c89b44"), width=2)
        else:
            # Planted sword (oath / kneel / exhausted)
            tip_y = min(63, hy + 20)
            d.line([(hx, hy + 1), (hx, tip_y)], fill=_rgba("#1d2028"), width=4)
            d.line([(hx, hy + 1), (hx, tip_y)], fill=_rgba("#b0bccb"), width=2)
            d.line([(hx - 4, hy + 1), (hx + 4, hy + 1)], fill=_rgba("#c89b44"), width=2)
            d.rectangle([hx - 1, max(2, hy - 3), hx + 1, hy], fill=_rgba("#8f6c2e"))
    elif prop_type == "candle":
        mx, my = (hx + lx) // 2, min(61, max(hy, ly) + 4)
        flicker = 1 if frame_idx % 2 == 0 else 0
        _draw_bayer_glow(prop_img, mx, my - 5, 8 + flicker, 7 + flicker, _rgba("#7a4a1e"), _rgba("#cf8c36"))
        d.rectangle([mx - 1, my - 3, mx + 1, my + 2], fill=_rgba("#ece2c8"), outline=out_c)
        d.rectangle([mx, my - 6 - flicker, mx + 1, my - 4], fill=_rgba("#ffe694"))
    _ = dir_idx


def _render_pose_actor(
    pose_name: str,
    species_name: str,
    dir_idx: int,
    frame_idx: int,
    total_frames: int,
    cell_w: int = CELL_W,
    cell_h: int = CELL_H,
    feet: tuple[float, float] = (FEET_X, FEET_Y),
    prop: str = "auto",
    palette_override: dict[str, tuple[str, str, str]] | None = None,
) -> tuple[dict[str, Image.Image], dict]:
    """Render layered volumetric pixel-art cutscene actor for one (dir, frame)."""
    if pose_name not in CUTSCENE_POSES:
        raise ValueError(f"Unknown pose '{pose_name}'. Valid: {sorted(CUTSCENE_POSES)}")
    if species_name not in CUTSCENE_SPECIES:
        raise ValueError(f"Unknown species '{species_name}'. Valid: {sorted(CUTSCENE_SPECIES)}")

    spec = CUTSCENE_SPECIES[species_name]
    pdef = CUTSCENE_POSES[pose_name]
    pal_skin = palette_override.get("skin", spec["skin"]) if palette_override else spec["skin"]
    pal_tunic = palette_override.get("tunic", spec["tunic"]) if palette_override else spec["tunic"]
    pal_cape = palette_override.get("cape", spec["cape"]) if palette_override else spec["cape"]
    pal_accent = palette_override.get("accent", spec["accent"]) if palette_override else spec["accent"]
    pal_boot = palette_override.get("boot", spec["boot"]) if palette_override else spec["boot"]
    pal_hair = palette_override.get("hair", spec["hair"]) if palette_override else spec["hair"]
    out_c = _rgba(spec["outline"])

    # Smooth breathing / acting cycle across frames
    u = frame_idx / max(1, total_frames - 1) if total_frames > 1 else 0.0
    osc = 0.5 - 0.5 * math.cos(u * math.tau if total_frames >= 4 else u * math.pi)
    pose_k = _lerp_pose(pdef["keys"][0], pdef["keys"][1], osc)
    # 1-frame lagged sway for cape & tail secondary motion
    lag_phase = (frame_idx - 1) / max(1, total_frames) * math.tau
    lag_sway = math.sin(lag_phase) * 2.4

    J = _solve_pose(pose_k, spec)
    pts: dict[str, tuple[float, float]] = {}
    zmap: dict[str, float] = {}
    for k, q in J.items():
        if k == "FACE_DIR":
            continue
        sx, sy, sz = _project_pt(q, dir_idx)
        pts[k] = (feet[0] + sx, feet[1] + sy)
        zmap[k] = sz

    lw = spec["limb_w"]
    shadow = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    cape_back = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    body = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    head_face = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    prop_fx = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))

    # 1. Ground contact shadow
    sd = ImageDraw.Draw(shadow)
    srx = int(round(12 * lw))
    sd.ellipse([int(feet[0] - srx), int(feet[1] - 3), int(feet[0] + srx), int(feet[1] + 4)], fill=_rgba("#12121c"))

    facing_back = dir_idx in (3, 4, 5)
    facing_front = dir_idx in (0, 1, 7)
    is_side_right = dir_idx in (1, 2, 3)
    is_side_left = dir_idx in (5, 6, 7)
    cape_layer = body if facing_back else cape_back

    # 2. Cape / Mantle with 3 shaded vertical folds & secondary lag
    cd = ImageDraw.Draw(cape_layer)
    ls, rs = pts["LEFT SHOULDER"], pts["RIGHT SHOULDER"]
    pel = pts["PELVIS"]
    cape_mid_x = (ls[0] + rs[0]) * 0.5
    hem_y = min(feet[1] - 1, pel[1] + spec["H"] * 0.42)
    wind_x = (-1.0 if is_side_right else (1.0 if is_side_left else 0.0)) * 3.5 + lag_sway
    top_w = max(6.0, abs(rs[0] - ls[0]) * 0.55 + 4.2 * lw)
    is_crouch = pose_k["hipu"] < -0.16
    bot_w = top_w + (2.0 if is_crouch else 3.8) * lw
    sh_y = min(ls[1], rs[1]) - 1.0
    poly = [
        (cape_mid_x - top_w, sh_y),
        (cape_mid_x + top_w, sh_y),
        (pel[0] + bot_w + wind_x, hem_y),
        (pel[0] + wind_x * 0.5, hem_y + 1.5),
        (pel[0] - bot_w + wind_x, hem_y),
    ]
    cd.polygon(poly, fill=_rgba(pal_cape[0]))
    # Lit center and left fold stripes
    cd.polygon([
        (cape_mid_x - top_w * 0.72, sh_y + 1),
        (cape_mid_x + top_w * 0.35, sh_y + 1),
        (pel[0] + bot_w * 0.25 + wind_x * 0.7, hem_y - 1),
        (pel[0] - bot_w * 0.70 + wind_x * 0.7, hem_y - 1),
    ], fill=_rgba(pal_cape[1]))
    cd.line([(cape_mid_x - top_w * 0.35, sh_y + 2), (pel[0] - bot_w * 0.35 + wind_x * 0.7, hem_y - 2)], fill=_rgba(pal_cape[2]), width=1)
    cd.line([(cape_mid_x + top_w * 0.25, sh_y + 2), (pel[0] + bot_w * 0.32 + wind_x * 0.8, hem_y - 2)], fill=_rgba(pal_cape[0]), width=1)

    # Signature species tail (organic 3-segment S-curve taper)
    if spec["features"] in ("amurrun", "isok"):
        tail_target = cape_layer if not facing_back else body
        td = ImageDraw.Draw(tail_target)
        sgn = -1.0 if is_side_right else (1.0 if is_side_left else (1.0 if frame_idx % 2 == 0 else -1.0))
        if spec["features"] == "amurrun":
            p0 = (pel[0], pel[1] + 2.0)
            p1 = (pel[0] + sgn * 6.0 + lag_sway * 0.35, pel[1] + 3.0)
            p2 = (pel[0] + sgn * 11.5 + lag_sway * 0.75, pel[1] - 2.0)
            p3 = (pel[0] + sgn * 14.0 + lag_sway * 1.15, pel[1] - 8.0)
            _draw_shaded_limb(td, p0, p1, 1.9, pal_skin)
            _draw_shaded_limb(td, p1, p2, 1.4, pal_skin)
            _draw_shaded_limb(td, p2, p3, 0.9, pal_hair)
        else:
            p0 = (pel[0], pel[1] + 2.0)
            p1 = (pel[0] + sgn * 6.5 + lag_sway * 0.35, pel[1] + 5.0)
            p2 = (pel[0] + sgn * 13.0 + lag_sway * 0.75, pel[1] + 6.5)
            p3 = (pel[0] + sgn * 18.0 + lag_sway * 1.15, pel[1] + 4.0)
            _draw_shaded_limb(td, p0, p1, 2.3, pal_skin)
            _draw_shaded_limb(td, p1, p2, 1.6, pal_skin)
            _draw_shaded_limb(td, p2, p3, 0.9, pal_skin)

    # 3. Body layer (Z-sorted limbs & torso)
    bd = ImageDraw.Draw(body)
    draw_items: list[tuple[float, str]] = [
        (zmap["LEFT LEG"] + zmap["LEFT KNEE"], "l_leg"),
        (zmap["RIGHT LEG"] + zmap["RIGHT KNEE"], "r_leg"),
        (zmap["CHEST"] + zmap["PELVIS"], "torso"),
        (zmap["LEFT ELBOW"] + zmap["LEFT ARM"], "l_arm"),
        (zmap["RIGHT ELBOW"] + zmap["RIGHT ARM"], "r_arm"),
    ]
    draw_items.sort(key=lambda it: it[0])

    for _, item in draw_items:
        if item in ("l_leg", "r_leg"):
            side = "LEFT" if item == "l_leg" else "RIGHT"
            _draw_shaded_limb(bd, pts[f"{side} HIP"], pts[f"{side} KNEE"], 2.7 * lw, pal_tunic)
            _draw_shaded_limb(bd, pts[f"{side} KNEE"], pts[f"{side} LEG"], 2.6 * lw, pal_boot)
            fx, fy = int(round(pts[f"{side} LEG"][0])), int(round(pts[f"{side} LEG"][1]))
            bd.ellipse([fx - int(3 * lw), fy - 1, fx + int(3 * lw), fy + 2], fill=_rgba(pal_boot[1]))
        elif item == "torso":
            lh, rh = pts["LEFT HIP"], pts["RIGHT HIP"]
            tpoly = [
                (ls[0] - 2.0 * lw, ls[1]),
                (rs[0] + 2.0 * lw, rs[1]),
                (rh[0] + 2.2 * lw, rh[1] + 2.0),
                (lh[0] - 2.2 * lw, lh[1] + 2.0),
            ]
            bd.polygon(tpoly, fill=_rgba(pal_tunic[0]))
            # Shaded upper-left chest plate / tunic volume
            mid_x = (ls[0] + rs[0] + lh[0] + rh[0]) * 0.25
            bd.polygon([
                (ls[0] - 1.5 * lw, ls[1] + 1),
                (mid_x + 2.0 * lw, (ls[1] + rs[1]) * 0.5 + 1),
                (mid_x + 1.5 * lw, (lh[1] + rh[1]) * 0.5),
                (lh[0] - 1.5 * lw, lh[1]),
            ], fill=_rgba(pal_tunic[1]))
            # Belt + gold buckle
            by = int(round((lh[1] + rh[1]) * 0.5 - 1.0))
            bx0 = int(round(min(lh[0], rh[0]) - 2.5 * lw))
            bx1 = int(round(max(lh[0], rh[0]) + 2.5 * lw))
            bd.rectangle([bx0, by - 1, bx1, by + 2], fill=_rgba(pal_boot[1]))
            bd.rectangle([int(mid_x) - 2, by - 1, int(mid_x) + 2, by + 2], fill=_rgba(pal_accent[2]))
            # Shoulder pauldrons / collar trim
            for sp_pt in (ls, rs):
                px, py = int(round(sp_pt[0])), int(round(sp_pt[1]))
                pr = int(round(3.6 * lw))
                bd.ellipse([px - pr, py - pr + 1, px + pr, py + pr], fill=_rgba(pal_accent[1]))
                bd.ellipse([px - pr + 1, py - pr + 1, px + pr - 1, py], fill=_rgba(pal_accent[2]))
        elif item in ("l_arm", "r_arm"):
            side = "LEFT" if item == "l_arm" else "RIGHT"
            _draw_shaded_limb(bd, pts[f"{side} SHOULDER"], pts[f"{side} ELBOW"], 2.2 * lw, pal_tunic)
            _draw_shaded_limb(bd, pts[f"{side} ELBOW"], pts[f"{side} ARM"], 2.0 * lw, pal_tunic)
            hx, hy = int(round(pts[f"{side} ARM"][0])), int(round(pts[f"{side} ARM"][1]))
            hr_i = max(2, int(round(2.1 * lw)))
            bd.ellipse([hx - hr_i, hy - hr_i, hx + hr_i, hy + hr_i], fill=_rgba(pal_skin[1]))
            bd.point((hx - 1, hy - 1), fill=_rgba(pal_skin[2]))

    # 4. Head, ears/crest, expressive face & monumental dwarf beard
    hd = ImageDraw.Draw(head_face)
    hcx, hcy = int(round(pts["HEAD"][0])), int(round(pts["HEAD"][1]))
    hr = max(5, int(round(spec["headr"] * spec["H"])))
    if spec["features"] == "dwarf":
        hr = max(5, hr)

    # Signature ears/crest drawn behind head core
    if spec["features"] == "amurrun":
        for sg in (-1, 1):
            ear_pts = [(hcx + sg * (hr - 2), hcy - hr + 2), (hcx + sg * (hr + 1), hcy - hr - 5), (hcx + sg * (hr - 5), hcy - hr)]
            hd.polygon(ear_pts, fill=_rgba(pal_hair[1]))
            hd.point((hcx + sg * (hr - 2), hcy - hr - 2), fill=_rgba("#c98a7c"))
    elif spec["features"] == "elf":
        for sg in (-1, 1):
            if (is_side_right and sg < 0) or (is_side_left and sg > 0):
                continue
            hd.polygon([(hcx + sg * (hr - 1), hcy - 1), (hcx + sg * (hr + 6), hcy - 4), (hcx + sg * (hr - 1), hcy + 2)], fill=_rgba(pal_skin[1]))
    elif spec["features"] == "isok":
        # Reptilian crest frills
        for off_x, off_y in ((-3, -hr - 3), (0, -hr - 5), (3, -hr - 3)):
            hd.polygon([(hcx + off_x - 2, hcy - hr + 1), (hcx + off_x, hcy + off_y), (hcx + off_x + 2, hcy - hr + 1)], fill=_rgba(pal_hair[1]))
        if not facing_back:
            snout_dir = 1 if is_side_right else (-1 if is_side_left else 0)
            if snout_dir != 0:
                hd.polygon([(hcx + snout_dir * (hr - 1), hcy - 1), (hcx + snout_dir * (hr + 4), hcy + 1), (hcx + snout_dir * (hr - 1), hcy + 3)], fill=_rgba(pal_skin[1]))

    # Head base + lit top-left plane
    hd.ellipse([hcx - hr, hcy - hr, hcx + hr, hcy + hr], fill=_rgba(pal_skin[0]))
    hd.ellipse([hcx - hr, hcy - hr, hcx + hr - 1, hcy + hr - 1], fill=_rgba(pal_skin[1]))
    hd.ellipse([hcx - hr + 1, hcy - hr + 1, hcx + max(1, hr // 2), hcy - 1], fill=_rgba(pal_skin[2]))

    # Hair / hood crown
    if spec["features"] != "isok":
        hd.pieslice([hcx - hr - 1, hcy - hr - 1, hcx + hr + 1, hcy + hr], start=170, end=370, fill=_rgba(pal_hair[1]))
        hd.pieslice([hcx - hr, hcy - hr, hcx + hr - 1, hcy], start=185, end=330, fill=_rgba(pal_hair[2]))
        if facing_back:
            hd.rectangle([hcx - hr, hcy - 1, hcx + hr, hcy + hr - 1], fill=_rgba(pal_hair[0]))
            hd.rectangle([hcx - hr + 1, hcy - 1, hcx + hr - 2, hcy + hr - 2], fill=_rgba(pal_hair[1]))

    # Expressive face features when not looking straight away
    if not facing_back:
        ex_shift = 2 if is_side_right else (-2 if is_side_left else 0)
        ey = hcy + 1
        emo = pdef["emotion"]
        eye_col = _rgba("#1a1620")
        if facing_front or dir_idx in (2, 6):
            xs = [hcx + ex_shift - 2, hcx + ex_shift + 2] if facing_front else [hcx + ex_shift + (2 if dir_idx == 2 else -2)]
            for ex in xs:
                hd.point((ex, ey), fill=eye_col)
                if emo == "fierce":
                    hd.point((ex, ey - 1), fill=_rgba(pal_hair[0]))
                elif emo == "awe":
                    hd.point((ex, ey), fill=_rgba("#b6f6f0"))
                elif emo == "grief":
                    hd.line([(ex - 1, ey + 1), (ex + 1, ey + 1)], fill=eye_col)
        # Monumental braided dwarf beard
        if spec["features"] == "dwarf":
            b_top = hcy + 2
            b_bot = min(feet[1] - 4, hcy + hr + 10)
            hd.polygon([(hcx - hr + 1, b_top), (hcx + hr - 1, b_top), (hcx + hr - 2, b_bot - 3), (hcx, b_bot + 1), (hcx - hr + 2, b_bot - 3)], fill=_rgba(pal_hair[0]))
            hd.polygon([(hcx - hr + 2, b_top), (hcx + hr - 3, b_top), (hcx, b_bot - 1)], fill=_rgba(pal_hair[1]))
            hd.line([(hcx - 2, b_top + 1), (hcx - 1, b_bot - 2)], fill=_rgba(pal_hair[2]), width=1)
            hd.line([(hcx + 2, b_top + 1), (hcx + 1, b_bot - 2)], fill=_rgba(pal_hair[2]), width=1)
            # Gold beard clasp
            hd.rectangle([hcx - 2, b_top + 6, hcx + 2, b_top + 8], fill=_rgba(pal_accent[2]))

    # 5. Props & Bayer pixel lighting
    actual_prop = pdef["default_prop"] if prop == "auto" else prop
    if actual_prop and actual_prop != "none":
        _draw_prop(prop_fx, actual_prop, pts["RIGHT ARM"], pts["LEFT ARM"], frame_idx, total_frames, dir_idx, out_c)

    # 6. Apply crisp selective outline to silhouette layers (not shadow/glow)
    cape_back = _apply_sel_outline(_binarize_alpha(cape_back), out_c)
    body = _apply_sel_outline(_binarize_alpha(body), out_c)
    head_face = _apply_sel_outline(_binarize_alpha(head_face), out_c)
    shadow = _binarize_alpha(shadow)
    prop_fx = _binarize_alpha(prop_fx)

    # Composite layers respecting Z-order: when facing back (NE/N/NW), held props sit behind torso/head!
    comp = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    order = (
        (shadow, prop_fx, cape_back, body, head_face)
        if facing_back and actual_prop not in ("orb",)
        else (shadow, cape_back, body, head_face, prop_fx)
    )
    for lyr in order:
        comp.alpha_composite(lyr)

    bbox = comp.getbbox()
    # Compute true 3D sagittal line-of-action tilt (forward lean vs vertical spine)
    df_3d = J["HEAD"][2] - J["PELVIS"][2]
    du_3d = J["HEAD"][1] - J["PELVIS"][1]
    loa_deg = round(math.degrees(math.atan2(df_3d, max(1.0, du_3d))), 1)
    a_bytes = comp.getchannel("A").tobytes()
    fill_ratio = round(sum(1 for a in a_bytes if a > 0) / max(1, cell_w * cell_h), 4)
    meta = {
        "pose": pose_name,
        "species": species_name,
        "dir": DIR_NAMES[dir_idx],
        "frame": frame_idx,
        "prop": actual_prop,
        "emotion": pdef["emotion"],
        "line_of_action_deg": loa_deg,
        "foot_ground_y": round(feet[1], 1),
        "head_bbox": [hcx - hr, hcy - hr, hcx + hr, hcy + hr],
        "actor_bbox": list(bbox) if bbox else [0, 0, 0, 0],
        "hand_sockets": {
            "right": [round(pts["RIGHT ARM"][0], 1), round(pts["RIGHT ARM"][1], 1)],
            "left": [round(pts["LEFT ARM"][0], 1), round(pts["LEFT ARM"][1], 1)],
        },
        "silhouette_fill": fill_ratio,
        "facing_vec": [round(math.cos(math.radians(DIR_YAW_DEG[dir_idx])), 3), round(math.sin(math.radians(DIR_YAW_DEG[dir_idx])), 3)],
    }
    return {
        "shadow": shadow,
        "cape_back": cape_back,
        "body": body,
        "head_face": head_face,
        "prop_fx": prop_fx,
        "composite": comp,
    }, meta


def _render_backdrop(backdrop: str, width: int, height: int, pan_x: int, pan_y: int, frame_idx: int, total_frames: int) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Render layered dark-fantasy Alikhann backdrop (bg_far, bg_mid, fx_overlay) with integer parallax."""
    bg_far = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    bg_mid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fx_ov = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    df = ImageDraw.Draw(bg_far)
    dm = ImageDraw.Draw(bg_mid)
    dx = ImageDraw.Draw(fx_ov)
    t = frame_idx / max(1, total_frames)

    if backdrop == "trove_gate":
        # Night slate sky with subtle Bayer band gradient
        for y in range(height):
            t_y = y / max(1, height - 1)
            if t_y < 0.30:
                df.line([(0, y), (width - 1, y)], fill=_rgba("#121826"))
            elif t_y < 0.56:
                df.line([(0, y), (width - 1, y)], fill=_rgba("#1c263b"))
            else:
                df.line([(0, y), (width - 1, y)], fill=_rgba("#202430"))
        # Distant Trov towers (slow integer parallax)
        p_far = pan_x // 2
        for tx in (-20, 46, 118, 206, 272):
            x0 = tx - p_far
            dm.rectangle([x0, 50, x0 + 28, 108], fill=_rgba("#141926"))
            dm.polygon([(x0 - 3, 50), (x0 + 14, 34), (x0 + 31, 50)], fill=_rgba("#192030"))
        # City stone wall & arched gate
        gx = 128 - pan_x
        dm.rectangle([0, 96 - pan_y, width - 1, 140 - pan_y], fill=_rgba("#2a303e"))
        dm.rectangle([gx, 60 - pan_y, gx + 64, 140 - pan_y], fill=_rgba("#383e4e"))
        dm.pieslice([gx + 14, 72 - pan_y, gx + 50, 112 - pan_y], start=180, end=360, fill=_rgba("#0e1118"))
        dm.rectangle([gx + 14, 92 - pan_y, gx + 50, 140 - pan_y], fill=_rgba("#0e1118"))
        # Ground cobblestone band (muted low contrast so actors & subtitles pop)
        dm.rectangle([0, 134 - pan_y, width - 1, height - 1], fill=_rgba("#22252e"))
        for row in range(138 - pan_y, height - 1, 9):
            dm.line([(0, row), (width - 1, row)], fill=_rgba("#191c24"))
        # Subtle warm gate torches
        fl = 1 if frame_idx % 2 == 0 else 0
        for sx in (gx + 8, gx + 56):
            _draw_bayer_glow(fx_ov, sx, 84 - pan_y, 12 + fl, 10 + fl, _rgba("#6e421c"), _rgba("#be7c2e"))
            dx.rectangle([sx - 1, 82 - pan_y - fl, sx + 1, 86 - pan_y], fill=_rgba("#ffdc88"))

    elif backdrop == "baixa_water":
        df.rectangle([0, 0, width - 1, 104], fill=_rgba("#101724"))
        df.rectangle([0, 104, width - 1, height - 1], fill=_rgba("#152232"))
        # Flooded arches & stone quay
        p_far = pan_x // 2
        for ax in (0, 68, 136, 204, 272):
            x0 = ax - p_far
            dm.rectangle([x0, 36 - pan_y, x0 + 22, 116 - pan_y], fill=_rgba("#242c3a"))
            dm.pieslice([x0 + 22, 46 - pan_y, x0 + 68, 92 - pan_y], start=180, end=360, fill=_rgba("#1c2432"))
        # Dry stone ledge where actors stand
        dm.rectangle([0, 116 - pan_y, width - 1, 150 - pan_y], fill=_rgba("#2b303c"))
        dm.line([(0, 116 - pan_y), (width - 1, 116 - pan_y)], fill=_rgba("#434c5e"))
        # Water shimmer ripples in lower band (dark calm band under subtitles)
        dm.rectangle([0, 150 - pan_y, width - 1, height - 1], fill=_rgba("#101826"))
        for i in range(6):
            rx = (i * 56 + int(round(t * 24)) - pan_x) % width
            ry = 148 + (i % 2) * 3 - pan_y
            dx.line([(rx, ry), (min(width - 1, rx + 18), ry)], fill=_rgba("#36526c"))

    elif backdrop == "mist_road":
        df.rectangle([0, 0, width - 1, 96], fill=_rgba("#161d24"))
        df.rectangle([0, 96, width - 1, height - 1], fill=_rgba("#1c2224"))
        p_far = pan_x // 2
        # Pine tree silhouettes framing the mist road
        for tx in (12, 62, 128, 198, 254, 302):
            x0 = tx - p_far
            dm.polygon([(x0, 34 - pan_y), (x0 - 18, 108 - pan_y), (x0 + 18, 108 - pan_y)], fill=_rgba("#16211f"))
            dm.polygon([(x0, 26 - pan_y), (x0 - 12, 74 - pan_y), (x0 + 12, 74 - pan_y)], fill=_rgba("#1e2d28"))
        # Foggy dirt road
        dm.rectangle([0, 106 - pan_y, width - 1, height - 1], fill=_rgba("#2a2c2b"))
        # Sparse drifting mist band (Bayer 4x4)
        for y in range(88, 148):
            for x in range(0, width, 2):
                val = 0.34 + 0.20 * math.sin((x + frame_idx * 10) * 0.045) + 0.14 * math.cos(y * 0.09)
                if val > _BAYER_01[y & 3][x & 3] + 0.44:
                    fx_ov.putpixel((x, y), _rgba("#4c5a64"))

    else:  # cascade_chasm
        df.rectangle([0, 0, width - 1, height - 1], fill=_rgba("#111728"))
        # Vast dry cliffside of the Cascata Arcana with subtle cyan mana residue
        p_far = pan_x // 2
        dm.polygon([(0, 20), (118 - p_far, 20), (102 - p_far, 134), (0, 134)], fill=_rgba("#222a3c"))
        dm.polygon([(204 - p_far, 20), (width - 1, 20), (width - 1, 134), (218 - p_far, 134)], fill=_rgba("#222a3c"))
        # Central dry cascade scar with faint echoing arcane trickle
        cx = 160 - p_far
        dm.rectangle([cx - 26, 22 - pan_y, cx + 26, 132 - pan_y], fill=_rgba("#192238"))
        for k in range(3):
            sx = cx - 10 + k * 10
            sy0 = 28 + int(round((t * 40 + k * 17) % 34)) - pan_y
            dx.line([(sx, sy0), (sx, min(130, sy0 + 20))], fill=_rgba("#389eb0"))
        # Stone viewing bridge foreground
        dm.rectangle([0, 130 - pan_y, width - 1, height - 1], fill=_rgba("#232836"))
        dm.line([(0, 130 - pan_y), (width - 1, 130 - pan_y)], fill=_rgba("#4a5870"))

    return bg_far, bg_mid, fx_ov


def _silhouette_metrics(img: Image.Image) -> dict:
    w, h = img.size
    a = img.getchannel("A")
    px = img.load()
    ab = a.tobytes()
    area = sum(1 for v in ab if v > 0)
    fill_ratio = area / max(1, w * h)
    bbox = a.getbbox()
    if area == 0 or bbox is None:
        return {"area": 0, "fill_ratio": 0.0, "bbox": [0, 0, 0, 0], "height": 0, "width": 0, "com_x": w / 2.0, "com_y": h / 2.0, "compactness": 0.0, "edge_bleed": 0}
    perim = 0
    sx = 0
    sy = 0
    edge_bleed = 0
    for y in range(h):
        for x in range(w):
            if px[x, y][3] == 0:
                continue
            sx += x
            sy += y
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                edge_bleed += 1
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if nx < 0 or nx >= w or ny < 0 or ny >= h or px[nx, ny][3] == 0:
                    perim += 1
    compactness = (perim * perim) / max(1.0, 4.0 * math.pi * area)
    return {
        "area": area,
        "fill_ratio": fill_ratio,
        "bbox": list(bbox),
        "width": bbox[2] - bbox[0],
        "height": bbox[3] - bbox[1],
        "com_x": sx / area,
        "com_y": sy / area,
        "compactness": compactness,
        "edge_bleed": edge_bleed,
    }


def _flipped_iou(a: Image.Image, b: Image.Image) -> float:
    bf = b.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    aa = a.getchannel("A").tobytes()
    bb = bf.getchannel("A").tobytes()
    inter = 0
    union = 0
    for x, y in zip(aa, bb):
        xa, ya = x > 0, y > 0
        if xa or ya:
            union += 1
            if xa and ya:
                inter += 1
    return inter / max(1, union)


def _save_grid_aseprite(
    out: Path,
    layer_frames: list[tuple[str, list[Image.Image]]],
    w: int,
    h: int,
    durations_ms: list[int],
    tags: list[dict],
    overwrite: bool,
) -> None:
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        specs: list[tuple[str, list[Path]]] = []
        for lname, imgs in layer_frames:
            paths: list[Path] = []
            for idx, im in enumerate(imgs):
                fp = tdir / f"{lname}_{idx:03d}.png"
                im.save(fp)
                paths.append(fp)
            specs.append((lname, paths))
        _import_png_layers_to_aseprite(
            out,
            specs,
            w,
            h,
            durations_ms=durations_ms,
            tags=tags,
            overwrite=overwrite,
        )


@mcp.tool()
async def generate_cutscene_pose_sprite(
    output_filename: str,
    pose: str,
    species: str = "human",
    directions: int = 8,
    frames: int = 4,
    width: int = 80,
    height: int = 80,
    prop: str = "auto",
    fps: int = 6,
    overwrite: bool = False,
) -> str:
    """Generate an 8-direction expressive pixel-art cutscene pose sprite (.png grid or layered .aseprite)."""
    if pose not in CUTSCENE_POSES:
        return json.dumps({"ok": False, "error": f"Unknown pose '{pose}'. Valid: {sorted(CUTSCENE_POSES)}"})
    if species not in CUTSCENE_SPECIES:
        return json.dumps({"ok": False, "error": f"Unknown species '{species}'. Valid: {sorted(CUTSCENE_SPECIES)}"})
    out = Path(output_filename)
    if out.exists() and not overwrite:
        return json.dumps({"ok": False, "error": f"{output_filename} exists; pass overwrite=true"})
    out.parent.mkdir(parents=True, exist_ok=True)

    n_dirs = max(1, min(8, int(directions)))
    n_fr = max(1, min(12, int(frames)))
    feet = (width * 0.5, height * 0.80)

    sheet = Image.new("RGBA", (width * n_fr, height * n_dirs), (0, 0, 0, 0))
    layer_names = ("shadow", "cape_back", "body", "head_face", "prop_fx")
    layer_lists: dict[str, list[Image.Image]] = {ln: [] for ln in layer_names}
    tags: list[dict] = []
    meta_rows: list[dict] = []
    dur_ms = max(40, int(round(1000 / max(1, fps))))

    cursor = 1
    for d in range(n_dirs):
        tags.append({"name": DIR_NAMES[d], "from": cursor, "to": cursor + n_fr - 1})
        for f in range(n_fr):
            lyrs, m = _render_pose_actor(pose, species, d, f, n_fr, cell_w=width, cell_h=height, feet=feet, prop=prop)
            sheet.alpha_composite(lyrs["composite"], (f * width, d * height))
            for ln in layer_names:
                layer_lists[ln].append(lyrs[ln])
            if f == 0:
                meta_rows.append(m)
        cursor += n_fr

    if out.suffix.lower() in (".ase", ".aseprite"):
        _save_grid_aseprite(
            out,
            [(ln, layer_lists[ln]) for ln in layer_names],
            width,
            height,
            [dur_ms] * (n_dirs * n_fr),
            tags,
            overwrite=overwrite,
        )
    else:
        sheet.save(out, "PNG")

    return json.dumps({
        "ok": True,
        "output": str(out),
        "pose": pose,
        "species": species,
        "directions": n_dirs,
        "frames": n_fr,
        "cell_size": [width, height],
        "sheet_size": [sheet.width, sheet.height],
        "unique_colors": _unique_colors_across([sheet], limit=256),
        "south_meta": meta_rows[0] if meta_rows else {},
        "dir_metas": meta_rows,
    }, indent=2)


@mcp.tool()
async def audit_pose_silhouette(
    filename: str,
    cell_width: int = 80,
    cell_height: int = 80,
    expected_dirs: int = 8,
    max_colors: int = 32,
    min_fill_ratio: float = 0.04,
    max_fill_ratio: float = 0.68,
) -> str:
    """Audit a cutscene pose sprite sheet for silhouette readability, binary alpha, balance, and 8-dir coherence."""
    p = Path(filename)
    if not p.is_file():
        return json.dumps({"valid": False, "issues": [f"file_not_found:{filename}"], "silhouette_score": 0.0})

    sheet = Image.open(p).convert("RGBA")
    sw, sh = sheet.size
    issues: list[str] = []
    if sw % cell_width != 0 or sh % cell_height != 0:
        return json.dumps({"valid": False, "issues": [f"grid_mismatch:{sw}x{sh}"], "silhouette_score": 0.0})

    cols = sw // cell_width
    rows = sh // cell_height
    if rows < expected_dirs:
        issues.append(f"missing_directions:{rows}<{expected_dirs}")

    half_alpha = sum(1 for a in sheet.getchannel("A").tobytes() if 0 < a < 255)
    if half_alpha > 0:
        issues.append(f"half_alpha:{half_alpha}")

    unique_colors = _unique_colors_across([sheet], limit=256)
    if unique_colors > max_colors:
        issues.append(f"palette_bloat:{unique_colors}>{max_colors}")

    # Audit first frame of every row + motion activity across columns
    row_cells: list[Image.Image] = []
    fills: list[float] = []
    heights: list[int] = []
    compacts: list[float] = []
    bleed_total = 0
    static_rows = 0
    com_offsets: list[float] = []

    for r in range(rows):
        first = sheet.crop((0, r * cell_height, cell_width, (r + 1) * cell_height))
        row_cells.append(first)
        sm = _silhouette_metrics(first)
        fills.append(sm["fill_ratio"])
        heights.append(sm["height"])
        compacts.append(sm["compactness"])
        bleed_total += sm["edge_bleed"]
        com_offsets.append(abs(sm["com_x"] - cell_width * 0.5) / max(1.0, cell_width * 0.5))
        if sm["area"] == 0:
            issues.append(f"empty_row:{r}")
        elif sm["fill_ratio"] < min_fill_ratio:
            issues.append(f"too_sparse_row:{r}:{sm['fill_ratio']:.3f}")
        elif sm["fill_ratio"] > max_fill_ratio:
            issues.append(f"too_dense_row:{r}:{sm['fill_ratio']:.3f}")
        if cols > 1:
            last = sheet.crop(((cols - 1) * cell_width, r * cell_height, cols * cell_width, (r + 1) * cell_height))
            if first.tobytes() == last.tobytes():
                static_rows += 1

    if bleed_total > 0:
        issues.append(f"edge_bleed:{bleed_total}")

    # 8-direction height consistency & mirror symmetry (SE<->SW, E<->W, NE<->NW)
    mirror_ious: dict[str, float] = {}
    height_cv = 0.0
    if rows >= 8:
        mean_h = sum(heights[:8]) / 8.0
        if mean_h > 0:
            var_h = sum((hh - mean_h) ** 2 for hh in heights[:8]) / 8.0
            height_cv = math.sqrt(var_h) / mean_h
            if height_cv > 0.18:
                issues.append(f"direction_height_drift:{height_cv:.3f}")
        for label, a_idx, b_idx in (("SE_SW", 1, 7), ("E_W", 2, 6), ("NE_NW", 3, 5)):
            iou = _flipped_iou(row_cells[a_idx], row_cells[b_idx])
            mirror_ious[label] = round(iou, 3)
            if iou < 0.50:
                issues.append(f"low_mirror_symmetry:{label}:{iou:.3f}")

    # Expressive silhouette score (0-100)
    mean_fill = sum(fills) / max(1, len(fills))
    mean_comp = sum(compacts) / max(1, len(compacts))
    mean_com = sum(com_offsets) / max(1, len(com_offsets))
    mean_sym = (sum(mirror_ious.values()) / len(mirror_ious)) if mirror_ious else 0.78

    score = 100.0
    if half_alpha > 0:
        score -= 25.0
    if bleed_total > 0:
        score -= 15.0
    if unique_colors > max_colors:
        score -= min(18.0, (unique_colors - max_colors) * 1.2)
    if mean_comp < 1.8:  # amorphous blob penalty
        score -= 15.0
    if mean_com > 0.35:
        score -= min(12.0, (mean_com - 0.35) * 40.0)
    if rows >= 8:
        score -= max(0.0, (0.72 - mean_sym) * 45.0)
        score -= max(0.0, (height_cv - 0.08) * 60.0)
    if cols > 1 and static_rows == rows:
        score -= 8.0
    score = round(max(0.0, min(100.0, score)), 2)

    return json.dumps({
        "valid": len(issues) == 0,
        "silhouette_score": score,
        "issues": issues,
        "metrics": {
            "cols": cols,
            "rows": rows,
            "unique_colors": unique_colors,
            "half_alpha_px": half_alpha,
            "edge_bleed_px": bleed_total,
            "mean_fill_ratio": round(mean_fill, 4),
            "mean_compactness": round(mean_comp, 2),
            "height_cv": round(height_cv, 3),
            "mirror_ious": mirror_ious,
            "mean_mirror_iou": round(mean_sym, 3),
            "mean_com_offset": round(mean_com, 3),
            "static_rows": static_rows,
        },
    }, indent=2)


@mcp.tool()
async def compose_cutscene_shot(
    output_filename: str,
    shot_spec: dict,
    width: int = 320,
    height: int = 180,
    frames: int = 8,
    fps: int = 8,
    letterbox_px: int = 20,
    subtitle_safe_px: int = 29,
    export_strip: str = "",
    overwrite: bool = False,
) -> str:
    """Compose a native 320x180 CineScreen pixel-art cutscene shot with real 1:1 posed actors and integer camera motion."""
    out = Path(output_filename)
    if out.exists() and not overwrite:
        return json.dumps({"ok": False, "error": f"{output_filename} exists; pass overwrite=true"})
    out.parent.mkdir(parents=True, exist_ok=True)

    backdrop = str(shot_spec.get("backdrop", "trove_gate"))
    camera = str(shot_spec.get("camera", "static"))
    actors_cfg: list[dict] = list(shot_spec.get("actors", []))
    n_fr = max(2, int(frames))
    dur_ms = max(40, int(round(1000 / max(1, fps))))

    layer_names = ("bg_far", "bg_mid", "actors", "fx_overlay", "letterbox")
    layer_lists: dict[str, list[Image.Image]] = {ln: [] for ln in layer_names}
    merged_frames: list[Image.Image] = []
    actor_records: list[dict] = []

    lb_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if letterbox_px > 0:
        ld = ImageDraw.Draw(lb_img)
        ld.rectangle([0, 0, width - 1, letterbox_px - 1], fill=(0, 0, 0, 255))
        ld.rectangle([0, height - letterbox_px, width - 1, height - 1], fill=(0, 0, 0, 255))

    for f in range(n_fr):
        u = f / max(1, n_fr - 1)
        pan_x = 0
        pan_y = 0
        if camera == "pan_right":
            pan_x = int(round((u - 0.5) * 18))
        elif camera == "pan_left":
            pan_x = int(round((0.5 - u) * 18))
        elif camera == "tilt_up":
            pan_y = int(round((0.5 - u) * 10))
        elif camera == "shake":
            pan_x = 2 if f % 2 == 0 else -2
            pan_y = 1 if f % 3 == 0 else -1

        bg_far, bg_mid, fx_ov = _render_backdrop(backdrop, width, height, pan_x, pan_y, f, n_fr)
        act_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))

        dolly_shift = int(round(u * 5)) if camera == "dolly_in" else 0
        for idx, ac in enumerate(actors_cfg):
            pose_n = str(ac.get("pose", "oath_salute"))
            sp_n = str(ac.get("species", "human"))
            d_raw = ac.get("dir", "E" if idx == 0 else "W")
            dir_idx = DIR_NAMES.index(d_raw) if isinstance(d_raw, str) and d_raw in DIR_NAMES else int(d_raw) % 8
            base_x = int(ac.get("x", int(width * (0.34 if idx == 0 else 0.66))))
            base_y = int(ac.get("y", 132))
            if camera == "dolly_in":
                base_x += dolly_shift if base_x < width // 2 else -dolly_shift
            ax = base_x - pan_x - CELL_W // 2
            ay = base_y - pan_y - int(FEET_Y)
            prop_n = str(ac.get("prop", "auto"))

            lyrs, m = _render_pose_actor(pose_n, sp_n, dir_idx, f, n_fr, prop=prop_n)
            comp = lyrs["composite"]
            act_layer.alpha_composite(comp, (ax, ay))

            if f == n_fr // 2:
                hb = m["head_bbox"]
                ab = m["actor_bbox"]
                actor_records.append({
                    "id": str(ac.get("id", f"{sp_n}_{idx}")),
                    "species": sp_n,
                    "pose": pose_n,
                    "dir": DIR_NAMES[dir_idx],
                    "facing_x": m["facing_vec"][0],
                    "screen_x": base_x - pan_x,
                    "foot_y": base_y - pan_y,
                    "head_bbox": [hb[0] + ax, hb[1] + ay, hb[2] + ax, hb[3] + ay],
                    "actor_bbox": [ab[0] + ax, ab[1] + ay, ab[2] + ax, ab[3] + ay],
                })

        comp_frame = Image.new("RGBA", (width, height), (0, 0, 0, 255))
        for lname, lyr in (
            ("bg_far", bg_far),
            ("bg_mid", bg_mid),
            ("actors", act_layer),
            ("fx_overlay", fx_ov),
            ("letterbox", lb_img),
        ):
            layer_lists[lname].append(lyr)
            comp_frame.alpha_composite(lyr)
        merged_frames.append(comp_frame)

    # Save .aseprite and/or 8-column CineScreen strip
    if out.suffix.lower() in (".ase", ".aseprite"):
        _save_grid_aseprite(
            out,
            [(ln, layer_lists[ln]) for ln in layer_names],
            width,
            height,
            [dur_ms] * n_fr,
            [{"name": out.stem, "from": 1, "to": n_fr}],
            overwrite=overwrite,
        )
    else:
        sheet = _pack_strip_image(merged_frames, cols=8, mode="RGBA")
        sheet.save(out, "PNG")

    strip_out = ""
    if export_strip:
        sp = Path(export_strip)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sheet = _pack_strip_image(merged_frames, cols=8, mode="RGBA")
        sheet.save(sp, "PNG")
        strip_out = str(sp)

    shot_meta = {
        "shot_id": str(shot_spec.get("id", out.stem)),
        "backdrop": backdrop,
        "camera": camera,
        "is_transition": bool(shot_spec.get("is_transition", False)),
        "width": width,
        "height": height,
        "frames": n_fr,
        "fps": fps,
        "letterbox_px": letterbox_px,
        "subtitle_safe_y": height - subtitle_safe_px,
        "actors": actor_records,
    }
    return json.dumps({
        "ok": True,
        "output": str(out),
        "output_strip": strip_out,
        "unique_colors": _unique_colors_across(merged_frames, limit=256),
        "shot_meta": shot_meta,
    }, indent=2)


@mcp.tool()
async def audit_cutscene_qa(
    filename: str,
    metadata_json: str = "",
    expected_width: int = 320,
    expected_height: int = 180,
    strip_cols: int = 8,
    frame_count: int = 0,
    letterbox_px: int = 20,
    subtitle_band_px: int = 29,
    max_colors: int = 48,
    max_cut_luma_jump: float = 105.0,
) -> str:
    """Comprehensive 8-pillar Pixel-Art Cutscene QA scoring `cutscene_score` (0-100) and grade (S/A/B/C/F)."""
    frames, cw, ch, source_kind = _load_film_frames(filename, expected_width, expected_height, strip_cols, frame_count)
    issues: list[str] = []
    meta: dict = {}
    if metadata_json:
        meta = json.loads(metadata_json) if metadata_json.strip().startswith("{") else json.loads(Path(metadata_json).read_text(encoding="utf-8"))

    # 1. Exact resolution / integer grid
    if source_kind == "strip_mismatch" or cw != expected_width or ch != expected_height:
        issues.append(f"cell_size_mismatch:{cw}x{ch}!={expected_width}x{expected_height}")

    # 2. Global palette budget & binary alpha
    unique_colors = _unique_colors_across(frames, limit=2048)
    if unique_colors > max_colors:
        issues.append(f"palette_bloat:{unique_colors}>{max_colors}")
    half_alpha = sum(1 for fr in frames for a in fr.getchannel("A").tobytes() if 0 < a < 255)
    if half_alpha > 0:
        issues.append(f"half_alpha:{half_alpha}")

    # 3. Temporal stability (boil, luma jump, static check)
    lumas = [_luma_mean(fr) for fr in frames]
    luma_jumps = [abs(lumas[i] - lumas[i - 1]) for i in range(1, len(lumas))]
    boil_rates: list[float] = []
    diffs: list[float] = []
    identical = 0
    for i in range(1, len(frames)):
        g0 = frames[i - 1].convert("L").tobytes()
        g1 = frames[i].convert("L").tobytes()
        if g0 == g1:
            identical += 1
            boil_rates.append(0.0)
            diffs.append(0.0)
            continue
        step = 2 if len(g0) > 20000 else 1
        jumps = 0
        dsum = 0.0
        sampled = 0
        for idx in range(0, len(g0), step):
            sampled += 1
            dv = abs(g1[idx] - g0[idx])
            dsum += dv
            if dv > 42:
                jumps += 1
        boil_rates.append(jumps / max(1, sampled))
        diffs.append(dsum / max(1, sampled))

    mean_boil = sum(boil_rates) / max(1, len(boil_rates))
    max_jump = max(luma_jumps) if luma_jumps else 0.0
    if max_jump > max_cut_luma_jump:
        issues.append(f"cut_luma_jump:{max_jump:.1f}>{max_cut_luma_jump:.1f}")
    if mean_boil > 0.35:
        issues.append(f"temporal_boil:{mean_boil:.3f}>0.350")
    if len(frames) > 1 and identical == len(frames) - 1:
        issues.append("static_sequence:all_frames_identical")

    # 4. Letterbox safe-zone contrast share
    lb = max(0, min(letterbox_px, ch // 4))
    safe_shares: list[float] = []
    for fr in frames:
        gray = fr.convert("L")
        fvar = _luma_variance(gray)
        if fvar < 1e-3 or lb == 0:
            safe_shares.append(1.0)
            continue
        top_var = _luma_variance(gray.crop((0, 0, cw, lb)))
        bot_var = _luma_variance(gray.crop((0, ch - lb, cw, ch)))
        # Uniform matte letterbox bars clip zero scene detail -> 100% safe framing.
        if top_var < 4.0 and bot_var < 4.0:
            safe_shares.append(1.0)
            continue
        svar = _luma_variance(gray.crop((0, lb, cw, ch - lb)))
        area_ratio = (ch - 2 * lb) / max(1, ch)
        safe_shares.append(min(1.0, (svar * area_ratio) / max(1e-3, fvar)))
    mean_safe_share = sum(safe_shares) / max(1, len(safe_shares))
    if lb > 0 and mean_safe_share < 0.55:
        issues.append(f"letterbox_clips_subject:{mean_safe_share:.3f}<0.550")

    # 5. CineScreen subtitle band safety (y = height - subtitle_band_px .. height)
    sub_y = max(0, ch - max(0, subtitle_band_px))
    mid_fr = frames[len(frames) // 2].convert("L")
    sub_crop = mid_fr.crop((0, sub_y, cw, ch))
    sub_luma = _luma_mean(sub_crop)
    sub_var = _luma_variance(sub_crop)
    subtitle_occlusions: list[str] = []
    actors = list(meta.get("actors", []))
    for ac in actors:
        hb = ac.get("head_bbox", [0, 0, 0, 0])
        if len(hb) == 4 and hb[3] >= sub_y:
            subtitle_occlusions.append(str(ac.get("id", "actor")))
    if subtitle_occlusions:
        issues.append(f"subtitle_occludes_actor:{','.join(subtitle_occlusions)}")

    # 6. Figure-ground contrast (when actor metadata is present)
    fg_contrasts: list[float] = []
    for ac in actors:
        ab = ac.get("actor_bbox", [0, 0, 0, 0])
        if len(ab) != 4:
            continue
        x0, y0, x1, y1 = max(0, ab[0]), max(0, ab[1]), min(cw, ab[2]), min(ch, ab[3])
        if x1 <= x0 + 2 or y1 <= y0 + 2:
            continue
        a_luma = _luma_mean(mid_fr.crop((x0, y0, x1, y1)))
        pad = 12
        bx0, by0, bx1, by1 = max(0, x0 - pad), max(lb, y0 - pad), min(cw, x1 + pad), min(sub_y, y1 + pad)
        bg_luma = _luma_mean(mid_fr.crop((bx0, by0, bx1, by1)))
        fg_contrasts.append(abs(a_luma - bg_luma))
    mean_fg = sum(fg_contrasts) / len(fg_contrasts) if fg_contrasts else 24.0
    if actors and mean_fg < 4.5:
        issues.append(f"low_figure_ground_contrast:{mean_fg:.1f}<4.5")

    # 7. Eyeline check for 2-actor dialogue framing
    eyeline_ok = True
    if len(actors) >= 2:
        a0, a1 = sorted(actors[:2], key=lambda x: x.get("screen_x", 0))
        if a0.get("facing_x", 0.0) < -0.15 or a1.get("facing_x", 0.0) > 0.15:
            eyeline_ok = False
            issues.append(f"broken_eyeline:{a0.get('id')}({a0.get('dir')})<->{a1.get('id')}({a1.get('dir')})")

    # 8. Rule-of-thirds framing & motion pacing
    thirds_score = 1.0
    if actors:
        errs = []
        for ac in actors:
            sx = float(ac.get("screen_x", cw * 0.5)) / max(1.0, cw)
            errs.append(min(abs(sx - 1 / 3), abs(sx - 2 / 3), abs(sx - 0.5)))
        thirds_score = max(0.0, 1.0 - (sum(errs) / len(errs)) * 3.0)
    pacing_var = (max(diffs) - min(diffs)) if diffs else 0.0

    # Composite 0-100 score
    score = 100.0
    if any(x.startswith("cell_size_mismatch") for x in issues):
        score -= 35.0
    if unique_colors > max_colors:
        score -= min(20.0, (unique_colors - max_colors) * 0.8)
    if half_alpha > 0:
        score -= 15.0
    if mean_boil > 0.35:
        score -= min(20.0, (mean_boil - 0.35) * 60.0)
    if max_jump > max_cut_luma_jump:
        score -= 12.0
    if any(x.startswith("static_sequence") for x in issues):
        score -= 15.0
    if lb > 0 and mean_safe_share < 0.55:
        score -= 15.0
    if subtitle_occlusions:
        score -= 22.0
    if actors and mean_fg < 4.5:
        score -= 12.0
    if not eyeline_ok:
        score -= 16.0
    score -= max(0.0, (0.65 - thirds_score) * 10.0)
    score = round(max(0.0, min(100.0, score)), 2)
    grade = "S" if score >= 95 else ("A" if score >= 88 else ("B" if score >= 78 else ("C" if score >= 65 else "F")))

    return json.dumps({
        "valid": len(issues) == 0,
        "cutscene_score": score,
        "grade": grade,
        "source": source_kind,
        "issues": issues,
        "metrics": {
            "frames": len(frames),
            "cell_width": cw,
            "cell_height": ch,
            "unique_colors": unique_colors,
            "half_alpha_px": half_alpha,
            "mean_luma": round(sum(lumas) / max(1, len(lumas)), 2),
            "max_cut_luma_jump": round(max_jump, 2),
            "mean_boil_rate": round(mean_boil, 4),
            "safe_zone_contrast_share": round(mean_safe_share, 4),
            "subtitle_band_luma": round(sub_luma, 2),
            "subtitle_band_var": round(sub_var, 2),
            "figure_ground_contrast": round(mean_fg, 2),
            "eyeline_ok": eyeline_ok,
            "thirds_alignment": round(thirds_score, 3),
            "pacing_delta_span": round(pacing_var, 2),
        },
    }, indent=2)


@mcp.tool()
async def audit_cutscene_sequence(
    shot_files: list[str],
    shot_metas: list[dict] | None = None,
    expected_width: int = 320,
    expected_height: int = 180,
    strip_cols: int = 8,
    letterbox_px: int = 20,
    subtitle_band_px: int = 29,
    max_colors: int = 48,
    max_cut_luma_jump: float = 105.0,
) -> str:
    """Audit a multi-shot cutscene sequence including 180-degree rule continuity and cross-cut luminance."""
    if not shot_files:
        return json.dumps({"valid": False, "issues": ["empty_sequence"], "sequence_score": 0.0, "shots": []})

    metas = shot_metas or []
    shot_reports: list[dict] = []
    seq_issues: list[str] = []

    for idx, sf in enumerate(shot_files):
        m_json = json.dumps(metas[idx]) if idx < len(metas) and metas[idx] else ""
        fc = int(metas[idx].get("frames", 0)) if idx < len(metas) and metas[idx] else 0
        raw = await audit_cutscene_qa(
            sf,
            metadata_json=m_json,
            expected_width=expected_width,
            expected_height=expected_height,
            strip_cols=strip_cols,
            frame_count=fc,
            letterbox_px=letterbox_px,
            subtitle_band_px=subtitle_band_px,
            max_colors=max_colors,
            max_cut_luma_jump=max_cut_luma_jump,
        )
        rep = json.loads(raw)
        rep["shot_file"] = sf
        shot_reports.append(rep)

    # Cross-cut luminance jump & 180-degree rule check
    for i in range(1, len(shot_reports)):
        prev_l = shot_reports[i - 1]["metrics"]["mean_luma"]
        curr_l = shot_reports[i]["metrics"]["mean_luma"]
        if abs(curr_l - prev_l) > max_cut_luma_jump:
            seq_issues.append(f"cross_cut_luma_jump:{i - 1}->{i}:{abs(curr_l - prev_l):.1f}")

        if i < len(metas) and metas[i - 1] and metas[i]:
            if metas[i].get("is_transition"):
                continue
            prev_actors = {str(a["id"]): float(a.get("screen_x", 0)) for a in metas[i - 1].get("actors", []) if "id" in a}
            curr_actors = {str(a["id"]): float(a.get("screen_x", 0)) for a in metas[i].get("actors", []) if "id" in a}
            shared = sorted(set(prev_actors) & set(curr_actors))
            if len(shared) >= 2:
                a, b = shared[0], shared[1]
                p_sign = prev_actors[a] - prev_actors[b]
                c_sign = curr_actors[a] - curr_actors[b]
                if p_sign * c_sign < 0:
                    seq_issues.append(f"180_rule_violation:{i - 1}->{i}:{a},{b}")

    mean_score = sum(r["cutscene_score"] for r in shot_reports) / len(shot_reports)
    seq_score = round(max(0.0, mean_score - len(seq_issues) * 14.0), 2)
    all_valid = all(r["valid"] for r in shot_reports) and len(seq_issues) == 0

    return json.dumps({
        "valid": all_valid,
        "sequence_score": seq_score,
        "shots_count": len(shot_reports),
        "sequence_issues": seq_issues,
        "shots": shot_reports,
    }, indent=2)
