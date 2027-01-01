"""Alikhann Dragon & Great Beast Engine for aseprite-mcp.

Procedural, skeleton-driven pixel-art dragons (~128 px creatures in a 160x160 cell, 8 directions,
Alikhann top-down 3/4 projection PITCH=20deg). Everything is pure Pillow with strictly binary alpha.

Anatomy rules come from documented dragon taxonomy (see docs/DRAGON_ENGINE_BIBLE.md):
  * Western dragon  : hexapod (4 legs + 2 bat wings), swept horns, barbed/spade tail.
  * Wyvern          : tetrapod (2 legs, wings are the forelimbs), stinger tail.
  * Drake           : wingless 4-legged ground dragon (great beast).
  * Lindworm        : wingless serpent with two small forelimbs.
  * Amphiptere      : winged serpent, no legs.
  * Long (Chinese)  : wingless serpentine "nine resemblances", 5 claws, antlers, whiskers, pearl.
  * Ryu (Japanese)  : wingless, 3 claws, long whiskers, flowing mane.
  * Yong (Korean)   : wingless, 4 claws, beard and pearl (yeouiju).

MCP tools: list_dragon_catalog, generate_dragon_sprite, audit_dragon_sprite.
"""
from __future__ import annotations

import json
import math
import random
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from .. import mcp
from .animatic import _import_png_layers_to_aseprite, _unique_colors_across
from .reference import rgb

DIR_NAMES = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")
DIR_YAW_DEG = (90.0, 45.0, 0.0, -45.0, -90.0, -135.0, 180.0, 135.0)
PITCH_RAD = math.radians(20.0)
DEFAULT_CELL = 160
DEFAULT_BODY_PX = 128

ANIMATIONS: dict[str, int] = {"idle": 4, "fly": 6, "roar": 4, "breath": 6}

_BAYER = (
    (0 / 16.0, 8 / 16.0, 2 / 16.0, 10 / 16.0),
    (12 / 16.0, 4 / 16.0, 14 / 16.0, 6 / 16.0),
    (3 / 16.0, 11 / 16.0, 1 / 16.0, 9 / 16.0),
    (15 / 16.0, 7 / 16.0, 13 / 16.0, 5 / 16.0),
)

# --------------------------------------------------------------------------- catalog
ARCHETYPES: dict[str, dict] = {
    "western_dragon": {
        "culture": "western", "kind": "walker", "legs": 4, "wings": 2, "claws": 3,
        "torso": 0.44, "R": 0.110, "neck_len": 0.34, "neck_rise": 0.30, "neck_arch": 0.07,
        "tail_len": 0.66, "leg_h": 0.21, "head_r": 0.078, "snout": 0.17, "head_pitch": -0.35,
        "wing_span": 1.00, "horns": "swept", "horn_len": 0.22, "crest": "fins", "ridge": "spikes",
        "tail_tip": "spade", "pattern": "imbricate", "theme": "ember",
        "summary": "Hexapode classico: 4 patas + 2 asas de morcego, chifres varridos, cauda com ponta de lanca.",
    },
    "wyvern": {
        "culture": "western", "kind": "walker", "legs": 2, "wings": 2, "claws": 3,
        "torso": 0.36, "R": 0.088, "neck_len": 0.42, "neck_rise": 0.24, "neck_arch": 0.08,
        "tail_len": 0.80, "leg_h": 0.22, "head_r": 0.062, "snout": 0.15, "head_pitch": -0.30,
        "wing_span": 1.10, "horns": "short", "horn_len": 0.13, "crest": "none", "ridge": "spikes_small",
        "tail_tip": "stinger", "pattern": "feather_scale", "theme": "storm",
        "summary": "Tetrapode: 2 patas, as asas sao os bracos dianteiros, cauda com ferrao venenoso.",
    },
    "drake": {
        "culture": "great_beast", "kind": "walker", "legs": 4, "wings": 0, "claws": 3,
        "torso": 0.56, "R": 0.135, "neck_len": 0.22, "neck_rise": 0.10, "neck_arch": 0.04,
        "tail_len": 0.56, "leg_h": 0.17, "head_r": 0.095, "snout": 0.17, "head_pitch": -0.25,
        "wing_span": 0.0, "horns": "brow", "horn_len": 0.16, "crest": "none", "ridge": "plates",
        "tail_tip": "club", "pattern": "ridged_plate", "theme": "ash",
        "summary": "Draco sem asas de 4 patas: a fera blindada de chao, pesada, com cauda de maca.",
    },
    "lindworm": {
        "culture": "western", "kind": "serpent_ground", "legs": 2, "wings": 0, "claws": 3,
        "length": 1.15, "R": 0.088, "hover": 0.0, "lat": 0.17, "vert": 0.0, "kx": 1.5, "ky": 0.0,
        "head_r": 0.070, "snout": 0.13, "head_pitch": -0.2, "horns": "short", "horn_len": 0.10,
        "crest": "none", "ridge": "spikes_small", "tail_tip": "blunt", "pattern": "imbricate",
        "theme": "swamp", "leg_at": 0.17,
        "summary": "Serpente-dragao sem asas com duas patinhas dianteiras; rasteja em ondas laterais.",
    },
    "amphiptere": {
        "culture": "western", "kind": "serpent_air", "legs": 0, "wings": 2, "claws": 0,
        "length": 0.95, "R": 0.060, "hover": 0.20, "lat": 0.06, "vert": 0.05, "kx": 1.1, "ky": 1.3,
        "head_r": 0.055, "snout": 0.11, "head_pitch": -0.2, "wing_span": 0.95, "wing_at": 0.27,
        "horns": "short", "horn_len": 0.09, "crest": "none", "ridge": "none", "tail_tip": "barb",
        "pattern": "feather_scale", "theme": "frost",
        "summary": "Serpente alada sem patas; asas emplumadas ao longo do corpo.",
    },
    "long_chinese": {
        "culture": "eastern", "kind": "serpent_air", "legs": 4, "wings": 0, "claws": 5,
        "length": 1.45, "R": 0.062, "hover": 0.32, "lat": 0.05, "vert": 0.13, "kx": 0.9, "ky": 1.7,
        "head_r": 0.075, "snout": 0.14, "head_pitch": -0.1, "horns": "antlers", "horn_len": 0.20,
        "whiskers": 2, "mane": True, "pearl": True, "crest": "none", "ridge": "none",
        "tail_tip": "flame", "pattern": "carp_81", "theme": "jade", "leg_at": (0.27, 0.62),
        "summary": "Long: serpentino, sem asas, chifres de cervo, bigodes, crina, perola e 5 garras.",
    },
    "ryu_japanese": {
        "culture": "eastern", "kind": "serpent_air", "legs": 4, "wings": 0, "claws": 3,
        "length": 1.35, "R": 0.050, "hover": 0.30, "lat": 0.07, "vert": 0.12, "kx": 1.0, "ky": 1.9,
        "head_r": 0.062, "snout": 0.13, "head_pitch": -0.1, "horns": "curved", "horn_len": 0.13,
        "whiskers": 2, "mane": True, "pearl": False, "crest": "none", "ridge": "none",
        "tail_tip": "flame", "pattern": "marbled_storm", "theme": "storm", "leg_at": (0.28, 0.62),
        "summary": "Ryu: fino como fita, 3 garras, bigodes longos e crina ondulante.",
    },
    "yong_korean": {
        "culture": "eastern", "kind": "serpent_air", "legs": 4, "wings": 0, "claws": 4,
        "length": 1.30, "R": 0.056, "hover": 0.28, "lat": 0.06, "vert": 0.11, "kx": 1.1, "ky": 1.6,
        "head_r": 0.070, "snout": 0.12, "head_pitch": -0.1, "horns": "curved", "horn_len": 0.14,
        "whiskers": 1, "mane": True, "pearl": True, "beard": True, "crest": "none", "ridge": "none",
        "tail_tip": "flame", "pattern": "stripe_tiger", "theme": "imperial_gold", "leg_at": (0.27, 0.62),
        "summary": "Yong: 4 garras, barba e perola (yeouiju), listras de tigre no corpo.",
    },
}

THEMES: dict[str, dict] = {
    "ember": {"body": ["#3a1410", "#6e2418", "#a83c24", "#e0703a"], "belly": ["#7a4a28", "#b88448", "#e2bc78"], "membrane": ["#4a1c1a", "#7a2e24", "#a8502e"], "horn": ["#584430", "#9a8460", "#d8c898"], "accent": ["#7a2a10", "#d2601c", "#ffb040"], "eye": ["#ffd060", "#ffffff"], "fx": ["#8a2a10", "#e0601c", "#ffb038", "#fff0b0"], "outline": "#1a0c10", "fx_style": "flame"},
    "verdant": {"body": ["#1c2e1a", "#34522a", "#587a3a", "#8cb058"], "belly": ["#6a6a34", "#a09a4a", "#d2c880"], "membrane": ["#243a20", "#3e5e2e", "#648c40"], "horn": ["#4a4430", "#8a8060", "#cac090"], "accent": ["#5a3a18", "#a8742c", "#e0b048"], "eye": ["#e8e060", "#ffffff"], "fx": ["#2a4a1a", "#5a9a2a", "#a8d848", "#e8f8a0"], "outline": "#0e1610", "fx_style": "venom"},
    "frost": {"body": ["#243450", "#3e5a82", "#6a8ab4", "#a8c4e2"], "belly": ["#8aa0bc", "#b8cce0", "#e0ecf8"], "membrane": ["#2c4060", "#4c6a94", "#7a9cc4"], "horn": ["#7a8ea8", "#b0c4d8", "#e8f2fc"], "accent": ["#5a7aa2", "#a8c8e8", "#f0f8ff"], "eye": ["#c8e8ff", "#ffffff"], "fx": ["#6a90b8", "#a8d0f0", "#dceeff", "#ffffff"], "outline": "#0e1220", "fx_style": "frost"},
    "storm": {"body": ["#1e1c3a", "#36336a", "#5a56a0", "#8a84d0"], "belly": ["#4a4878", "#7a78b0", "#aeaae0"], "membrane": ["#26244a", "#423e80", "#6864b4"], "horn": ["#6a6a88", "#a4a4c4", "#dcdcf0"], "accent": ["#4a44a0", "#9a8cf0", "#f0e8ff"], "eye": ["#f8f0a0", "#ffffff"], "fx": ["#3a3a8a", "#7a7ae0", "#d8d4ff", "#fffce0"], "outline": "#0c0a1c", "fx_style": "storm"},
    "imperial_gold": {"body": ["#4a3410", "#8a6418", "#c89a28", "#f0d060"], "belly": ["#a87c2c", "#dcb048", "#f8e090"], "membrane": ["#5a2a1c", "#8a4228", "#b86838"], "horn": ["#6a4a28", "#b08848", "#f0d898"], "accent": ["#8a1c1c", "#d83c2c", "#ff8060"], "eye": ["#ff5030", "#ffe0a0"], "fx": ["#9a4a10", "#e89a20", "#ffd860", "#fff8d0"], "outline": "#1c1008", "fx_style": "flame"},
    "ash": {"body": ["#1c1c22", "#38383f", "#5a5a64", "#8a8a96"], "belly": ["#4a4a52", "#767680", "#a8a8b2"], "membrane": ["#242428", "#404048", "#68686f"], "horn": ["#58545c", "#908c96", "#cac6ce"], "accent": ["#6a2a18", "#c8501c", "#ff9038"], "eye": ["#ff7028", "#ffe0a0"], "fx": ["#3a3a42", "#6a5a52", "#d86a20", "#ffb860"], "outline": "#0a0a0e", "fx_style": "flame"},
    "swamp": {"body": ["#262a16", "#444a22", "#6e7630", "#a0a848"], "belly": ["#68603a", "#9a9058", "#c8be88"], "membrane": ["#2e3218", "#505828", "#7c8438"], "horn": ["#4a4028", "#82724a", "#bcae7c"], "accent": ["#5a2a48", "#a04a80", "#e080c0"], "eye": ["#d8f040", "#ffffff"], "fx": ["#2c3a18", "#5c7a28", "#98b838", "#d0e878"], "outline": "#0e1008", "fx_style": "venom"},
    "jade": {"body": ["#0f3a30", "#1c6a50", "#34a072", "#78d6a4"], "belly": ["#8aa868", "#c4cc88", "#eee8b0"], "membrane": ["#14463a", "#248062", "#48b088"], "horn": ["#8a7a48", "#cdb878", "#f4e8b4"], "accent": ["#b88a20", "#f0c848", "#fff0a0"], "eye": ["#ffd040", "#ffffff"], "fx": ["#2a5a8a", "#5a9ad8", "#b8e0ff", "#ffffff"], "outline": "#07140f", "fx_style": "storm"},
}

PATTERNS = ("imbricate", "ridged_plate", "carp_81", "feather_scale", "stripe_tiger", "spotted_leopard", "marbled_storm", "ember_cracks")

_PEARL = ["#e09a30", "#ffd870", "#fff6c8"]
_MOUTH = "#3a0c14"
_TOOTH = ["#b8b09a", "#f0ecd8"]


# --------------------------------------------------------------------------- math
def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a, k: float):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a) -> float:
    return math.sqrt(_dot(a, a))


def _norm(a):
    ln = _len(a)
    return (a[0] / ln, a[1] / ln, a[2] / ln) if ln > 1e-9 else (0.0, 0.0, 1.0)


def _lerp3(a, b, t: float):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _smooth(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-9, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def _ik(a, b, l1: float, l2: float, pole):
    d = _sub(b, a)
    L = max(_len(d), 1e-6)
    n = _mul(d, 1.0 / L)
    L2 = min(L, (l1 + l2) * 0.999)
    b2 = _add(a, _mul(n, L2))
    x = (l1 * l1 - l2 * l2 + L2 * L2) / (2.0 * L2)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    p = _sub(pole, _mul(n, _dot(pole, n)))
    pm = _len(p)
    p = _mul(p, 1.0 / pm) if pm > 1e-6 else (0.0, 0.0, 1.0)
    return _add(_add(a, _mul(n, x)), _mul(p, h)), b2


def _proj(q, d: int):
    a = math.radians(DIR_YAW_DEG[d])
    fx, fy = math.cos(a), math.sin(a)
    rx, ry = -fy, fx
    gx = q[0] * rx + q[2] * fx
    gy = q[0] * ry + q[2] * fy
    return gx, gy * math.sin(PITCH_RAD) - q[1] * math.cos(PITCH_RAD), gy * math.cos(PITCH_RAD) + q[1] * math.sin(PITCH_RAD)


def _rgba(hx: str, a: int = 255) -> tuple[int, int, int, int]:
    r, g, b = rgb(hx)
    return (r, g, b, a)


class _Cam:
    def __init__(self, s: float, ax: float, ay: float, d: int):
        self.s, self.ax, self.ay, self.d = s, ax, ay, d

    def p(self, q):
        sx, sy, sz = _proj(q, self.d)
        return (self.ax + self.s * sx, self.ay + self.s * sy, sz)

    def xy(self, q):
        x, y, _ = self.p(q)
        return (x, y)


# --------------------------------------------------------------------------- animation
def _interp_keys(keys: list[float], t: float) -> float:
    n = len(keys)
    x = (t % 1.0) * n
    i = int(x) % n
    j = (i + 1) % n
    return _lerp(keys[i], keys[j], x - int(x))


def _anim_params(anim: str, f: int, n: int) -> dict:
    t = f / max(1, n)
    ph = math.tau * t
    P = {"ph": ph, "breathe": math.sin(ph), "flap": 0.0, "wing_open": 0.38, "neck_up": 0.0, "head_pitch": 0.0,
         "jaw": 0.05, "fly": 0.0, "breath": 0.0, "wave": 1.0, "tail": 1.0, "chest": 0.0}
    if anim == "idle":
        P["wing_open"] = 0.40 + 0.05 * math.sin(ph)
        P["jaw"] = 0.04 + 0.04 * max(0.0, math.sin(ph))
        P["chest"] = 0.04 * math.sin(ph)
    elif anim == "fly":
        P.update(fly=1.0, flap=math.cos(ph), wing_open=0.86, jaw=0.06, wave=2.0, tail=1.4)
    elif anim == "roar":
        k = _interp_keys([0.15, 0.80, 1.0, 0.55], t)
        P.update(neck_up=0.11 * k, head_pitch=0.55 * k, jaw=0.95 * k, wing_open=0.45 + 0.42 * k, chest=0.07 * k, wave=1.3)
    elif anim == "breath":
        inhale = _interp_keys([0.4, 1.0, 0.0, 0.0, 0.0, 0.0], t)
        exhale = _interp_keys([0.0, 0.0, 0.55, 1.0, 0.85, 0.3], t)
        P.update(neck_up=-0.04 * inhale + 0.09 * exhale, head_pitch=0.35 * exhale - 0.2 * inhale, jaw=0.15 * inhale + 0.85 * exhale,
                 wing_open=0.45 + 0.25 * exhale, chest=0.09 * inhale, breath=exhale, wave=1.2)
    return P


# --------------------------------------------------------------------------- skeleton
def _variant(cfg: dict, seed: int) -> dict:
    c = dict(cfg)
    rng = random.Random(seed * 7919 + 13)
    for k in ("R", "neck_len", "tail_len", "wing_span", "horn_len", "head_r", "length", "torso"):
        if k in c and isinstance(c[k], (int, float)) and c[k]:
            c[k] = c[k] * rng.uniform(0.93, 1.07)
    c["_phase"] = rng.uniform(0, math.tau)
    c["_rng"] = seed
    return c


def _profile(s: float) -> float:
    return (0.62 + 0.38 * _smooth(0.0, 0.18, s)) * (1.0 - _smooth(0.5, 1.0, s)) ** 0.85 + 0.012


def _spine_walker(c: dict, P: dict) -> tuple[list[dict], float, float]:
    T, R, legh = c["torso"], c["R"], c["leg_h"]
    hb = legh + R * 0.8 + 0.006 * P["breathe"]
    if P["fly"]:
        hb += 0.24 + 0.03 * P["flap"]
    ph = P["ph"] + c["_phase"]
    nodes: list[dict] = []
    n_neck, n_torso, n_tail = 8, 6, 11
    rise = c["neck_rise"] + P["neck_up"]
    for i in range(n_neck):
        u = 1.0 - i / (n_neck - 1)
        z = T / 2 + c["neck_len"] * (u ** 0.9) * 0.95
        y = hb + rise * (u ** 1.3) + c["neck_arch"] * math.sin(math.pi * u) * 0.55
        x = 0.012 * math.sin(ph - u * 2.0) * P["wave"]
        nodes.append({"p": (x, y, z), "r": R * (0.80 - 0.36 * u), "kind": "head" if i == 0 else "neck"})
    for k in range(n_torso):
        z = T / 2 - T * k / (n_torso - 1)
        rr = R * (0.94 + 0.14 * math.sin(math.pi * k / (n_torso - 1))) * (1.0 + (0.05 + P["chest"]) * (1.0 if k < 3 else 0.0))
        nodes.append({"p": (0.0, hb + 0.008 * math.sin(ph + k * 0.5), z), "r": rr, "kind": "torso"})
    for j in range(1, n_tail + 1):
        v = j / n_tail
        z = -T / 2 - c["tail_len"] * v
        y = hb - (hb - R * 0.32) * min(1.0, v * 1.5)
        if P["fly"]:
            y = hb - 0.05 * v + 0.05 * math.sin(ph - v * 3.0)
        if c["tail_tip"] == "stinger":
            y += 0.16 * (v ** 3)
        x = 0.12 * c["tail_len"] * v * math.sin(ph * P["tail"] - v * 3.3) * P["tail"]
        nodes.append({"p": (x, y, z), "r": R * 0.74 * (1.0 - v) ** 0.9 + 0.012, "kind": "tail"})
    return nodes, hb, T


def _spine_serpent(c: dict, P: dict) -> tuple[list[dict], float, float]:
    N = 34
    L, R = c["length"], c["R"]
    ph = P["ph"] + c["_phase"]
    ground = c["kind"] == "serpent_ground"
    hover = c["hover"] + (0.03 * math.sin(ph) if not ground else 0.0)
    if P["fly"]:
        hover += 0.10
    nodes: list[dict] = []
    for i in range(N):
        s = i / (N - 1)
        z = L * (0.5 - s)
        env = 0.35 + 0.9 * (s ** 0.8)
        x = c["lat"] * math.sin(c["kx"] * s * math.tau - ph * P["wave"]) * env
        rr = R * _profile(s)
        if ground:
            y = rr * 0.95
        else:
            y = hover + c["vert"] * math.sin(c["ky"] * s * math.tau - ph * P["wave"] * 1.0) * (0.55 + 0.7 * s)
        kind = "head" if i == 0 else ("neck" if s < 0.12 else ("tail" if s > 0.55 else "torso"))
        nodes.append({"p": (x, y, z), "r": rr, "kind": kind})
    return nodes, hover, L


def _legs_walker(c: dict, P: dict, hb: float, T: float) -> list[dict]:
    legs = []
    R = c["R"]
    ph = P["ph"] + c["_phase"]
    l1, l2 = c["leg_h"] * 1.05, c["leg_h"] * 1.02
    specs = []
    if c["legs"] >= 4:
        specs += [(1, True), (-1, True)]
    specs += [(1, False), (-1, False)]
    for side, fore in specs:
        zr = T * (0.34 if fore else -0.34)
        root = (side * R * 0.78, hb - R * 0.25, zr)
        if P["fly"]:
            foot = (side * R * 0.55, hb - 0.16, zr - (0.02 if fore else 0.14))
        else:
            sh = 0.02 * math.sin(ph + (0 if fore else math.pi) + (0.7 if side < 0 else 0.0))
            foot = (side * R * (1.05 if fore else 1.12), 0.015, zr + (0.04 if fore else -0.02) + sh)
        knee, foot = _ik(root, foot, l1, l2, (0.0, 0.0, 1.0) if fore else (0.0, 0.0, 1.0))
        legs.append({"pts": [root, knee, foot], "radii": [R * (0.52 if fore else 0.62), R * 0.36, R * 0.28],
                     "side": side, "fore": fore, "claws": c["claws"]})
    return legs


def _legs_serpent(c: dict, P: dict, nodes: list[dict]) -> list[dict]:
    legs = []
    at = c.get("leg_at", 0.17)
    ats = list(at) if isinstance(at, (tuple, list)) else [at]
    n_per = 2
    ph = P["ph"] + c["_phase"]
    N = len(nodes)
    for li, a in enumerate(ats):
        idx = int(a * (N - 1))
        nd = nodes[idx]
        prev = nodes[max(0, idx - 1)]["p"]
        nxt = nodes[min(N - 1, idx + 1)]["p"]
        for side in (1, -1):
            r = nd["r"]
            root = _add(nd["p"], (side * r * 0.75, -r * 0.55, 0.0))
            reach = 0.13 if c["kind"] == "serpent_air" else 0.05
            sw = 0.05 * math.sin(ph + li * 1.7 + (0.8 if side < 0 else 0))
            foot = _add(root, (side * 0.06, -reach, sw))
            if c["kind"] == "serpent_ground":
                foot = (root[0] + side * 0.05, 0.012, root[2] + 0.02 + sw * 0.5)
            mid = _lerp3(root, foot, 0.5)
            mid = _add(mid, (side * 0.02, 0.0, 0.0))
            legs.append({"pts": [root, mid, foot], "radii": [r * 0.42, r * 0.30, r * 0.24], "side": side, "fore": li == 0, "claws": c["claws"]})
        _ = (prev, nxt, n_per)
    return legs


def _wing(c: dict, P: dict, side: int, root, hip, fingers: int = 4) -> dict:
    span = c["wing_span"]
    s_ = max(0.0, min(1.0, P["wing_open"]))
    fl = P["flap"]
    La, Lb = span * 0.27, span * 0.30
    out, up, back = (float(side), 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)
    elev_e = math.radians(_lerp(75, 25, s_) + 22 * fl)
    elev_w = math.radians(_lerp(42, 6, s_) + (48 if P["fly"] else 16) * fl)
    sweep_e = _lerp(0.34, 0.04, s_) * span
    sweep_w = _lerp(0.55, 0.10, s_) * span
    elbow = _add(_add(_add(root, _mul(out, La * math.cos(elev_e))), _mul(up, La * math.sin(elev_e))), _mul(back, sweep_e * 0.5))
    wrist = _add(_add(_add(elbow, _mul(out, Lb * math.cos(elev_w))), _mul(up, Lb * math.sin(elev_w))), _mul(back, sweep_w * 0.5))
    tips = []
    psi_open = [-8.0, 22.0, 50.0, 76.0, 92.0][:fingers]
    lens = [0.50, 0.50, 0.44, 0.34, 0.26][:fingers]
    for j in range(fingers):
        psi = math.radians(_lerp(psi_open[j], 86.0, (1.0 - s_) * 0.78))
        droop = math.radians(-8 - 22 * j + (-24 * fl if P["fly"] else 0))
        ef = elev_w + droop * (0.55 + 0.08 * j)
        ln = span * lens[j] * _lerp(0.64, 1.0, s_)
        d = (side * math.cos(psi) * math.cos(ef), math.sin(ef), -math.sin(psi) * math.cos(ef))
        tips.append(_add(wrist, _mul(d, ln)))
    return {"root": root, "elbow": elbow, "wrist": wrist, "tips": tips, "hip": hip, "side": side}


def _head_frame(nodes: list[dict], c: dict, P: dict) -> dict:
    C = nodes[0]["p"]
    ref = nodes[min(3, len(nodes) - 1)]["p"]
    d = _norm(_sub(C, ref))
    d = _norm(_add(d, (0.0, c.get("head_pitch", -0.2) + P["head_pitch"], 0.0)))
    up = _norm(_sub((0.0, 1.0, 0.0), _mul(d, d[1])))
    right = _norm(_cross(up, d))
    return {"C": C, "dir": d, "up": up, "right": right, "hr": c["head_r"], "snout": c["snout"]}


def _horn_curve(base, h: dict, side: float, length: float, sweep: float, rise: float, flare: float, n: int = 7, hook: float = 0.0):
    pts = []
    for i in range(n):
        t = i / (n - 1)
        p = _add(base, _mul(h["dir"], -sweep * length * t + hook * length * (t ** 2)))
        p = _add(p, _mul(h["up"], length * rise * t * (1.0 - 0.35 * t)))
        p = _add(p, _mul(h["right"], side * length * flare * t))
        pts.append(p)
    return pts


def _skeleton(c: dict, P: dict) -> dict:
    kind = c["kind"]
    if kind == "walker":
        nodes, hb, T = _spine_walker(c, P)
        legs = _legs_walker(c, P, hb, T)
    else:
        nodes, hb, T = _spine_serpent(c, P)
        legs = _legs_serpent(c, P, nodes) if c["legs"] else []

    head = _head_frame(nodes, c, P)
    hr = head["hr"]
    sk: dict = {"nodes": nodes, "legs": legs, "wings": [], "horns": [], "antlers": [], "whiskers": [], "mane": [],
                "head": head, "pearl": None, "hb": hb, "P": P}

    # wings
    if c["wings"]:
        N = len(nodes)
        if kind == "walker":
            ridx = next(i for i, nd in enumerate(nodes) if nd["kind"] == "torso")
            ridx += 1
            hipn = nodes[min(N - 1, ridx + 3)]["p"]
        else:
            ridx = int(c.get("wing_at", 0.27) * (N - 1))
            hipn = nodes[min(N - 1, ridx + 4)]["p"]
        rn = nodes[ridx]
        for side in (1, -1):
            root = _add(rn["p"], (side * rn["r"] * 0.55, rn["r"] * 0.80, 0.0))
            hip = _add(hipn, (side * rn["r"] * 0.35, rn["r"] * 0.10, 0.0))
            sk["wings"].append(_wing(c, P, side, root, hip, 4 if kind == "walker" else 4))

    # horns / antlers / whiskers / mane
    style = c.get("horns", "none")
    C, d, up, right = head["C"], head["dir"], head["up"], head["right"]
    hl = c.get("horn_len", 0.15)
    base_top = _add(_add(C, _mul(up, hr * 0.78)), _mul(d, -hr * 0.30))
    for side in (1, -1):
        b = _add(base_top, _mul(right, side * hr * 0.55))
        if style == "swept":
            sk["horns"].append({"pts": _horn_curve(b, head, side, hl, 0.95, 0.55, 0.30), "radii": [hr * 0.30, hr * 0.05]})
            cheek = _add(_add(C, _mul(right, side * hr * 0.85)), _mul(d, -hr * 0.2))
            sk["horns"].append({"pts": [cheek, _add(cheek, _add(_mul(right, side * hr * 0.6), _mul(d, -hr * 0.9)))], "radii": [hr * 0.16, hr * 0.03]})
        elif style == "short":
            sk["horns"].append({"pts": _horn_curve(b, head, side, hl, 0.7, 0.7, 0.2, n=5), "radii": [hr * 0.24, hr * 0.04]})
        elif style == "brow":
            bb = _add(_add(C, _mul(up, hr * 0.55)), _add(_mul(d, hr * 0.15), _mul(right, side * hr * 0.6)))
            sk["horns"].append({"pts": _horn_curve(bb, head, side, hl, -0.4, 0.45, 0.45, n=5, hook=0.3), "radii": [hr * 0.30, hr * 0.05]})
        elif style == "curved":
            sk["horns"].append({"pts": _horn_curve(b, head, side, hl, 0.8, 0.8, 0.25, n=6, hook=0.25), "radii": [hr * 0.22, hr * 0.04]})
        elif style == "antlers":
            beam = _horn_curve(b, head, side, hl, 0.85, 0.85, 0.38, n=7)
            sk["antlers"].append({"pts": beam, "radii": [hr * 0.18, hr * 0.06]})
            for ti, tt in enumerate((0.34, 0.58, 0.82)):
                i0 = int(tt * (len(beam) - 1))
                p0 = beam[i0]
                tine = [p0, _add(p0, _add(_mul(up, hl * 0.22), _mul(d, hl * (0.05 + 0.04 * ti)))),
                        _add(p0, _add(_mul(up, hl * 0.40), _mul(d, hl * (0.16 + 0.05 * ti))))]
                sk["antlers"].append({"pts": tine, "radii": [hr * 0.10, hr * 0.03]})

    wh = c.get("whiskers", 0)
    ph = P["ph"] + c["_phase"]
    for wi in range(wh):
        for side in (1, -1):
            S0 = _add(_add(C, _mul(d, c["snout"] * 0.86)), _mul(right, side * hr * 0.42))
            pts = []
            for i in range(8):
                t = i / 7
                wv = math.sin(ph * P["wave"] - t * 5.0) * 0.05 * t
                pts.append(_add(_add(_add(S0, _mul(right, side * (0.10 + 0.05 * wi) * t)), _mul(d, -0.34 * t * (1 + wi * 0.25))),
                                _add(_mul(up, -0.07 * t + wv), _mul(right, wv * side))))
            sk["whiskers"].append({"pts": pts})
    if c.get("beard"):
        S0 = _add(_add(C, _mul(d, c["snout"] * 0.6)), _mul(up, -hr * 0.5))
        pts = [_add(S0, (0.0, -0.05 * t / 1.0 - 0.0, 0.0)) for t in range(0)]
        pts = []
        for i in range(6):
            t = i / 5
            pts.append(_add(_add(S0, _mul(up, -0.10 * t)), _mul(d, -0.10 * t + 0.02 * math.sin(ph - t * 4))))
        sk["whiskers"].append({"pts": pts})
    if c.get("mane"):
        N = len(nodes)
        for i in range(2, int(N * 0.5), 2):
            nd = nodes[i]
            up_v = (0.0, 1.0, 0.0)
            base = _add(nd["p"], _mul(up_v, nd["r"] * 0.9))
            nxt = nodes[min(N - 1, i + 2)]["p"]
            tdir = _norm(_sub(nxt, nd["p"]))
            wv = math.sin(ph * P["wave"] - i * 0.55) * 0.03
            tip = _add(_add(base, _mul(up_v, 0.08 + 0.02 * math.sin(i))), _add(_mul(tdir, 0.10), (wv, wv, 0.0)))
            sk["mane"].append({"base": base, "tip": tip, "tdir": tdir})
    if c.get("pearl"):
        sk["pearl"] = _add(_add(C, _mul(d, c["snout"] + 0.16)), _mul(up, -0.02 + 0.01 * math.sin(ph)))
    return sk


def _extent_points(sk: dict) -> list[tuple[tuple[float, float, float], float]]:
    pts = [(nd["p"], nd["r"] + 0.02) for nd in sk["nodes"]]
    # Include ground shadow projection & tail tip ornaments so no archetype bleeds or oversizes
    for nd in sk["nodes"][::3]:
        pts.append(((nd["p"][0], 0.0, nd["p"][2]), 0.045))
    if len(sk["nodes"]) >= 3:
        tail_p = sk["nodes"][-1]["p"]
        tail_d = _norm(_sub(tail_p, sk["nodes"][-3]["p"]))
        pts.append((_add(tail_p, _mul(tail_d, 0.16)), 0.06))
    for lg in sk["legs"]:
        pts += [(p, 0.045) for p in lg["pts"]]
    for w in sk["wings"]:
        pts += [(w["root"], 0.02), (w["elbow"], 0.02), (w["wrist"], 0.02)] + [(t, 0.02) for t in w["tips"]]
    for grp in ("horns", "antlers", "whiskers"):
        for h in sk[grp]:
            pts += [(p, 0.02) for p in h["pts"]]
    for m in sk["mane"]:
        pts.append((m["tip"], 0.02))
    h = sk["head"]
    pts.append((_add(h["C"], _mul(h["dir"], h["snout"])), h["hr"] * 0.6))
    pts.append((h["C"], h["hr"] * 1.1))
    if sk["pearl"]:
        pts.append((sk["pearl"], 0.085))
    return pts


def _make_cam(c: dict, cell: int, body_px: int) -> tuple[float, float, float]:
    """Constant scale & anchor per archetype so all anims/dirs fit the cell and the max extent is ~body_px."""
    ref = [_anim_params("idle", 0, 4), _anim_params("fly", 0, 6), _anim_params("fly", 3, 6), _anim_params("roar", 2, 4), _anim_params("breath", 3, 6)]
    ext = []
    for P in ref:
        pts = _extent_points(_skeleton(c, P))
        for d in range(8):
            xs, ys = [], []
            for q, r in pts:
                sx, sy, _ = _proj(q, d)
                xs += [sx - r, sx + r]
                ys += [sy - r, sy + r]
            ext.append((d, min(xs), max(xs), min(ys), max(ys)))
    per_dir = max(max(e[2] - e[1], e[4] - e[3]) for e in ext)
    s = max(10.0, (body_px - 6) / max(1e-6, per_dir))
    ux0, ux1 = min(e[1] for e in ext), max(e[2] for e in ext)
    uy0, uy1 = min(e[3] for e in ext), max(e[4] for e in ext)
    dim = max(ux1 - ux0, uy1 - uy0) * s
    if dim > cell - 14:
        s *= (cell - 14) / dim
    ax = cell / 2.0 - s * (ux0 + ux1) / 2.0
    ay = cell / 2.0 - s * (uy0 + uy1) / 2.0
    return s, ax, ay


# --------------------------------------------------------------------------- 2D drawing
def _resample(pts: list[tuple[float, float]], radii: list[float], step: float = 1.0):
    out = []
    acc = 0.0
    lt = (1.0, 0.0)
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        seg = math.hypot(dx, dy)
        n = max(1, int(seg / step))
        tx, ty = (dx / seg, dy / seg) if seg > 1e-6 else lt
        lt = (tx, ty)
        for k in range(n):
            t = k / n
            out.append((x0 + dx * t, y0 + dy * t, radii[i] + (radii[i + 1] - radii[i]) * t, acc + seg * t, tx, ty))
        acc += seg
    x, y = pts[-1]
    out.append((x, y, radii[-1], acc, lt[0], lt[1]))
    return out


def _tube(img: Image.Image, samples, ramp: list[str]) -> None:
    d = ImageDraw.Draw(img)
    cols = [_rgba(h) for h in ramp]
    while len(cols) < 4:
        cols.append(cols[-1])
    for k in range(4):
        for (x, y, r, *_rest) in samples:
            r = max(0.7, r)
            if k == 0:
                rad, off, col = r, (0.0, 0.0), (cols[0] if r >= 2.0 else cols[1])
            elif k == 1:
                if r < 2.0:
                    continue
                rad, off, col = 0.84 * r, (-0.10 * r, -0.14 * r), cols[1]
            elif k == 2:
                if r < 3.2:
                    continue
                rad, off, col = 0.55 * r, (-0.22 * r, -0.28 * r), cols[2]
            else:
                if r < 4.6:
                    continue
                rad, off, col = 0.22 * r, (-0.33 * r, -0.40 * r), cols[3]
            cx, cy = x + off[0], y + off[1]
            d.ellipse([int(round(cx - rad)), int(round(cy - rad)), int(round(cx + rad)), int(round(cy + rad))], fill=col)


def _line_tube(img: Image.Image, pts2, radii, ramp: list[str]) -> None:
    """Thin strokes (horns tips, antlers, whiskers): width by radius, mid tone + light core."""
    d = ImageDraw.Draw(img)
    for i in range(len(pts2) - 1):
        r = (radii[i] + radii[i + 1]) * 0.5
        w = max(1, int(round(r * 2.0)))
        d.line([pts2[i], pts2[i + 1]], fill=_rgba(ramp[1]), width=w)
        if w >= 3:
            d.line([(pts2[i][0] - 0.6, pts2[i][1] - 0.6), (pts2[i + 1][0] - 0.6, pts2[i + 1][1] - 0.6)], fill=_rgba(ramp[2]), width=max(1, w - 2))


def _poly_mask(size: tuple[int, int], poly) -> Image.Image:
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon([(float(x), float(y)) for x, y in poly], fill=255)
    return m


def _outline(img: Image.Image, color: tuple[int, int, int, int]) -> Image.Image:
    """Crisp 1px 4-connected outline with strict canvas-border clamping (zero toroidal wrap)."""
    w, h = img.size
    a = img.getchannel("A").point(lambda v: 255 if v > 0 else 0)
    grown = a.copy()
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        shifted = Image.new("L", (w, h), 0)
        sx0 = max(0, -dx)
        sy0 = max(0, -dy)
        sx1 = min(w, w - dx)
        sy1 = min(h, h - dy)
        if sx1 > sx0 and sy1 > sy0:
            shifted.paste(a.crop((sx0, sy0, sx1, sy1)), (max(0, dx), max(0, dy)))
        grown = ImageChops.lighter(grown, shifted)
    edge = ImageChops.subtract(grown, a)
    out = img.copy()
    out.paste(Image.new("RGBA", img.size, color), (0, 0), edge)
    return out


def _put(px, w: int, h: int, x: float, y: float, col, only_inside: bool = True) -> None:
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < w and 0 <= iy < h and (not only_inside or px[ix, iy][3] > 0):
        px[ix, iy] = col


def _marks(img: Image.Image, samples, pattern: str, body: list[str], accent: list[str], seed: int) -> None:
    px = img.load()
    w, h = img.size
    dark, light, mid = _rgba(body[0]), _rgba(body[2]), _rgba(body[1])
    a0, a1, a2 = _rgba(accent[0]), _rgba(accent[1]), _rgba(accent[2])
    prev = -1.0
    for (x, y, r, arc, tx, ty) in samples:
        if r < 2.4:
            prev = arc
            continue
        nx, ny = -ty, tx
        if pattern == "imbricate":
            row = int(arc // 3.0)
            if row != int(prev // 3.0) and prev >= 0:
                for j in range(-8, 9):
                    lat = (j + 0.5 * (row % 2)) * 3.0
                    if abs(lat) <= 0.85 * r:
                        _put(px, w, h, x + nx * lat, y + ny * lat, dark)
                        _put(px, w, h, x + nx * lat - 1, y + ny * lat - 1, light)
        elif pattern == "ridged_plate":
            row = int(arc // 5.0)
            if row != int(prev // 5.0) and prev >= 0:
                for k in range(-int(r * 0.9), int(r * 0.9) + 1):
                    _put(px, w, h, x + nx * k, y + ny * k, dark)
                    if abs(k) < r * 0.7:
                        _put(px, w, h, x + nx * k - 1, y + ny * k - 1, light)
        elif pattern == "carp_81":
            row = int(arc // 4.0)
            if row != int(prev // 4.0) and prev >= 0:
                for j in range(-6, 7):
                    lat = (j + 0.5 * (row % 2)) * 4.0
                    if abs(lat) <= 0.82 * r:
                        cx, cy = x + nx * lat, y + ny * lat
                        for ox, oy in ((-1, 0), (1, 0), (0, 1)):
                            _put(px, w, h, cx + ox, cy + oy, dark)
                        _put(px, w, h, cx, cy, light)
                        _put(px, w, h, cx - 1, cy - 1, _rgba(body[3]))
        elif pattern == "feather_scale":
            row = int(arc // 3.0)
            if row != int(prev // 3.0) and prev >= 0:
                for j in range(-8, 9):
                    lat = (j + 0.5 * (row % 2)) * 3.0
                    if abs(lat) <= 0.85 * r:
                        for i in range(3):
                            _put(px, w, h, x + nx * lat + tx * i, y + ny * lat + ty * i, light if i == 0 else (mid if i == 1 else dark))
        elif pattern == "stripe_tiger":
            row = int(arc // 7.0)
            if row != int(prev // 7.0) and prev >= 0 and (row * 7 + seed) % 5 != 0:
                jag = ((row * 13 + seed) % 3) - 1
                for k in range(-int(r * 0.95), int(r * 0.95) + 1):
                    jj = jag if abs(k) % 4 < 2 else -jag
                    _put(px, w, h, x + nx * k + tx * jj, y + ny * k + ty * jj, dark)
                    _put(px, w, h, x + nx * k + tx * (jj + 1), y + ny * k + ty * (jj + 1), dark)
        elif pattern == "spotted_leopard":
            row = int(arc // 5.0)
            if row != int(prev // 5.0) and prev >= 0:
                rr = random.Random(row * 977 + seed)
                for _ in range(2):
                    lat = rr.uniform(-0.75, 0.75) * r
                    cx, cy = x + nx * lat, y + ny * lat
                    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        _put(px, w, h, cx + ox, cy + oy, dark)
                    _put(px, w, h, cx, cy, a1)
        elif pattern == "marbled_storm":
            for k in range(-int(r * 0.9), int(r * 0.9) + 1, 2):
                v = math.sin(arc * 0.31 + k * 0.9 + seed)
                if v > 0.62:
                    _put(px, w, h, x + nx * k, y + ny * k, dark if v < 0.88 else light)
        elif pattern == "ember_cracks":
            lat = 0.5 * r * math.sin(arc * 0.21 + seed)
            if math.sin(arc * 0.07 + seed) > -0.2:
                _put(px, w, h, x + nx * lat, y + ny * lat, a1)
                if math.sin(arc * 0.9) > 0.3:
                    _put(px, w, h, x + nx * lat + 1, y + ny * lat, a2)
                _put(px, w, h, x + nx * (lat - 1), y + ny * (lat - 1), a0)
            if math.sin(arc * 0.53 + seed) > 0.93:
                for k in range(-2, 3):
                    _put(px, w, h, x + nx * (lat + k), y + ny * (lat + k), a1)
        prev = arc


def _belly(img: Image.Image, samples, belly: list[str], down=(0.0, 1.0)) -> None:
    w, h = img.size
    alpha = img.getchannel("A").point(lambda v: 255 if v > 0 else 0)
    band = Image.new("L", (w, h), 0)
    hi = Image.new("L", (w, h), 0)
    bd, hd = ImageDraw.Draw(band), ImageDraw.Draw(hi)
    lines = Image.new("L", (w, h), 0)
    ld = ImageDraw.Draw(lines)
    prev = -1.0
    for (x, y, r, arc, tx, ty) in samples:
        if r < 2.2:
            continue
        cx, cy = x + down[0] * r * 0.44, y + down[1] * r * 0.44
        rr = r * 0.52
        bd.ellipse([int(round(cx - rr)), int(round(cy - rr)), int(round(cx + rr)), int(round(cy + rr))], fill=255)
        hx, hy = cx - r * 0.06, cy - r * 0.10
        rh = r * 0.28
        hd.ellipse([int(round(hx - rh)), int(round(hy - rh)), int(round(hx + rh)), int(round(hy + rh))], fill=255)
        if int(arc // 4.0) != int(prev // 4.0) and prev >= 0:
            ld.line([(x + down[0] * r * 0.10, y + down[1] * r * 0.10), (x + down[0] * r * 0.85, y + down[1] * r * 0.85)], fill=255, width=1)
        prev = arc
    band = ImageChops.multiply(band, alpha)
    hi = ImageChops.multiply(ImageChops.multiply(hi, band), alpha)
    lines = ImageChops.multiply(lines, band)
    img.paste(Image.new("RGBA", (w, h), _rgba(belly[1])), (0, 0), band)
    img.paste(Image.new("RGBA", (w, h), _rgba(belly[2])), (0, 0), hi)
    img.paste(Image.new("RGBA", (w, h), _rgba(belly[0])), (0, 0), lines)


def _tri(img: Image.Image, poly, col) -> None:
    ImageDraw.Draw(img).polygon([(float(x), float(y)) for x, y in poly], fill=col)


def _spikes(img: Image.Image, samples, style: str, horn: list[str], accent: list[str], start_arc: float) -> None:
    if style == "none":
        return
    step = 6.0 if style != "plates" else 8.0
    prev = -1.0
    total = samples[-1][3] if samples else 1.0
    for (x, y, r, arc, tx, ty) in samples:
        if arc < start_arc or r < 2.4:
            prev = arc
            continue
        if int(arc // step) != int(prev // step) and prev >= 0:
            hgt = max(2.0, min(8.0, r * (0.62 if style == "spikes" else 0.42))) * (1.0 - 0.4 * arc / max(total, 1))
            bx, by = x, y - r * 0.92
            if style == "plates":
                _tri(img, [(bx - 2.2, by + 1), (bx + 2.2, by + 1), (bx + tx * 1.5, by - hgt * 0.85)], _rgba(horn[1]))
                _put(img.load(), img.width, img.height, bx, by - hgt * 0.6, _rgba(horn[2]), only_inside=False)
            else:
                tip = (bx + tx * hgt * 0.5, by - hgt)
                _tri(img, [(bx - 1.8, by + 1), (bx + 1.8, by + 1), tip], _rgba(horn[1]))
                _put(img.load(), img.width, img.height, bx - 0.5, by - hgt * 0.45, _rgba(horn[2]), only_inside=False)
        prev = arc


def _claws(img: Image.Image, foot: tuple[float, float], n: int, side: int, scale: float, horn: list[str], down: bool = True) -> None:
    if n <= 0:
        return
    d = ImageDraw.Draw(img)
    spread = 1.35
    for i in range(n):
        a = math.pi / 2 + (i - (n - 1) / 2.0) * (spread / max(1, n - 1 if n > 1 else 1)) * 1.0 + side * 0.15
        ln = max(2.5, 5.0 * scale)
        tx, ty = foot[0] + math.cos(a) * ln, foot[1] + math.sin(a) * ln
        d.line([(foot[0], foot[1]), (tx, ty)], fill=_rgba(horn[1]), width=1)
        d.point((int(round(tx)), int(round(ty))), fill=_rgba(horn[2]))


def _draw_wing(img: Image.Image, cam: _Cam, w: dict, th: dict, kind: str) -> None:
    mem = th["membrane"]
    horn = th["horn"]
    size = img.size
    root, elbow, wrist = cam.xy(w["root"]), cam.xy(w["elbow"]), cam.xy(w["wrist"])
    tips = [cam.xy(t) for t in w["tips"]]
    hip = cam.xy(w["hip"])
    poly = [root, elbow, wrist]
    for i, t in enumerate(tips):
        poly.append(t)
        if i < len(tips) - 1:
            n = tips[i + 1]
            mid = ((t[0] + n[0]) * 0.5, (t[1] + n[1]) * 0.5)
            poly.append((mid[0] + (wrist[0] - mid[0]) * 0.30, mid[1] + (wrist[1] - mid[1]) * 0.30))
    poly.append(hip)
    m = _poly_mask(size, poly)
    img.paste(Image.new("RGBA", size, _rgba(mem[1])), (0, 0), m)
    d = ImageDraw.Draw(img)
    # panel shading: darker near the body, checker highlight near the fingers
    inner = _poly_mask(size, [root, wrist, tips[len(tips) // 2], hip])
    img.paste(Image.new("RGBA", size, _rgba(mem[0])), (0, 0), ImageChops.multiply(inner, m))
    chk = Image.new("L", size, 0)
    cp = chk.load()
    for yy in range(size[1]):
        for xx in range(yy & 1, size[0], 2):
            cp[xx, yy] = 255
    hl = _poly_mask(size, [wrist] + tips + [((tips[0][0] + wrist[0]) * 0.5, (tips[0][1] + wrist[1]) * 0.5)])
    hl = ImageChops.multiply(ImageChops.multiply(hl, m), chk)
    img.paste(Image.new("RGBA", size, _rgba(mem[2])), (0, 0), hl)
    # bones: arm + fingers
    for a, b, wd in ((root, elbow, 3), (elbow, wrist, 3)):
        d.line([a, b], fill=_rgba(horn[0]), width=wd + 1)
        d.line([a, b], fill=_rgba(horn[1]), width=wd)
        d.line([(a[0] - 0.6, a[1] - 0.6), (b[0] - 0.6, b[1] - 0.6)], fill=_rgba(horn[2]), width=1)
    for t in tips:
        d.line([wrist, t], fill=_rgba(horn[0]), width=2)
        d.line([wrist, t], fill=_rgba(horn[1]), width=1)
    d.ellipse([wrist[0] - 2, wrist[1] - 2, wrist[0] + 2, wrist[1] + 2], fill=_rgba(horn[1]))
    if kind == "walker":
        tx, ty = wrist[0] + (wrist[0] - elbow[0]) * 0.05, wrist[1] - 5
        d.polygon([(wrist[0] - 1, wrist[1]), (wrist[0] + 2, wrist[1]), (tx + 1, ty)], fill=_rgba(horn[2]))


def _group_z(cam: _Cam, pts3) -> float:
    return sum(cam.p(p)[2] for p in pts3) / max(1, len(pts3))


def _draw_fx(img: Image.Image, mouth: tuple[float, float], axis: tuple[float, float], length: float, spread: float,
             fx: list[str], style: str, strength: float, seed: int) -> None:
    if strength <= 0.05:
        return
    w, h = img.size
    px = img.load()
    ax, ay = axis
    nx, ny = -ay, ax
    cols = [_rgba(c) for c in fx]
    L = length * strength
    x0, y0 = int(max(0, min(w, mouth[0] - L - 6))), int(max(0, min(h, mouth[1] - L - 6)))
    x1, y1 = int(max(0, min(w, mouth[0] + L + 6))), int(max(0, min(h, mouth[1] + L + 6)))
    for y in range(y0, y1):
        for x in range(x0, x1):
            dx, dy = x - mouth[0], y - mouth[1]
            u = dx * ax + dy * ay
            if u < 0 or u > L:
                continue
            v = dx * nx + dy * ny
            half = 1.5 + spread * u
            if abs(v) > half:
                continue
            t = u / L
            core = 1.0 - abs(v) / half
            val = (1.0 - t) * 0.75 + core * 0.55 - 0.18
            if style == "flame":
                val += 0.18 * math.sin(u * 0.55 + seed) * core
            thr = _BAYER[y & 3][x & 3]
            if val > thr + 0.70:
                px[x, y] = cols[3]
            elif val > thr + 0.42:
                px[x, y] = cols[2]
            elif val > thr + 0.16:
                px[x, y] = cols[1]
            elif val > thr - 0.05 and t > 0.4:
                px[x, y] = cols[0]
    rng = random.Random(seed * 31 + 7)
    for _ in range(int(7 * strength)):
        u = rng.uniform(0.25, 1.0) * L
        v = rng.uniform(-1, 1) * (1.5 + spread * u) * 0.9
        x, y = mouth[0] + ax * u + nx * v, mouth[1] + ay * u + ny * v
        if style == "frost":
            for ox, oy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                _put(px, w, h, x + ox, y + oy, cols[2] if (ox or oy) else cols[3], only_inside=False)
        elif style == "storm":
            for k in range(4):
                _put(px, w, h, x + k * ax * 2 + (k % 2), y + k * ay * 2, cols[3] if k % 2 else cols[2], only_inside=False)
        elif style == "venom":
            for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                _put(px, w, h, x + ox, y + oy, cols[2] if not (ox and oy) else cols[1], only_inside=False)
        else:
            _put(px, w, h, x, y, cols[3], only_inside=False)
            _put(px, w, h, x, y - 1, cols[2], only_inside=False)


def _render_cell(c: dict, th: dict, pattern: str, anim: str, f: int, n: int, d: int, cam_params: tuple[float, float, float], cell: int):
    s, ax, ay = cam_params
    cam = _Cam(s, ax, ay, d)
    P = _anim_params(anim, f, n)
    sk = _skeleton(c, P)
    size = (cell, cell)
    out_c = _rgba(th["outline"])
    groups: list[dict] = []
    nodes = sk["nodes"]
    body_ramp, belly, accent, horn = th["body"], th["belly"], th["accent"], th["horn"]
    seed = c["_rng"]

    # ----- trunk (neck + torso + tail) -----
    trunk_nodes = [nd for nd in nodes if nd["kind"] != "head"]
    chunk = 7 if c["kind"] != "walker" else len(trunk_nodes)
    chunks = []
    if c["kind"] == "walker":
        chunks.append(trunk_nodes)
    else:
        step = max(2, chunk - 2)
        for i in range(0, len(trunk_nodes) - 1, step):
            chunks.append(trunk_nodes[i:i + chunk])
    trunk_z = _group_z(cam, [nd["p"] for nd in trunk_nodes if nd["kind"] == "torso"] or [nd["p"] for nd in trunk_nodes])
    chunk_parts: list[tuple[float, Image.Image]] = []
    for ci, ch in enumerate(chunks):
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        pts2 = [cam.xy(nd["p"]) for nd in ch]
        rad = [max(0.8, nd["r"] * s) for nd in ch]
        samples = _resample(pts2, rad, 1.0)
        _tube(img, samples, body_ramp)
        _belly(img, samples, belly)
        _marks(img, samples, pattern, body_ramp, accent, seed)
        if ci == 0 or c["kind"] == "walker":
            _spikes(img, samples, c.get("ridge", "none"), horn, accent, 6.0)
        chunk_parts.append((_group_z(cam, [nd["p"] for nd in ch]), img))
    # Merge serpent chunks in ascending Z BEFORE outlining so there are zero segmented caterpillar rings
    chunk_parts.sort(key=lambda it: it[0])
    trunk_merged = Image.new("RGBA", size, (0, 0, 0, 0))
    for _, cimg in chunk_parts:
        trunk_merged.alpha_composite(cimg)
    groups.append({"name": "trunk", "img": trunk_merged, "z": trunk_z, "role": "trunk"})
    # tail tip ornament
    tip_style = c.get("tail_tip", "blunt")
    last = trunk_nodes[-1]
    prevn = trunk_nodes[-3]
    tp, pp = cam.xy(last["p"]), cam.xy(prevn["p"])
    tl = math.hypot(tp[0] - pp[0], tp[1] - pp[1]) or 1.0
    tx, ty = (tp[0] - pp[0]) / tl, (tp[1] - pp[1]) / tl
    nx, ny = -ty, tx
    timg = Image.new("RGBA", size, (0, 0, 0, 0))
    if tip_style == "spade":
        _tri(timg, [(tp[0] + tx * 2, tp[1] + ty * 2), (tp[0] + tx * 7 + nx * 5, tp[1] + ty * 7 + ny * 5), (tp[0] + tx * 13, tp[1] + ty * 13), (tp[0] + tx * 7 - nx * 5, tp[1] + ty * 7 - ny * 5)], _rgba(horn[1]))
        _tri(timg, [(tp[0] + tx * 4, tp[1] + ty * 4), (tp[0] + tx * 8 + nx * 2, tp[1] + ty * 8 + ny * 2), (tp[0] + tx * 11, tp[1] + ty * 11)], _rgba(horn[2]))
    elif tip_style in ("stinger", "barb"):
        pts = [(tp[0] + tx * k * 1.6 + nx * (k * k) * 0.09 * (1 if tip_style == "stinger" else -1), tp[1] + ty * k * 1.6 + ny * (k * k) * 0.09) for k in range(7)]
        _line_tube(timg, pts, [2.2, 2.0, 1.8, 1.5, 1.2, 0.9, 0.6], horn)
    elif tip_style == "club":
        _tube(timg, [(tp[0] + tx * 4, tp[1] + ty * 4, 6.0, 0, tx, ty), (tp[0] + tx * 8, tp[1] + ty * 8, 5.0, 1, tx, ty)], horn)
        for k in (-1, 1):
            _tri(timg, [(tp[0] + tx * 6 + nx * 4 * k, tp[1] + ty * 6 + ny * 4 * k), (tp[0] + tx * 6 + nx * 9 * k, tp[1] + ty * 6 + ny * 9 * k - 1), (tp[0] + tx * 9 + nx * 4 * k, tp[1] + ty * 9 + ny * 4 * k)], _rgba(horn[2]))
    elif tip_style == "flame":
        wv = math.sin(P["ph"] + seed)
        for k, (lk, wd) in enumerate(((16, 3.6), (12, 2.8), (9, 2.0))):
            off = (k - 1) * 3.0 + wv * 2
            _tri(timg, [(tp[0] - nx * wd + tx, tp[1] - ny * wd + ty), (tp[0] + nx * wd + tx, tp[1] + ny * wd + ty),
                        (tp[0] + tx * lk + nx * off, tp[1] + ty * lk + ny * off)], _rgba(accent[1] if k != 1 else accent[2]))
    if timg.getbbox():
        groups.append({"name": "tail_tip", "img": timg, "z": _group_z(cam, [last["p"]]) + 0.001, "role": "trunk"})

    # ----- mane -----
    if sk["mane"]:
        mimg = Image.new("RGBA", size, (0, 0, 0, 0))
        for m in sk["mane"]:
            b, t = cam.xy(m["base"]), cam.xy(m["tip"])
            ln = math.hypot(t[0] - b[0], t[1] - b[1]) or 1.0
            px_, py_ = -(t[1] - b[1]) / ln, (t[0] - b[0]) / ln
            _tri(mimg, [(b[0] - px_ * 2.6, b[1] - py_ * 2.6), (b[0] + px_ * 2.6, b[1] + py_ * 2.6), t], _rgba(accent[1]))
            _tri(mimg, [(b[0] - px_ * 1.2, b[1] - py_ * 1.2 - 1), (b[0] + px_ * 1.2, b[1] + py_ * 1.2 - 1), ((b[0] + t[0]) * 0.5 + 1, (b[1] + t[1]) * 0.5)], _rgba(accent[2]))
        groups.append({"name": "mane", "img": mimg, "z": trunk_z + 0.02, "role": "trunk"})

    # ----- legs -----
    for lg in sk["legs"]:
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        pts2 = [cam.xy(p) for p in lg["pts"]]
        rad = [max(1.0, r * s) for r in lg["radii"]]
        samples = _resample(pts2, rad, 1.0)
        _tube(img, samples, body_ramp)
        _marks(img, samples, "imbricate" if pattern not in ("ridged_plate",) else pattern, body_ramp, accent, seed)
        foot = pts2[-1]
        _claws(img, foot, lg["claws"], lg["side"], max(0.8, s / 90.0), horn)
        groups.append({"name": "leg", "img": img, "z": _group_z(cam, lg["pts"]), "role": "leg"})

    # ----- wings -----
    for w in sk["wings"]:
        img = Image.new("RGBA", size, (0, 0, 0, 0))
        _draw_wing(img, cam, w, th, c["kind"])
        groups.append({"name": "wing", "img": img, "z": _group_z(cam, [w["wrist"], w["root"]] + w["tips"][:2]), "role": "wing"})

    # ----- head -----
    H = sk["head"]
    hr_px = H["hr"] * s
    Cp = cam.xy(H["C"])
    dirv, upv, rightv = H["dir"], H["up"], H["right"]
    Sv = _add(H["C"], _mul(dirv, H["snout"]))
    hinge = _add(_add(H["C"], _mul(dirv, -H["hr"] * 0.2)), _mul(upv, -H["hr"] * 0.25))
    ja = P["jaw"] * 0.85
    jdir = _norm(_add(_mul(dirv, math.cos(ja)), _mul(upv, -math.sin(ja))))
    jlen = H["snout"] * 0.92 + H["hr"] * 0.2
    Jv = _add(hinge, _mul(jdir, jlen))
    himg = Image.new("RGBA", size, (0, 0, 0, 0))
    head_z = _group_z(cam, [H["C"], Sv])
    # lower jaw first
    jaw_pts = [cam.xy(hinge), cam.xy(_lerp3(hinge, Jv, 0.5)), cam.xy(Jv)]
    _tube(himg, _resample(jaw_pts, [hr_px * 0.52, hr_px * 0.40, hr_px * 0.26], 1.0), body_ramp)
    # mouth interior
    if P["jaw"] > 0.18:
        up_lip = cam.xy(_add(_lerp3(H["C"], Sv, 0.5), _mul(upv, -H["hr"] * 0.30)))
        s_low = cam.xy(_add(Sv, _mul(upv, -H["hr"] * 0.22)))
        mouth = [cam.xy(hinge), up_lip, s_low, cam.xy(Jv)]
        ImageDraw.Draw(himg).polygon(mouth, fill=_rgba(_MOUTH))
        d_ = ImageDraw.Draw(himg)
        for kk in range(1, 5):
            t = kk / 5.0
            a_ = _lerp3(_add(H["C"], _mul(upv, -H["hr"] * 0.28)), s_low and _add(Sv, _mul(upv, -H["hr"] * 0.22)), t)
            pa = cam.xy(a_)
            d_.polygon([(pa[0] - 1, pa[1]), (pa[0] + 1, pa[1]), (pa[0], pa[1] + 2.5)], fill=_rgba(_TOOTH[1]))
            jb = cam.xy(_lerp3(hinge, Jv, t))
            d_.polygon([(jb[0] - 1, jb[1]), (jb[0] + 1, jb[1]), (jb[0], jb[1] - 2.0)], fill=_rgba(_TOOTH[0]))
    # skull + snout
    sk_pts = [Cp, cam.xy(_lerp3(H["C"], Sv, 0.55)), cam.xy(Sv)]
    _tube(himg, _resample([cam.xy(_add(H["C"], _mul(dirv, -H["hr"] * 0.35))), Cp], [hr_px * 0.9, hr_px], 1.0), body_ramp)
    _tube(himg, _resample(sk_pts, [hr_px * 0.95, hr_px * 0.66, hr_px * 0.42], 1.0), body_ramp)
    brow = cam.xy(_add(_add(H["C"], _mul(upv, H["hr"] * 0.55)), _mul(dirv, H["hr"] * 0.25)))
    for side in (1, -1):
        bp = cam.xy(_add(_add(_add(H["C"], _mul(upv, H["hr"] * 0.52)), _mul(dirv, H["hr"] * 0.30)), _mul(rightv, side * H["hr"] * 0.45)))
        himg.paste(Image.new("RGBA", size, _rgba(body_ramp[0])), (0, 0), Image.new("L", size, 0))
        ImageDraw.Draw(himg).ellipse([bp[0] - 1.6, bp[1] - 1.6, bp[0] + 1.6, bp[1] + 1.6], fill=_rgba(body_ramp[1]))
    _ = brow
    # crest fins
    if c.get("crest") == "fins":
        for side in (1, -1):
            for k in range(3):
                b3 = _add(_add(H["C"], _mul(rightv, side * H["hr"] * 0.8)), _mul(dirv, -H["hr"] * (0.1 + 0.3 * k)))
                t3 = _add(b3, _add(_mul(rightv, side * H["hr"] * 0.9), _add(_mul(dirv, -H["hr"] * 0.8), _mul(upv, H["hr"] * (0.4 - 0.25 * k)))))
                bp, tp_ = cam.xy(b3), cam.xy(t3)
                _tri(himg, [(bp[0], bp[1] - 1.4), (bp[0], bp[1] + 1.4), tp_], _rgba(accent[1]))
    # eyes (painter-correct: only when nearer than the skull centre)
    zC = cam.p(H["C"])[2]
    for side in (1, -1):
        e3 = _add(_add(_add(H["C"], _mul(dirv, H["snout"] * 0.30)), _mul(rightv, side * H["hr"] * 0.72)), _mul(upv, H["hr"] * 0.42))
        ex, ey, ez = cam.p(e3)
        if ez > zC - 0.02:
            ee = max(1.0, H["hr"] * s * 0.20)
            dd = ImageDraw.Draw(himg)
            dd.ellipse([ex - ee, ey - ee, ex + ee, ey + ee], fill=_rgba(th["eye"][0]))
            himg.putpixel((int(round(ex)), int(round(ey))), _rgba(th["eye"][1]))
            dd.line([(ex - ee - 1, ey - ee - 1), (ex + ee, ey - ee + 0.5)], fill=_rgba(th["outline"]), width=1)
    groups.append({"name": "head", "img": himg, "z": head_z + 0.01, "role": "head"})

    # horns / antlers / whiskers
    for grp, key in (("horn", "horns"), ("antler", "antlers")):
        for hh in sk[key]:
            img = Image.new("RGBA", size, (0, 0, 0, 0))
            p2 = [cam.xy(p) for p in hh["pts"]]
            rr = [max(0.7, r * s) for r in hh["radii"]]
            if len(rr) == 2 and len(p2) > 2:
                rr = [rr[0] + (rr[1] - rr[0]) * i / (len(p2) - 1) for i in range(len(p2))]
            if max(rr) < 2.3:
                _line_tube(img, p2, rr, horn)
            else:
                _tube(img, _resample(p2, rr, 1.0), horn)
            groups.append({"name": grp, "img": img, "z": _group_z(cam, hh["pts"]), "role": "horn"})
    if sk["whiskers"]:
        wimg = Image.new("RGBA", size, (0, 0, 0, 0))
        for wk in sk["whiskers"]:
            p2 = [cam.xy(p) for p in wk["pts"]]
            ImageDraw.Draw(wimg).line(p2, fill=_rgba(accent[2]), width=1)
        groups.append({"name": "whiskers", "img": wimg, "z": head_z + 0.02, "role": "head"})
    if sk["pearl"]:
        pimg = Image.new("RGBA", size, (0, 0, 0, 0))
        pp_ = cam.xy(sk["pearl"])
        pr = max(3.0, 0.042 * s)
        d2 = ImageDraw.Draw(pimg)
        # Cohesive warm halo ring (connected 4-neighbor pixels, zero stray orphan specks)
        d2.ellipse([pp_[0] - pr - 1.5, pp_[1] - pr - 1.5, pp_[0] + pr + 1.5, pp_[1] + pr + 1.5], fill=_rgba(_PEARL[0]))
        d2.ellipse([pp_[0] - pr, pp_[1] - pr, pp_[0] + pr, pp_[1] + pr], fill=_rgba(_PEARL[1]))
        d2.ellipse([pp_[0] - pr * 0.55 - 1, pp_[1] - pr * 0.55 - 1, pp_[0] + pr * 0.1, pp_[1] + pr * 0.1], fill=_rgba(_PEARL[2]))
        groups.append({"name": "pearl", "img": pimg, "z": head_z + 0.03, "role": "head"})

    # ----- outline each group, sort, split into layers -----
    for g in groups:
        g["img"] = _outline(g["img"], out_c)
    groups.sort(key=lambda g: g["z"])
    back = Image.new("RGBA", size, (0, 0, 0, 0))
    trunk_l = Image.new("RGBA", size, (0, 0, 0, 0))
    front = Image.new("RGBA", size, (0, 0, 0, 0))
    for g in groups:
        if g["role"] == "trunk":
            trunk_l.alpha_composite(g["img"])
        elif g["z"] < trunk_z:
            back.alpha_composite(g["img"])
        else:
            front.alpha_composite(g["img"])
    # keep true painter order: rebuild merged composite in z order
    merged = Image.new("RGBA", size, (0, 0, 0, 0))
    for g in groups:
        merged.alpha_composite(g["img"])

    # ----- ground shadow -----
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    gp = [cam.xy((nd["p"][0], 0.0, nd["p"][2])) for nd in nodes]
    gx0, gx1 = min(p[0] for p in gp), max(p[0] for p in gp)
    gy0, gy1 = min(p[1] for p in gp), max(p[1] for p in gp)
    cx, cy = (gx0 + gx1) / 2.0, (gy0 + gy1) / 2.0
    rx, ry = max(8.0, (gx1 - gx0) * 0.48 + 3), max(4.0, (gy1 - gy0) * 0.48 + 2)
    sp = shadow.load()
    sh_col = _rgba("#10101a")
    floaty = c["kind"] == "serpent_air" or P["fly"]
    for y in range(max(3, int(cy - ry) - 1), min(cell - 3, int(cy + ry) + 2)):
        for x in range(max(3, int(cx - rx) - 1), min(cell - 3, int(cx + rx) + 2)):
            v = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if v < 1.0:
                if not floaty or v < 0.58 or ((x + y) & 1 == 0 and v < 0.88):
                    sp[x, y] = sh_col

    # ----- breath FX -----
    fx = Image.new("RGBA", size, (0, 0, 0, 0))
    if P["breath"] > 0.05:
        mouth3 = _add(Sv, _mul(dirv, 0.02))
        m2 = cam.xy(mouth3)
        e2 = cam.xy(_add(mouth3, _mul(dirv, 0.2)))
        ax_, ay_ = e2[0] - m2[0], e2[1] - m2[1]
        ln = math.hypot(ax_, ay_)
        if ln < 1e-3:
            ax_, ay_, ln = 0.0, 1.0, 1.0
        ax_, ay_ = ax_ / ln, ay_ / ln
        # foreshortening: pointing at/away from camera -> shorter cone
        fore = max(0.35, min(1.0, ln / (0.2 * s)))
        _draw_fx(fx, m2, (ax_, ay_), 46.0 * fore, 0.30, th["fx"], th["fx_style"], P["breath"], seed + f)

    head_pix = himg.getbbox() or (0, 0, 0, 0)
    meta = {"dir": DIR_NAMES[d], "frame": f, "head_bbox": list(head_pix), "bbox": list(merged.getbbox() or (0, 0, 0, 0))}
    layers = {"shadow": shadow, "back": back, "trunk": trunk_l, "front": front, "fx": fx}
    # composite: shadow, merged painter order, fx (behind when breathing away from the camera)
    comp = Image.new("RGBA", size, (0, 0, 0, 0))
    comp.alpha_composite(shadow)
    comp.alpha_composite(merged)
    comp.alpha_composite(fx)
    layers["composite"] = comp
    layers["creature"] = merged
    return layers, meta


# --------------------------------------------------------------------------- MCP tools
@mcp.tool()
async def list_dragon_catalog() -> str:
    """List dragon archetypes (limb/claw rules), themes, patterns and animations of the Dragon Engine."""
    arch = {}
    for k, v in ARCHETYPES.items():
        arch[k] = {"culture": v["culture"], "kind": v["kind"], "legs": v["legs"], "wings": v["wings"], "limbs": v["legs"] + v["wings"],
                   "claws": v["claws"], "default_theme": v["theme"], "default_pattern": v["pattern"], "summary": v["summary"]}
    return json.dumps({"archetypes": arch, "themes": sorted(THEMES), "patterns": list(PATTERNS), "animations": ANIMATIONS,
                       "default_cell": DEFAULT_CELL, "default_body_px": DEFAULT_BODY_PX}, indent=2)


@mcp.tool()
async def generate_dragon_sprite(
    output_filename: str,
    archetype: str = "western_dragon",
    animation: str = "idle",
    theme: str = "",
    pattern: str = "",
    seed: int = 1,
    frames: int = 0,
    directions: int = 8,
    only_dir: str = "",
    cell: int = DEFAULT_CELL,
    body_px: int = DEFAULT_BODY_PX,
    fps: int = 6,
    overwrite: bool = False,
) -> str:
    """Generate an 8-direction pixel-art dragon sheet (.png grid or layered .aseprite). Rows = directions, columns = frames."""
    if archetype not in ARCHETYPES:
        return json.dumps({"ok": False, "error": f"Unknown archetype '{archetype}'. Valid: {sorted(ARCHETYPES)}"})
    if animation not in ANIMATIONS:
        return json.dumps({"ok": False, "error": f"Unknown animation '{animation}'. Valid: {sorted(ANIMATIONS)}"})
    base = ARCHETYPES[archetype]
    theme = theme or base["theme"]
    pattern = pattern or base["pattern"]
    if theme not in THEMES:
        return json.dumps({"ok": False, "error": f"Unknown theme '{theme}'. Valid: {sorted(THEMES)}"})
    if pattern not in PATTERNS:
        return json.dumps({"ok": False, "error": f"Unknown pattern '{pattern}'. Valid: {list(PATTERNS)}"})
    out = Path(output_filename)
    if out.exists() and not overwrite:
        return json.dumps({"ok": False, "error": f"{output_filename} exists; pass overwrite=true"})
    out.parent.mkdir(parents=True, exist_ok=True)

    n = int(frames) if frames and frames > 0 else ANIMATIONS[animation]
    dirs = [DIR_NAMES.index(only_dir)] if only_dir else list(range(max(1, min(8, int(directions)))))
    c = _variant(base, int(seed))
    th = THEMES[theme]
    cam_params = _make_cam(c, cell, body_px)

    sheet = Image.new("RGBA", (cell * n, cell * len(dirs)), (0, 0, 0, 0))
    lnames = ("shadow", "back", "trunk", "front", "fx")
    layer_lists: dict[str, list[Image.Image]] = {k: [] for k in lnames}
    tags: list[dict] = []
    metas: list[dict] = []
    cursor = 1
    for ri, d in enumerate(dirs):
        tags.append({"name": DIR_NAMES[d], "from": cursor, "to": cursor + n - 1})
        for f in range(n):
            lay, meta = _render_cell(c, th, pattern, animation, f, n, d, cam_params, cell)
            sheet.alpha_composite(lay["composite"], (f * cell, ri * cell))
            for k in lnames:
                layer_lists[k].append(lay[k])
            if f == 0:
                metas.append(meta)
        cursor += n

    dur = max(40, int(round(1000 / max(1, fps))))
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            specs = []
            for k in lnames:
                paths = []
                for i, im in enumerate(layer_lists[k]):
                    fp = tdir / f"{k}_{i:03d}.png"
                    im.save(fp)
                    paths.append(fp)
                specs.append((k, paths))
            _import_png_layers_to_aseprite(out, specs, cell, cell, [dur] * (n * len(dirs)), tags=tags, overwrite=overwrite)
    else:
        sheet.save(out, "PNG")

    bb = [m["bbox"] for m in metas]
    extents = [max(b[2] - b[0], b[3] - b[1]) for b in bb]
    return json.dumps({
        "ok": True, "output": str(out), "archetype": archetype, "culture": base["culture"], "animation": animation,
        "theme": theme, "pattern": pattern, "seed": seed, "cell": cell, "frames": n, "directions": len(dirs),
        "sheet_size": [sheet.width, sheet.height], "scale_px_per_unit": round(cam_params[0], 2),
        "max_extent_px": max(extents) if extents else 0,
        "limbs": base["legs"] + base["wings"], "legs": base["legs"], "wings": base["wings"], "claws": base["claws"],
        "unique_colors": _unique_colors_across([sheet], limit=512), "dir_metas": metas,
    }, indent=2)


def _count_orphans(img: Image.Image) -> int:
    w, h = img.size
    px = img.load()
    n = 0
    for y in range(h):
        for x in range(w):
            if px[x, y][3] == 0:
                continue
            ok = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if (dx or dy) and 0 <= x + dx < w and 0 <= y + dy < h and px[x + dx, y + dy][3] > 0:
                        ok = True
                        break
                if ok:
                    break
            if not ok:
                n += 1
    return n


def _flip_iou(a: Image.Image, b: Image.Image) -> float:
    bf = b.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    inter = union = 0
    for x, y in zip(a.getchannel("A").tobytes(), bf.getchannel("A").tobytes()):
        if x or y:
            union += 1
            if x and y:
                inter += 1
    return inter / max(1, union)


@mcp.tool()
async def audit_dragon_sprite(
    filename: str,
    archetype: str = "",
    metadata_json: str = "",
    cell: int = DEFAULT_CELL,
    expected_dirs: int = 8,
    max_colors: int = 72,
    max_body_px: int = 132,
    min_body_px: int = 38,
    margin: int = 2,
    max_orphans_per_cell: float = 14.0,
) -> str:
    """Audit a dragon sheet: binary alpha, palette, cell margin, 128px body budget, mass/mirror coherence, motion and anatomy rules."""
    p = Path(filename)
    if not p.is_file():
        return json.dumps({"valid": False, "dragon_score": 0.0, "issues": [f"file_not_found:{filename}"]})
    sheet = Image.open(p).convert("RGBA")
    sw, sh = sheet.size
    if sw % cell or sh % cell:
        return json.dumps({"valid": False, "dragon_score": 0.0, "issues": [f"grid_mismatch:{sw}x{sh}/cell{cell}"]})
    cols, rows = sw // cell, sh // cell
    issues: list[str] = []
    if rows < expected_dirs:
        issues.append(f"missing_directions:{rows}<{expected_dirs}")
    half = sum(1 for a in sheet.getchannel("A").tobytes() if 0 < a < 255)
    if half:
        issues.append(f"half_alpha:{half}")
    ncol = _unique_colors_across([sheet], limit=512)
    if ncol > max_colors:
        issues.append(f"palette_bloat:{ncol}>{max_colors}")

    firsts, areas, extents = [], [], []
    bleed = 0
    orphans = 0
    cells = 0
    jitter = 0.0
    static_rows = 0
    for r in range(rows):
        first = sheet.crop((0, r * cell, cell, (r + 1) * cell))
        firsts.append(first)
        bb = first.getchannel("A").getbbox()
        if bb is None:
            issues.append(f"empty_row:{r}")
            areas.append(0)
            extents.append(0)
            continue
        ext = max(bb[2] - bb[0], bb[3] - bb[1])
        extents.append(ext)
        areas.append(sum(1 for a in first.getchannel("A").tobytes() if a))
        if ext > max_body_px:
            issues.append(f"oversize_row:{r}:{ext}>{max_body_px}")
        if ext < min_body_px:
            issues.append(f"undersized_row:{r}:{ext}<{min_body_px}")
        prev_c = None
        same = True
        for cidx in range(cols):
            cimg = sheet.crop((cidx * cell, r * cell, (cidx + 1) * cell, (r + 1) * cell))
            b2 = cimg.getchannel("A").getbbox()
            if b2 and (b2[0] < margin or b2[1] < margin or b2[2] > cell - margin or b2[3] > cell - margin):
                bleed += 1
            orphans += _count_orphans(cimg) if cidx == 0 else 0
            cells += 1 if cidx == 0 else 0
            if b2:
                cc = ((b2[0] + b2[2]) / 2.0, (b2[1] + b2[3]) / 2.0)
                if prev_c is not None:
                    jitter = max(jitter, math.hypot(cc[0] - prev_c[0], cc[1] - prev_c[1]))
                prev_c = cc
            if cidx > 0 and cimg.tobytes() != sheet.crop(((cidx - 1) * cell, r * cell, cidx * cell, (r + 1) * cell)).tobytes():
                same = False
        if cols > 1 and same:
            static_rows += 1
    if bleed:
        issues.append(f"edge_bleed_cells:{bleed}")
    mean_orph = orphans / max(1, cells)
    if mean_orph > max_orphans_per_cell:
        issues.append(f"orphan_pixels:{mean_orph:.1f}>{max_orphans_per_cell}")
    if jitter > 16.0:
        issues.append(f"frame_teleport:{jitter:.1f}px")
    if cols > 1 and static_rows == rows:
        issues.append("static_animation")

    ratio = 1.0
    nz = [a for a in areas if a]
    if nz:
        ratio = max(nz) / max(1, min(nz))
        if ratio > 3.2:
            issues.append(f"direction_mass_drift:{ratio:.2f}")
    mir: dict[str, float] = {}
    if rows >= 8:
        for lab, a, b in (("SE_SW", 1, 7), ("E_W", 2, 6), ("NE_NW", 3, 5)):
            iou = _flip_iou(firsts[a], firsts[b])
            mir[lab] = round(iou, 3)
            if iou < 0.38:
                issues.append(f"low_mirror_symmetry:{lab}:{iou:.2f}")

    meta: dict = {}
    if metadata_json:
        meta = json.loads(metadata_json) if metadata_json.strip().startswith("{") else json.loads(Path(metadata_json).read_text(encoding="utf-8"))
    arch = archetype or str(meta.get("archetype", ""))
    if arch and arch in ARCHETYPES:
        spec = ARCHETYPES[arch]
        if meta:
            for key, exp in (("legs", spec["legs"]), ("wings", spec["wings"]), ("claws", spec["claws"]), ("limbs", spec["legs"] + spec["wings"])):
                if key in meta and int(meta[key]) != exp:
                    issues.append(f"anatomy_rule:{arch}:{key}={meta[key]}!={exp}")

    score = 100.0
    if half:
        score -= 25.0
    if ncol > max_colors:
        score -= min(15.0, (ncol - max_colors) * 0.5)
    score -= min(20.0, bleed * 4.0)
    score -= min(12.0, max(0.0, mean_orph - 6.0) * 1.2)
    if ratio > 3.2:
        score -= 10.0
    if mir:
        score -= max(0.0, (0.55 - sum(mir.values()) / len(mir)) * 40.0)
    if jitter > 16.0:
        score -= 10.0
    if cols > 1 and static_rows == rows:
        score -= 8.0
    score -= 6.0 * sum(1 for i in issues if i.startswith(("oversize", "undersized", "empty_row", "anatomy_rule")))
    score = round(max(0.0, min(100.0, score)), 2)
    return json.dumps({
        "valid": not issues, "dragon_score": score, "issues": issues,
        "metrics": {"cols": cols, "rows": rows, "unique_colors": ncol, "half_alpha_px": half, "edge_bleed_cells": bleed,
                    "max_extent_px": max(extents) if extents else 0, "min_extent_px": min(extents) if extents else 0,
                    "mass_ratio": round(ratio, 2), "mirror_ious": mir, "mean_orphans": round(mean_orph, 2),
                    "max_jitter_px": round(jitter, 1), "static_rows": static_rows},
    }, indent=2)
