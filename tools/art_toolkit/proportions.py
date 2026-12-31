"""Parametric human body archetypes, Monk Skin Tone 1-10 ramps, and pure-Python proportion analysis.

Grounded in classical proportion studies (Dürer 1528, Albinus 1747, Muybridge 1887)
and Monk Skin Tone Scale (MST-01..MST-10) for inclusive pixel-art diversity.
Zero external dependencies (uses only Python stdlib + tools.art_toolkit.png_io).
"""
from __future__ import annotations

import math
from pathlib import Path

from . import png_io

# Skeleton parameters match tools/rig/rig.py (fractions of height H).
BODY_ARCHETYPES: dict[str, dict] = {
    "average_adult": {
        "label": "Adulto equilibrado (~7.5 cabeças)",
        "group": "human_diversity",
        "H": 48.0, "hip": 0.515, "shoulder": 0.805, "neck": 0.820, "head": 0.925,
        "shw": 0.125, "hipw": 0.065, "uarm": 0.180, "farm": 0.175, "thigh": 0.250, "shin": 0.240, "headr": 0.095,
        "head_ratio": 0.20, "shoulder_width_px": 14, "hip_width_px": 10,
    },
    "tall_slender": {
        "label": "Alto esguio (~8 cabeças, cânone Dürer longilíneo)",
        "group": "human_diversity",
        "H": 53.0, "hip": 0.530, "shoulder": 0.825, "neck": 0.840, "head": 0.938,
        "shw": 0.112, "hipw": 0.058, "uarm": 0.190, "farm": 0.185, "thigh": 0.268, "shin": 0.258, "headr": 0.086,
        "head_ratio": 0.17, "shoulder_width_px": 12, "hip_width_px": 9,
    },
    "short_compact": {
        "label": "Baixo compacto (~6.5 cabeças)",
        "group": "human_diversity",
        "H": 42.0, "hip": 0.495, "shoulder": 0.785, "neck": 0.802, "head": 0.915,
        "shw": 0.132, "hipw": 0.072, "uarm": 0.172, "farm": 0.168, "thigh": 0.236, "shin": 0.228, "headr": 0.105,
        "head_ratio": 0.24, "shoulder_width_px": 13, "hip_width_px": 10,
    },
    "broad_stocky": {
        "label": "Largo e robusto (ombros amplos, baixa estatura média)",
        "group": "human_diversity",
        "H": 46.0, "hip": 0.500, "shoulder": 0.795, "neck": 0.812, "head": 0.920,
        "shw": 0.152, "hipw": 0.078, "uarm": 0.185, "farm": 0.175, "thigh": 0.242, "shin": 0.232, "headr": 0.098,
        "head_ratio": 0.21, "shoulder_width_px": 17, "hip_width_px": 12,
    },
    "heavy_stout": {
        "label": "Corpulento / endomorfo (tronco cheio, base firme)",
        "group": "human_diversity",
        "H": 48.0, "hip": 0.495, "shoulder": 0.790, "neck": 0.808, "head": 0.920,
        "shw": 0.148, "hipw": 0.088, "uarm": 0.182, "farm": 0.172, "thigh": 0.238, "shin": 0.230, "headr": 0.100,
        "head_ratio": 0.22, "shoulder_width_px": 18, "hip_width_px": 15,
    },
    "petite_agile": {
        "label": "Pequena ágil (~7 cabeças, cintura fina)",
        "group": "human_diversity",
        "H": 44.0, "hip": 0.520, "shoulder": 0.808, "neck": 0.824, "head": 0.928,
        "shw": 0.108, "hipw": 0.068, "uarm": 0.176, "farm": 0.172, "thigh": 0.252, "shin": 0.244, "headr": 0.096,
        "head_ratio": 0.21, "shoulder_width_px": 11, "hip_width_px": 10,
    },
    "athletic_broad": {
        "label": "Atlético mesomorfo (ombro/quadril acentuado)",
        "group": "human_diversity",
        "H": 51.0, "hip": 0.522, "shoulder": 0.818, "neck": 0.834, "head": 0.932,
        "shw": 0.144, "hipw": 0.064, "uarm": 0.188, "farm": 0.180, "thigh": 0.258, "shin": 0.248, "headr": 0.090,
        "head_ratio": 0.19, "shoulder_width_px": 16, "hip_width_px": 10,
    },
    "elder_stooped": {
        "label": "Idoso levemente curvado",
        "group": "human_diversity",
        "H": 45.0, "hip": 0.505, "shoulder": 0.775, "neck": 0.790, "head": 0.905,
        "shw": 0.118, "hipw": 0.066, "uarm": 0.176, "farm": 0.170, "thigh": 0.242, "shin": 0.232, "headr": 0.098,
        "head_ratio": 0.22, "shoulder_width_px": 13, "hip_width_px": 10,
    },
    "youth_compact": {
        "label": "Jovem (~6 cabeças, proporção juvenil)",
        "group": "human_diversity",
        "H": 39.0, "hip": 0.490, "shoulder": 0.768, "neck": 0.785, "head": 0.905,
        "shw": 0.112, "hipw": 0.060, "uarm": 0.168, "farm": 0.162, "thigh": 0.232, "shin": 0.224, "headr": 0.118,
        "head_ratio": 0.26, "shoulder_width_px": 11, "hip_width_px": 9,
    },
    "towering_brute": {
        "label": "Colossal / Brutamonte (compatível com BRUTE em rig.py)",
        "group": "human_diversity",
        "H": 78.0, "hip": 0.515, "shoulder": 0.805, "neck": 0.820, "head": 0.860,
        "shw": 0.155, "hipw": 0.080, "uarm": 0.190, "farm": 0.180, "thigh": 0.250, "shin": 0.240, "headr": 0.075,
        "head_ratio": 0.16, "shoulder_width_px": 22, "hip_width_px": 14,
    },
    # Alikhann ancestries
    "humano": {
        "label": "Humano (Alikhann)",
        "group": "ancestry",
        "H": 48.0, "hip": 0.515, "shoulder": 0.805, "neck": 0.820, "head": 0.925,
        "shw": 0.125, "hipw": 0.065, "uarm": 0.180, "farm": 0.175, "thigh": 0.250, "shin": 0.240, "headr": 0.095,
        "head_ratio": 0.21, "shoulder_width_px": 14, "hip_width_px": 10,
    },
    "elfo": {
        "label": "Elfo (Alikhann, esguio +3 px)",
        "group": "ancestry",
        "H": 51.0, "hip": 0.528, "shoulder": 0.820, "neck": 0.836, "head": 0.935,
        "shw": 0.114, "hipw": 0.058, "uarm": 0.186, "farm": 0.182, "thigh": 0.264, "shin": 0.254, "headr": 0.088,
        "head_ratio": 0.19, "shoulder_width_px": 13, "hip_width_px": 9,
    },
    "anao": {
        "label": "Anão (Alikhann, heroico Warcraft/LOTR — ombros largos, pescoço curto)",
        "group": "ancestry",
        "H": 40.0, "hip": 0.445, "shoulder": 0.775, "neck": 0.795, "head": 0.905,
        "shw": 0.195, "hipw": 0.105, "uarm": 0.195, "farm": 0.188, "thigh": 0.215, "shin": 0.205, "headr": 0.112,
        "head_ratio": 0.24, "shoulder_width_px": 21, "hip_width_px": 14,
    },
    "dwarf_heroic_m": {
        "label": "Anão Heroico Masculino (ombros trapezoidais, mãos/botas grandes)",
        "group": "dwarf_overhaul",
        "H": 39.0, "hip": 0.440, "shoulder": 0.770, "neck": 0.792, "head": 0.902,
        "shw": 0.208, "hipw": 0.108, "uarm": 0.200, "farm": 0.195, "thigh": 0.212, "shin": 0.202, "headr": 0.114,
        "head_ratio": 0.24, "shoulder_width_px": 22, "hip_width_px": 14,
    },
    "dwarf_heroic_f": {
        "label": "Anã Heroica Feminina (atlética e densa, não humana encolhida)",
        "group": "dwarf_overhaul",
        "H": 38.0, "hip": 0.455, "shoulder": 0.780, "neck": 0.805, "head": 0.910,
        "shw": 0.178, "hipw": 0.104, "uarm": 0.188, "farm": 0.182, "thigh": 0.218, "shin": 0.208, "headr": 0.110,
        "head_ratio": 0.24, "shoulder_width_px": 19, "hip_width_px": 14,
    },
    "dwarf_ironbreaker": {
        "label": "Anão Quebra-Ferro (tanque blindado de montanha)",
        "group": "dwarf_overhaul",
        "H": 41.0, "hip": 0.448, "shoulder": 0.780, "neck": 0.798, "head": 0.905,
        "shw": 0.222, "hipw": 0.114, "uarm": 0.204, "farm": 0.198, "thigh": 0.216, "shin": 0.206, "headr": 0.112,
        "head_ratio": 0.24, "shoulder_width_px": 24, "hip_width_px": 16,
    },
    "halfling": {
        "label": "Halfling (Alikhann, compacto ágil -8 px)",
        "group": "ancestry",
        "H": 40.0, "hip": 0.492, "shoulder": 0.778, "neck": 0.794, "head": 0.908,
        "shw": 0.122, "hipw": 0.068, "uarm": 0.170, "farm": 0.165, "thigh": 0.230, "shin": 0.222, "headr": 0.114,
        "head_ratio": 0.25, "shoulder_width_px": 12, "hip_width_px": 10,
    },
    "goblin": {
        "label": "Goblin (Alikhann, baixo ágil -8 px)",
        "group": "ancestry",
        "H": 40.0, "hip": 0.488, "shoulder": 0.770, "neck": 0.788, "head": 0.905,
        "shw": 0.118, "hipw": 0.062, "uarm": 0.184, "farm": 0.178, "thigh": 0.230, "shin": 0.220, "headr": 0.118,
        "head_ratio": 0.26, "shoulder_width_px": 12, "hip_width_px": 9,
    },
    "isok": {
        "label": "Rat-folk / Isok (Alikhann, leve corcunda)",
        "group": "ancestry",
        "H": 48.0, "hip": 0.508, "shoulder": 0.790, "neck": 0.806, "head": 0.916,
        "shw": 0.124, "hipw": 0.068, "uarm": 0.182, "farm": 0.176, "thigh": 0.246, "shin": 0.236, "headr": 0.100,
        "head_ratio": 0.22, "shoulder_width_px": 14, "hip_width_px": 11,
    },
    "amurrun": {
        "label": "Cat-folk / Amurrun (Alikhann, postura ágil)",
        "group": "ancestry",
        "H": 49.0, "hip": 0.525, "shoulder": 0.812, "neck": 0.828, "head": 0.928,
        "shw": 0.120, "hipw": 0.060, "uarm": 0.184, "farm": 0.180, "thigh": 0.258, "shin": 0.250, "headr": 0.094,
        "head_ratio": 0.21, "shoulder_width_px": 13, "hip_width_px": 9,
    },
    "fungo": {
        "label": "Fungo (Alikhann, base baixa com chapéu)",
        "group": "ancestry",
        "H": 42.0, "hip": 0.495, "shoulder": 0.780, "neck": 0.796, "head": 0.910,
        "shw": 0.124, "hipw": 0.068, "uarm": 0.172, "farm": 0.166, "thigh": 0.232, "shin": 0.224, "headr": 0.122,
        "head_ratio": 0.27, "shoulder_width_px": 13, "hip_width_px": 10,
    },
}

# Monk Skin Tone Scale (MST-01..MST-10) adapted to 4-step hue-shifted pixel-art ramps.
SKIN_TONE_RAMPS: dict[str, dict] = {
    "mst_01": {"label": "MST-01 Porcelain", "group": "monk", "ramp": ["#161016", "#C89C92", "#E8C7BE", "#F8E5DE"]},
    "mst_02": {"label": "MST-02 Ivory", "group": "monk", "ramp": ["#161016", "#C0917E", "#E0B9A2", "#F4D9C6"]},
    "mst_03": {"label": "MST-03 Fair Beige", "group": "monk", "ramp": ["#161016", "#B68368", "#D9AC8C", "#EED0B5"]},
    "mst_04": {"label": "MST-04 Warm Sand", "group": "monk", "ramp": ["#161016", "#AC7652", "#D29F78", "#EAC4A0"]},
    "mst_05": {"label": "MST-05 Golden Tan", "group": "monk", "ramp": ["#161016", "#9A643F", "#C48C60", "#DEB286"]},
    "mst_06": {"label": "MST-06 Amber", "group": "monk", "ramp": ["#161016", "#7E4E30", "#A66E48", "#C89468"]},
    "mst_07": {"label": "MST-07 Chestnut", "group": "monk", "ramp": ["#161016", "#643A26", "#8A5638", "#AD7652"]},
    "mst_08": {"label": "MST-08 Umber", "group": "monk", "ramp": ["#161016", "#4A2A20", "#6B412E", "#8D5E44"]},
    "mst_09": {"label": "MST-09 Espresso", "group": "monk", "ramp": ["#161016", "#331D1A", "#4F3026", "#6E4838"]},
    "mst_10": {"label": "MST-10 Deep Ebony", "group": "monk", "ramp": ["#161016", "#221416", "#3A2522", "#593D36"]},
    # Alikhann fantasy skin/fur ramps
    "elfo_cool": {"label": "Elfo (frio luminoso)", "group": "ancestry", "ramp": ["#161016", "#A68C84", "#CEB9AF", "#EAE0D6"]},
    "anao_ruddy": {"label": "Anão (avermelhado quente)", "group": "ancestry", "ramp": ["#161016", "#985842", "#C27E60", "#E0A686"]},
    "goblin_olive": {"label": "Goblin (oliva)", "group": "ancestry", "ramp": ["#161016", "#4B5D36", "#6E854C", "#95AC6A"]},
    "isok_slate": {"label": "Rat-folk (pelagem cinza)", "group": "ancestry", "ramp": ["#161016", "#4F4B58", "#746F7C", "#9B96A4"]},
    "isok_tan": {"label": "Rat-folk (pelagem bege)", "group": "ancestry", "ramp": ["#161016", "#6B5644", "#917860", "#B79E84"]},
    "amurrun_ochre": {"label": "Cat-folk (pelagem ocre)", "group": "ancestry", "ramp": ["#161016", "#87562E", "#B67C46", "#D9A46B"]},
}


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    h = value.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def luma(rgb: tuple[int, int, int]) -> float:
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def measure_frame_anatomy(w: int, h: int, rgba: bytes | bytearray, feet_y: int | None = None) -> dict:
    """Pure-Python 5-band silhouette proportion measurement for an RGBA cell."""
    bb = png_io.bbox_opaque(w, h, rgba)
    if bb is None:
        return {"empty": True}
    x0, y0, x1, y1 = bb
    fw = x1 - x0 + 1
    fh = y1 - y0 + 1
    row_widths: list[int] = []
    opaque = 0
    for y in range(y0, y1 + 1):
        row = y * w * 4
        first = last = -1
        for x in range(x0, x1 + 1):
            if rgba[row + x * 4 + 3] > 0:
                opaque += 1
                if first < 0:
                    first = x
                last = x
        row_widths.append((last - first + 1) if first >= 0 else 0)

    def _band(f0: float, f1: float) -> int:
        i0 = int(math.floor(f0 * fh))
        i1 = max(i0 + 1, int(math.ceil(f1 * fh)))
        sl = row_widths[i0:min(fh, i1)]
        return max(sl) if sl else 0

    head_w = _band(0.00, 0.22)
    sh_w = _band(0.22, 0.40)
    waist_w = _band(0.40, 0.58)
    hip_w = _band(0.58, 0.74)
    legs_w = _band(0.74, 1.00)

    return {
        "empty": False,
        "bbox": [x0, y0, x1, y1],
        "width_px": fw,
        "height_px": fh,
        "feet_dy": (y1 - feet_y) if feet_y is not None else 0,
        "solidity": round(opaque / max(fw * fh, 1), 3),
        "bands_max_px": {
            "head": head_w,
            "shoulder": sh_w,
            "waist": waist_w,
            "hip": hip_w,
            "legs": legs_w,
        },
        "shoulder_to_hip": round(sh_w / max(hip_w, 1), 2),
        "head_to_shoulder": round(head_w / max(sh_w, 1), 2),
    }


def audit_skin_contrast(root: Path) -> dict:
    """Measure every Monk Skin Tone & ancestry ramp against Trov, Sewer, and Chapel floor luma."""
    floors: dict[str, float] = {}
    for key, rel in (
        ("trove", "art_src/tex_floor_trove.png"),
        ("sewer", "art_src/tex_floor_sewer.png"),
        ("chapel", "art_src/tex_floor_chapel.png"),
    ):
        p = root / rel
        if p.exists():
            _, _, rgba = png_io.read_png(p)
            tot = n = 0
            for i in range(0, len(rgba), 4):
                if rgba[i + 3] > 0:
                    tot += luma((rgba[i], rgba[i + 1], rgba[i + 2]))
                    n += 1
            floors[key] = round(tot / max(n, 1), 1)

    ramps_report: dict[str, dict] = {}
    warnings: list[str] = []
    for rid, meta in SKIN_TONE_RAMPS.items():
        lums = [round(luma(hex_to_rgb(c)), 1) for c in meta["ramp"]]
        monotonic = all(lums[i] < lums[i + 1] for i in range(len(lums) - 1))
        if not monotonic:
            warnings.append(f"{rid}: luminance ramp is not strictly increasing ({lums})")
        mid_luma = lums[2]
        light_luma = lums[3]
        deltas = {fk: round(abs(mid_luma - fv), 1) for fk, fv in floors.items()}
        light_deltas = {fk: round(abs(light_luma - fv), 1) for fk, fv in floors.items()}
        # Highlight rim is acceptable when mid tone is close to dark stone.
        needs_rim = [fk for fk in floors if deltas[fk] < 16.0 and light_deltas[fk] < 22.0]
        ramps_report[rid] = {
            "label": meta["label"],
            "group": meta["group"],
            "ramp": meta["ramp"],
            "luma": lums,
            "monotonic": monotonic,
            "mid_delta_vs_floor": deltas,
            "light_delta_vs_floor": light_deltas,
            "needs_collar_or_rim_on": needs_rim,
        }

    return {
        "floors": floors,
        "ramps_total": len(ramps_report),
        "monk_scales": sum(1 for m in SKIN_TONE_RAMPS.values() if m["group"] == "monk"),
        "ramps": ramps_report,
        "warnings": warnings,
    }


def summary_dict(root: Path) -> dict:
    return {
        "archetypes_total": len(BODY_ARCHETYPES),
        "human_diversity_archetypes": sum(1 for a in BODY_ARCHETYPES.values() if a["group"] == "human_diversity"),
        "ancestry_archetypes": sum(1 for a in BODY_ARCHETYPES.values() if a["group"] == "ancestry"),
        "skin_contrast": audit_skin_contrast(root),
        "archetypes": BODY_ARCHETYPES,
    }
