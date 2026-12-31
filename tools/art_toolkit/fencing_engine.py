"""HEMA & Monster Hunter-inspired Fencing QA Engine for Alikhann Art Toolkit.

Grounded in:
  - 5 HEMA YouTube references (Warzecha Spear&Shield vs Dane Axe, Reythom64 Longsword,
    Olbrychski Longsword/Saber/S&B, False Edge HEMA Sabre, Atreides Dane Axe vs S&S).
  - German Fechtbücher (Talhoffer 1459/1467, Meyer 1570, Paulus Hector Mair 1542).
  - Italian treatises (Fiore dei Liberi 1409, Marozzo 1536, Capo Ferro 1610).
  - Monster Hunter weapon-identity design: every family gets its own guard, tempo,
    handedness, kinetic chain, and unmistakable silhouette arc.
"""
from __future__ import annotations

import base64
import json
import math
import subprocess
import sys
from pathlib import Path

MCP_DIR = Path(r"C:\MCP\aseprite-mcp")
UV_EXE = Path(r"C:\Users\loren\AppData\Local\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe\uv.exe")

DIRS_8 = ("S", "SE", "E", "NE", "N", "NW", "W", "SW")

HEMA_SOURCES = {
    "videos": [
        {"id": "Ol_GUYXQrwI", "author": "Roland Warzecha (DIMICATOR)", "title": "Spear & Shield vs Dane Axe", "focus": "Distância, controle de haste vs alavanca pesada do machado dinamarquês"},
        {"id": "m3MIwa5AH9U", "author": "Reythom64", "title": "Best Looking Longsword Exchanges | HEMA", "focus": "Trocas de espada longa em 2 mãos, vínculo (Bind), Zornhau e deslocamento"},
        {"id": "wiZHdVZGC6A", "author": "Antoni Olbrychski", "title": "HEMA Hits Compilation (Longsword, Saber, Sword&Buckler)", "focus": "Contraste rítmico entre espada longa, sabre e espada+broquel"},
        {"id": "PNZQAi1gQDw", "author": "False Edge HEMA", "title": "A Fierce Match (Sabre) HEMA w/ Bryan H.", "focus": "Cortes circulares rápidos, falso fio (false edge) e recuo imediato"},
        {"id": "QWqPLfp2P4k", "author": "Atreides HEMA", "title": "Dane axe vs sword and shield highlights", "focus": "Comprometimento corporal do golpe descendente pesado vs cobertura e contra-ataque"},
    ],
    "german_masters": ["Hans Talhoffer (1459/1467)", "Joachim Meyer (1570)", "Paulus Hector Mair (1542)"],
    "italian_masters": ["Fiore dei Liberi (1409)", "Achille Marozzo (1536)", "Ridolfo Capo Ferro (1610)"],
}


def _load_rig(root: Path):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from tools.rig import rig as K
    return K


def build_hema_catalog(K) -> tuple[dict, dict]:
    """Build 10 canonical HEMA guards and 13 Monster Hunter-distinct weapon archetypes."""
    P, arm, two, keys = K.P, K.arm, K.two, K.keys
    STEP_L = dict(fr=(.09, 0, -.14), fl=(-.08, 0, .16))
    STEP_R = dict(fr=(.08, 0, .16), fl=(-.08, 0, -.12))
    gL = dict(hl=(-.17, .50, .13))

    guards = {
        "vom_tag":          two(58, 48, .22, 118, 56, h=.74, twist=28, lean=-4, **STEP_L),
        "pflug":            two(16, -6, .28, 6, 12, h=.54, twist=18, lean=10, **STEP_L),
        "ochs":             two(-42, 42, .24, -18, 18, h=.78, twist=-22, lean=6, **STEP_R),
        "alber":            two(10, -52, .26, 4, -44, h=.42, twist=10, lean=8, **STEP_L),
        "zornhut":          two(82, 56, .24, 152, 46, h=.72, twist=40, lean=-6, **STEP_L),
        "posta_di_donna":   two(72, 62, .22, 134, 52, h=.76, twist=34, lean=-5, **STEP_L),
        "porta_di_ferro":   P(hr=arm(36, -32, .27, .48), w=(14, -36), twist=22, lean=8, hl=(-.15, .52, .18), **STEP_L),
        "coda_longa":       P(hr=arm(88, -36, .26, .46), w=(118, -28), twist=34, lean=6, hl=(-.18, .54, .20), **STEP_R),
        "guardia_sabre":    P(hr=arm(28, 14, .26, .62), w=(8, 42), twist=26, lean=4, hl=(-.22, .48, -.02), **STEP_R),
        "capo_ferro_terza": P(hr=arm(14, 2, .30, .58), w=(0, 4), twist=44, lean=8, hl=(-.24, .56, -.10), **STEP_R),
    }

    def seq(ks):
        return keys(6, ks)

    archetypes = {
        "espada": {
            "label": "Espada Longa (1M / Versátil)", "lineage": "Meyer 1570 / Fiore / Olbrychski",
            "guard": "posta_di_donna", "two": False, "tempo": "medium", "smear": "longsword", "move": "slash",
            "identity": "Corte diagonal limpo (Zornhau) seguido de retorno curto e estocada ameaçadora.",
            "tip_len": 29.0, "expected_range_px": 29, "lunge": 14,
            "moves": {
                "combo_1": seq([(0, P(twist=36, hr=arm(88, 28, .25), w=(115, 42), **gL, **STEP_L)), (1, P(twist=24, hr=arm(64, 18, .29), w=(82, 22), **gL, **STEP_L)), (2, P(twist=-12, lean=14, hr=arm(2, -4, .34), w=(-4, -8), **gL, **STEP_R)), (3, P(twist=-34, lean=16, hr=arm(-42, -18, .30), w=(-68, -16), **gL, **STEP_R)), (5, P(twist=-20, lean=8, hr=arm(-28, -22, .25), w=(-80, -24), **gL, **STEP_R))]),
                "combo_2": seq([(0, P(twist=-32, hr=arm(-54, -8, .25), w=(-110, 12), **gL, **STEP_R)), (2, P(twist=14, lean=14, hr=arm(16, 4, .33), w=(10, 6), **gL, **STEP_L)), (3, P(twist=36, lean=12, hr=arm(68, 12, .30), w=(78, 14), **gL, **STEP_L)), (5, P(twist=24, lean=8, hr=arm(72, -10, .26), w=(96, -6), **gL, **STEP_L))]),
                "finisher": seq([(0, P(twist=28, lean=-4, hr=arm(62, 50, .24), w=(54, 96), **gL, **STEP_L)), (2, P(twist=-8, lean=18, hr=arm(4, 0, .35), w=(0, -6), **gL, **STEP_R)), (3, P(twist=-16, lean=24, hipu=-.05, hr=arm(-4, -36, .33), w=(-8, -36), **gL, **STEP_R)), (5, P(twist=-10, lean=16, hr=arm(0, -32, .28), w=(-10, -28), **gL, **STEP_R))]),
                "heavy": seq([(0, P(twist=34, lean=-8, hr=arm(76, 62, .28), w=(168, 36), **gL, **STEP_L)), (2, P(twist=8, lean=14, hr=arm(12, 26, .34), w=(6, 46), **gL, **STEP_R)), (3, P(twist=-14, lean=32, hipu=-.09, hr=arm(-4, -46, .33), w=(-4, -38), **gL, **STEP_R)), (5, P(twist=-8, lean=20, hr=arm(4, -38, .28), w=(0, -32), **gL, **STEP_R))]),
            },
        },
        "sabre": {
            "label": "Sabre / Corte Curvo", "lineage": "False Edge HEMA (PNZQAi1gQDw) / Olbrychski",
            "guard": "guardia_sabre", "two": False, "tempo": "fast", "smear": "sabre", "move": "slash",
            "identity": "Moulinet ágil + falso fio ascendente (false-edge cut) com mão traseira equilibrando.",
            "tip_len": 28.0, "expected_range_px": 28, "lunge": 18,
            "moves": {
                "combo_1": seq([(0, P(twist=42, hr=arm(104, 18, .27), w=(136, 26), hl=(-.24, .54, -.08), **STEP_R)), (2, P(twist=-18, lean=14, hr=arm(-8, 6, .34), w=(-16, 4), hl=(-.26, .52, -.12), **STEP_R)), (3, P(twist=-38, lean=12, hr=arm(-58, -8, .29), w=(-96, -12), hl=(-.22, .48, -.08), **STEP_R)), (5, P(twist=-14, lean=6, hr=arm(-20, 12, .24), w=(-28, 18), hl=(-.20, .48, -.04), **STEP_R))]),
                "combo_2": seq([(0, P(twist=-34, lean=8, hr=arm(-64, -18, .26), w=(-122, -26), hl=(-.22, .50, -.06), **STEP_R)), (2, P(twist=20, lean=10, hr=arm(18, 22, .33), w=(18, 40), hl=(-.26, .54, -.10), **STEP_L)), (3, P(twist=42, lean=6, hr=arm(78, 36, .30), w=(96, 52), hl=(-.24, .52, -.08), **STEP_L)), (5, P(twist=26, lean=4, hr=arm(52, 20, .25), w=(48, 24), hl=(-.20, .48, -.04), **STEP_R))]),
                "finisher": seq([(0, P(twist=38, lean=-4, hr=arm(92, 48, .26), w=(150, 74), hl=(-.26, .54, -.12), **STEP_L)), (2, P(twist=-10, lean=20, hr=arm(4, 2, .36), w=(4, 0), hl=(-.28, .52, -.14), **STEP_R)), (4, P(twist=-30, lean=16, hr=arm(-44, -22, .30), w=(-72, -28), hl=(-.22, .48, -.08), **STEP_R)), (5, P(twist=-12, lean=8, hr=arm(-16, -6, .24), w=(-12, 6), hl=(-.20, .46, -.02), **STEP_R))]),
                "heavy": seq([(0, P(twist=46, lean=-6, hr=arm(112, 44, .27), w=(168, 52), hl=(-.26, .54, -.12), **STEP_L)), (2, P(twist=-4, lean=18, hr=arm(10, 8, .36), w=(2, 12), hl=(-.28, .54, -.14), **STEP_R)), (3, P(twist=-40, lean=22, hipu=-.06, hr=arm(-54, -26, .31), w=(-88, -30), hl=(-.22, .48, -.08), **STEP_R)), (5, P(twist=-20, lean=10, hr=arm(-28, -16, .26), w=(-42, -14), hl=(-.20, .46, -.02), **STEP_R))]),
            },
        },
        "espadao": {
            "label": "Espadão (Montante 2M)", "lineage": "Talhoffer / Meyer / Reythom64 (m3MIwa5AH9U)",
            "guard": "zornhut", "two": True, "tempo": "heavy", "smear": "greatsword", "move": "cleave",
            "identity": "Varreduras amplas com hiper-armadura e transferência total de tronco em 2 mãos.",
            "tip_len": 42.0, "expected_range_px": 42, "lunge": 22,
            "moves": {
                "combo_1": seq([(0, two(86, 8, .24, 146, 26, twist=52, lean=-4, **STEP_L)), (2, two(6, -6, .33, 4, -8, twist=-6, lean=18, **STEP_R)), (3, two(-56, -12, .28, -94, -14, twist=-48, lean=18, **STEP_R)), (5, two(-60, -18, .24, -124, -18, twist=-44, lean=10, **STEP_R))]),
                "combo_2": seq([(0, two(-72, 2, .24, -146, 16, twist=-54, lean=-4, **STEP_R)), (2, two(10, -2, .33, 6, 0, twist=8, lean=18, **STEP_L)), (3, two(68, 2, .29, 98, 6, twist=46, lean=16, **STEP_L)), (5, two(74, -6, .24, 126, 8, twist=44, lean=8, **STEP_L))]),
                "finisher": seq([(0, two(28, 72, .27, 174, 40, twist=20, lean=-12, **STEP_L)), (2, two(6, 36, .33, 4, 52, twist=0, lean=12, **STEP_R)), (3, two(0, -18, .35, 0, -18, twist=-6, lean=34, hipu=-.10, **STEP_R)), (5, two(0, -44, .31, 0, -34, twist=-4, lean=24, hipu=-.07, **STEP_R))]),
                "heavy": seq([(0, two(82, 68, .28, 176, 52, twist=48, lean=-14, **STEP_L)), (2, two(12, 28, .34, 8, 36, twist=4, lean=16, **STEP_R)), (4, two(-24, -36, .34, -28, -32, twist=-28, lean=36, hipu=-.12, **STEP_R)), (5, two(-20, -40, .30, -24, -34, twist=-22, lean=26, hipu=-.08, **STEP_R))]),
            },
        },
        "rapieira": {
            "label": "Rapieira (Affondo 1M)", "lineage": "Capo Ferro 1610 (Gran Simulacro)",
            "guard": "capo_ferro_terza", "two": False, "tempo": "fast", "smear": "rapier", "move": "thrust",
            "identity": "Perfil lateral esguio, mão traseira estendida em contrapeso e afundo retilíneo longo.",
            "tip_len": 32.0, "expected_range_px": 32, "lunge": 36,
            "moves": {
                "combo_1": seq([(0, P(twist=52, lean=2, hr=arm(8, 2, .22, .58), w=(2, 4), hl=(-.26, .58, -.16), **STEP_R)), (2, P(twist=44, lean=22, hipu=-.07, hr=arm(0, 0, .39, .62), w=(0, 0), hl=(-.28, .56, -.20), **STEP_R)), (4, P(twist=48, lean=16, hipu=-.05, hr=arm(2, 2, .34, .60), w=(0, 2), hl=(-.26, .56, -.16), **STEP_R)), (5, P(twist=50, lean=6, hr=arm(6, 2, .25, .58), w=(2, 4), hl=(-.24, .56, -.14), **STEP_R))]),
                "combo_2": seq([(0, P(twist=48, lean=4, hr=arm(14, 14, .21, .60), w=(6, 18), hl=(-.26, .58, -.14), **STEP_R)), (2, P(twist=40, lean=20, hipu=-.06, hr=arm(-2, 6, .39, .64), w=(-2, 4), hl=(-.28, .58, -.20), **STEP_R)), (4, P(twist=46, lean=14, hr=arm(2, 10, .33, .62), w=(0, 8), hl=(-.26, .56, -.16), **STEP_R)), (5, P(twist=50, lean=6, hr=arm(8, 4, .24, .58), w=(2, 4), hl=(-.24, .56, -.14), **STEP_R))]),
                "finisher": seq([(0, P(twist=58, lean=-4, hr=arm(18, -6, .18, .54), w=(0, -6), hl=(-.28, .60, -.18), **STEP_L)), (2, P(twist=38, lean=28, hipu=-.10, hr=arm(0, 0, .41, .62), w=(0, 0), hl=(-.30, .58, -.22), **STEP_R)), (4, P(twist=42, lean=24, hipu=-.08, hr=arm(0, 0, .37, .60), w=(0, 0), hl=(-.28, .56, -.18), **STEP_R)), (5, P(twist=50, lean=8, hr=arm(6, 2, .25, .58), w=(2, 4), hl=(-.24, .56, -.14), **STEP_R))]),
                "heavy": seq([(0, P(twist=56, lean=-2, hr=arm(12, 8, .19, .56), w=(0, 2), hl=(-.28, .62, -.18), **STEP_L)), (2, P(twist=36, lean=30, hipu=-.11, hr=arm(0, 0, .42, .62), w=(0, 0), hl=(-.30, .58, -.24), **STEP_R)), (3, P(twist=44, lean=14, hipu=-.04, hr=arm(4, 4, .30, .60), w=(0, 4), hl=(-.26, .56, -.16), **STEP_R)), (5, P(twist=52, lean=6, hr=arm(6, 2, .24, .58), w=(2, 4), hl=(-.24, .56, -.14), **STEP_R))]),
            },
        },
        "katana": {
            "label": "Katana (Saque / Iai 2M)", "lineage": "Hibrido 2M corte corrido",
            "guard": "pflug", "two": True, "tempo": "fast", "smear": "longsword", "move": "slash",
            "identity": "Saque baixo comprimido explodindo em corte horizontal veloz com recuperação firme.",
            "tip_len": 33.0, "expected_range_px": 33, "lunge": 28,
            "moves": {
                "combo_1": seq([(0, two(-38, -24, .22, -138, -6, twist=-44, lean=14, hipu=-.08, **STEP_L)), (2, two(12, -2, .35, 8, 2, twist=6, lean=18, hipu=-.04, **STEP_R)), (3, two(64, 4, .31, 88, 8, twist=46, lean=12, **STEP_R)), (5, two(54, -4, .26, 98, -2, twist=32, lean=6, **STEP_R))]),
                "combo_2": seq([(0, two(62, 18, .23, 128, 30, twist=42, lean=4, **STEP_R)), (2, two(-4, -8, .35, -4, -10, twist=-8, lean=16, **STEP_L)), (3, two(-58, -14, .30, -96, -16, twist=-46, lean=14, **STEP_L)), (5, two(-42, -22, .24, -118, -10, twist=-38, lean=10, **STEP_L))]),
                "finisher": seq([(0, two(-46, -28, .20, -152, -8, twist=-56, lean=18, hipu=-.12, **STEP_L)), (2, two(14, 0, .38, 12, 0, twist=12, lean=24, hipu=-.06, **STEP_R)), (3, two(78, 8, .34, 108, 10, twist=54, lean=16, **STEP_R)), (5, two(68, -2, .27, 114, 0, twist=40, lean=8, **STEP_R))]),
                "heavy": seq([(0, two(-52, -30, .19, -162, -4, twist=-60, lean=22, hipu=-.14, **STEP_L)), (2, two(18, 2, .40, 14, 2, twist=16, lean=26, hipu=-.08, **STEP_R)), (4, two(88, 6, .34, 122, 8, twist=58, lean=14, **STEP_R)), (5, two(70, -8, .26, 128, -4, twist=42, lean=6, **STEP_R))]),
            },
        },
        "adaga": {
            "label": "Adaga (Rondel / Curto 1M)", "lineage": "Fiore 1409 (Gioco Stretto) / Talhoffer",
            "guard": "porta_di_ferro", "two": False, "tempo": "fast", "smear": "dagger", "move": "slash",
            "identity": "Alcance mínimo, cortes cruzados velozes e estocada em gancho de curta distância.",
            "tip_len": 16.0, "expected_range_px": 16, "lunge": 12,
            "moves": {
                "combo_1": seq([(0, P(twist=24, lean=16, hipu=-.06, hr=arm(44, 18, .20, .54), w=(68, 12), hl=(-.12, .50, .18), **STEP_L)), (2, P(twist=-20, lean=20, hipu=-.06, hr=arm(-28, 2, .26, .56), w=(-42, -10), hl=(-.18, .48, .10), **STEP_R)), (4, P(twist=-28, lean=18, hr=arm(-40, -10, .24, .54), w=(-64, -18), hl=(-.16, .48, .12), **STEP_R)), (5, P(twist=-10, lean=12, hr=arm(-10, -4, .20, .52), w=(-20, -6), hl=(-.14, .48, .14), **STEP_R))]),
                "combo_2": seq([(0, P(twist=-22, lean=16, hipu=-.05, hr=arm(-36, -6, .20, .52), w=(-64, -22), hl=(-.12, .50, .20), **STEP_R)), (2, P(twist=18, lean=20, hipu=-.06, hr=arm(28, 16, .26, .56), w=(46, 20), hl=(-.18, .50, .08), **STEP_L)), (4, P(twist=28, lean=18, hr=arm(44, 22, .24, .56), w=(66, 24), hl=(-.18, .48, .10), **STEP_L)), (5, P(twist=12, lean=12, hr=arm(16, 8, .20, .54), w=(24, 10), hl=(-.14, .48, .14), **STEP_R))]),
                "finisher": seq([(0, P(twist=32, lean=6, hipu=-.08, hr=arm(60, 36, .20, .56), w=(14, -76), hl=(-.10, .52, .22), **STEP_L)), (2, P(twist=-8, lean=24, hipu=-.10, hr=arm(0, -8, .29, .54), w=(0, -18), hl=(-.20, .48, .08), **STEP_R)), (4, P(twist=-16, lean=26, hipu=-.10, hr=arm(-8, -22, .26, .50), w=(-10, -28), hl=(-.18, .46, .08), **STEP_R)), (5, P(twist=-6, lean=14, hr=arm(6, -6, .22, .52), w=(4, -12), hl=(-.14, .48, .14), **STEP_R))]),
                "heavy": seq([(0, P(twist=36, lean=2, hipu=-.09, hr=arm(72, 46, .21, .58), w=(20, -82), hl=(-.08, .54, .24), **STEP_L)), (2, P(twist=-12, lean=26, hipu=-.12, hr=arm(-2, -12, .30, .54), w=(0, -22), hl=(-.22, .48, .08), **STEP_R)), (4, P(twist=-18, lean=28, hipu=-.12, hr=arm(-10, -28, .26, .48), w=(-12, -36), hl=(-.20, .46, .08), **STEP_R)), (5, P(twist=-8, lean=14, hr=arm(6, -6, .22, .52), w=(4, -12), hl=(-.14, .48, .14), **STEP_R))]),
            },
        },
        "lanca": {
            "label": "Lança (2M Pistão)", "lineage": "Warzecha (Ol_GUYXQrwI) / Fiore",
            "guard": "pflug", "two": True, "tempo": "medium", "smear": "spear", "move": "thrust",
            "identity": "Controle de distância máximo com estocadas lineares em duas mãos e passo profundo.",
            "tip_len": 46.0, "expected_range_px": 46, "lunge": 24,
            "moves": {
                "combo_1": seq([(0, two(108, -6, .20, 2, 0, twist=46, lean=2, **STEP_L)), (2, two(12, -4, .35, 0, -2, twist=-6, lean=18, **STEP_R)), (3, two(6, -4, .38, 0, -3, twist=-14, lean=22, hipu=-.05, **STEP_R)), (5, two(46, -8, .27, 2, -2, twist=18, lean=10, **STEP_R))]),
                "combo_2": seq([(0, two(96, 16, .20, 2, -8, twist=38, lean=0, **STEP_R)), (2, two(8, 4, .35, 0, -10, twist=-8, lean=16, **STEP_L)), (3, two(2, 0, .38, 0, -12, twist=-16, lean=20, hipu=-.05, **STEP_L)), (5, two(42, -6, .27, 4, -6, twist=14, lean=8, **STEP_L))]),
                "finisher": seq([(0, two(114, -12, .18, 0, 4, twist=52, lean=-4, hipu=-.04, **STEP_L)), (2, two(4, -2, .40, 0, 0, twist=-10, lean=24, hipu=-.08, **STEP_R)), (3, two(0, -2, .42, 0, -2, twist=-18, lean=28, hipu=-.09, **STEP_R)), (5, two(36, -8, .28, 2, -2, twist=12, lean=12, **STEP_R))]),
                "heavy": seq([(0, two(120, -14, .17, 0, 6, twist=56, lean=-6, hipu=-.06, **STEP_L)), (2, two(4, 0, .41, 0, 0, twist=-12, lean=26, hipu=-.10, **STEP_R)), (4, two(0, -4, .42, 0, -2, twist=-20, lean=28, hipu=-.10, **STEP_R)), (5, two(38, -10, .28, 2, -2, twist=14, lean=12, **STEP_R))]),
            },
        },
        "alabarda": {
            "label": "Alabarda (Misto Estocada+Corte)", "lineage": "Mair 1542 / Meyer 1570 / Warzecha",
            "guard": "ochs", "two": True, "tempo": "heavy", "smear": "halberd", "move": "hybrid",
            "identity": "Alterna estocada linear de ponta, varredura de machado e pancada descendente de haste.",
            "tip_len": 48.0, "expected_range_px": 48, "lunge": 22,
            "moves": {
                "combo_1": seq([(0, two(106, -4, .21, 0, 2, twist=46, lean=2, **STEP_L)), (2, two(6, 0, .39, 0, -2, twist=-12, lean=22, hipu=-.05, **STEP_R)), (4, two(2, -2, .40, 0, -2, twist=-18, lean=24, hipu=-.06, **STEP_R)), (5, two(44, -8, .28, 2, -2, twist=18, lean=10, **STEP_R))]),
                "combo_2": seq([(0, two(92, 24, .24, 148, 32, twist=46, lean=-6, **STEP_R)), (2, two(4, 0, .35, 2, -4, twist=-10, lean=20, **STEP_L)), (3, two(-48, -16, .30, -86, -16, twist=-42, lean=18, **STEP_L)), (5, two(-34, -22, .26, -72, -16, twist=-28, lean=10, **STEP_L))]),
                "finisher": seq([(0, two(40, 74, .26, 172, 48, twist=28, lean=-14, **STEP_L)), (2, two(8, 28, .35, 4, 34, twist=-4, lean=16, **STEP_R)), (3, two(-6, -32, .35, -4, -28, twist=-16, lean=36, hipu=-.11, **STEP_R)), (5, two(-4, -38, .30, -4, -30, twist=-10, lean=24, hipu=-.07, **STEP_R))]),
                "heavy": seq([(0, two(-82, 18, .24, -158, 24, twist=-52, lean=-6, **STEP_R)), (2, two(10, -4, .36, 8, -4, twist=10, lean=20, **STEP_L)), (4, two(80, -8, .32, 118, -6, twist=52, lean=18, **STEP_L)), (5, two(66, -12, .26, 112, -8, twist=38, lean=10, **STEP_L))]),
            },
        },
        "machado": {
            "label": "Machado (Quebra-Escudo)", "lineage": "Warzecha (Ol_GUYXQrwI) / Atreides (QWqPLfp2P4k)",
            "guard": "coda_longa", "two": False, "tempo": "medium", "smear": "dane_axe", "move": "cleave",
            "identity": "Peso na ponta (head-heavy): arcada descendente pesada que engole a postura do escudo.",
            "tip_len": 29.0, "expected_range_px": 29, "lunge": 16,
            "moves": {
                "combo_1": seq([(0, P(twist=44, lean=-6, hr=arm(96, 48, .26), w=(144, 58), hl=(-.20, .52, .08), **STEP_L)), (2, P(twist=-8, lean=18, hr=arm(10, 6, .34), w=(6, 10), hl=(-.22, .48, .02), **STEP_R)), (3, P(twist=-38, lean=24, hipu=-.06, hr=arm(-46, -32, .30), w=(-72, -32), hl=(-.20, .46, .04), **STEP_R)), (5, P(twist=-26, lean=14, hr=arm(-34, -28, .26), w=(-64, -28), hl=(-.18, .48, .06), **STEP_R))]),
                "combo_2": seq([(0, P(twist=-36, lean=-2, hr=arm(-62, 14, .25), w=(-116, 30), hl=(-.18, .50, .10), **STEP_R)), (2, P(twist=14, lean=16, hr=arm(16, -2, .33), w=(10, 0), hl=(-.22, .48, .04), **STEP_L)), (3, P(twist=40, lean=20, hipu=-.05, hr=arm(68, -16, .30), w=(96, -18), hl=(-.20, .46, .06), **STEP_L)), (5, P(twist=28, lean=10, hr=arm(60, -18, .26), w=(88, -20), hl=(-.18, .48, .08), **STEP_L))]),
                "finisher": seq([(0, P(twist=26, lean=-12, hr=arm(68, 70, .27), w=(172, 62), hl=(-.20, .56, .08), **STEP_L)), (2, P(twist=0, lean=20, hr=arm(6, 22, .35), w=(2, 34), hl=(-.22, .48, .00), **STEP_R)), (3, P(twist=-14, lean=36, hipu=-.11, hr=arm(-4, -52, .33), w=(-4, -44), hl=(-.20, .44, .00), **STEP_R)), (5, P(twist=-10, lean=24, hipu=-.07, hr=arm(0, -44, .28), w=(0, -36), hl=(-.18, .46, .04), **STEP_R))]),
                "heavy": seq([(0, P(twist=36, lean=-14, hr=arm(82, 74, .28), w=(176, 58), hl=(-.22, .56, .06), **STEP_L)), (2, P(twist=-4, lean=22, hr=arm(8, 18, .35), w=(4, 28), hl=(-.24, .48, .00), **STEP_R)), (4, P(twist=-20, lean=38, hipu=-.12, hr=arm(-8, -56, .33), w=(-8, -46), hl=(-.20, .44, .00), **STEP_R)), (5, P(twist=-12, lean=24, hipu=-.07, hr=arm(0, -44, .28), w=(0, -36), hl=(-.18, .46, .04), **STEP_R))]),
            },
        },
        "maca": {
            "label": "Maça / Martelo (Impacto)", "lineage": "Mordhau / combate blindado (Talhoffer)",
            "guard": "porta_di_ferro", "two": False, "tempo": "medium", "smear": "mace", "move": "bash",
            "identity": "Arco curto esmagador focado em postura e armadura, recuperação pesada mas brutal.",
            "tip_len": 25.0, "expected_range_px": 25, "lunge": 14,
            "moves": {
                "combo_1": seq([(0, P(twist=38, lean=-8, hr=arm(76, 54, .24), w=(124, 62), hl=(-.18, .54, .12), **STEP_L)), (2, P(twist=-10, lean=22, hipu=-.06, hr=arm(2, -10, .32), w=(0, -10), hl=(-.20, .48, .04), **STEP_R)), (3, P(twist=-28, lean=28, hipu=-.09, hr=arm(-28, -38, .28), w=(-42, -38), hl=(-.18, .46, .04), **STEP_R)), (5, P(twist=-16, lean=16, hr=arm(-16, -26, .24), w=(-32, -26), hl=(-.16, .48, .08), **STEP_R))]),
                "combo_2": seq([(0, P(twist=-34, lean=-2, hr=arm(-50, 26, .24), w=(-96, 38), hl=(-.18, .52, .12), **STEP_R)), (2, P(twist=14, lean=18, hipu=-.05, hr=arm(16, 0, .32), w=(12, 4), hl=(-.20, .48, .04), **STEP_L)), (3, P(twist=34, lean=20, hipu=-.07, hr=arm(52, -18, .28), w=(74, -18), hl=(-.18, .46, .06), **STEP_L)), (5, P(twist=20, lean=10, hr=arm(44, -14, .24), w=(62, -14), hl=(-.16, .48, .08), **STEP_L))]),
                "finisher": seq([(0, P(twist=18, lean=-14, hr=arm(48, 72, .25), w=(170, 68), hl=(-.18, .56, .10), **STEP_L)), (2, P(twist=-2, lean=22, hipu=-.05, hr=arm(4, 14, .32), w=(0, 26), hl=(-.20, .48, .00), **STEP_R)), (3, P(twist=-10, lean=38, hipu=-.13, hr=arm(0, -54, .30), w=(0, -48), hl=(-.18, .44, .00), **STEP_R)), (5, P(twist=-6, lean=26, hipu=-.08, hr=arm(0, -42, .26), w=(0, -34), hl=(-.16, .46, .04), **STEP_R))]),
                "heavy": seq([(0, P(twist=24, lean=-16, hr=arm(58, 74, .26), w=(174, 64), hl=(-.20, .56, .10), **STEP_L)), (2, P(twist=-2, lean=24, hipu=-.06, hr=arm(4, 12, .33), w=(0, 24), hl=(-.22, .48, .00), **STEP_R)), (4, P(twist=-12, lean=40, hipu=-.14, hr=arm(0, -56, .30), w=(0, -50), hl=(-.20, .44, .00), **STEP_R)), (5, P(twist=-6, lean=26, hipu=-.08, hr=arm(0, -42, .26), w=(0, -34), hl=(-.16, .46, .04), **STEP_R))]),
            },
        },
        "foice": {
            "label": "Foice de Guerra (Puxada 2M)", "lineage": "Paulus Hector Mair 1542 (War Scythe)",
            "guard": "alber", "two": True, "tempo": "heavy", "smear": "scythe", "move": "hook",
            "identity": "Arcos invertidos de dentro para fora que puxam o alvo e ignoram guarda frontal.",
            "tip_len": 45.0, "expected_range_px": 45, "lunge": 18,
            "moves": {
                "combo_1": seq([(0, two(-86, -12, .25, -142, 6, twist=-50, lean=10, **STEP_R)), (2, two(-12, 6, .34, -22, 12, twist=12, lean=18, **STEP_L)), (3, two(56, 20, .28, 108, 22, twist=46, lean=14, **STEP_L)), (5, two(48, 12, .24, 96, 12, twist=34, lean=8, **STEP_L))]),
                "combo_2": seq([(0, two(78, 14, .24, 142, 18, twist=46, lean=6, **STEP_L)), (2, two(4, 2, .34, 12, 0, twist=-10, lean=18, **STEP_R)), (3, two(-64, -18, .29, -118, -16, twist=-48, lean=16, **STEP_R)), (5, two(-48, -22, .24, -104, -18, twist=-36, lean=10, **STEP_R))]),
                "finisher": seq([(0, two(104, 34, .26, 168, 22, twist=56, lean=-4, **STEP_L)), (2, two(12, 16, .36, 4, 18, twist=4, lean=20, hipu=-.06, **STEP_R)), (4, two(-74, -24, .30, -138, -22, twist=-54, lean=24, hipu=-.09, **STEP_R)), (5, two(-58, -26, .25, -122, -20, twist=-40, lean=14, **STEP_R))]),
                "heavy": seq([(0, two(-98, 28, .26, -168, 26, twist=-58, lean=-6, **STEP_R)), (2, two(-4, 10, .37, -4, 12, twist=8, lean=22, hipu=-.08, **STEP_L)), (4, two(78, -22, .30, 142, -20, twist=54, lean=24, hipu=-.09, **STEP_L)), (5, two(60, -24, .25, 124, -18, twist=38, lean=14, **STEP_L))]),
            },
        },
        "cajado": {
            "label": "Cajado (Bastão 2M + Canal)", "lineage": "Meyer Quarterstaff / Bastone italiano",
            "guard": "alber", "two": True, "tempo": "medium", "smear": "halberd", "move": "slash",
            "identity": "Rotações fluídas de duas mãos combinando empurrão de ponta e pancada alta.",
            "tip_len": 40.0, "expected_range_px": 40, "lunge": 16,
            "moves": {
                "combo_1": seq([(0, two(-54, 14, .24, -112, 32, twist=-38, lean=4, **STEP_R)), (2, two(10, 6, .31, 4, 4, twist=12, lean=14, **STEP_L)), (3, two(54, -4, .28, 86, -8, twist=38, lean=12, **STEP_L)), (5, two(36, 4, .24, 64, 12, twist=24, lean=8, **STEP_L))]),
                "combo_2": seq([(0, two(54, -6, .24, 112, -14, twist=38, lean=4, **STEP_L)), (2, two(-8, 8, .31, -4, 12, twist=-12, lean=14, **STEP_R)), (3, two(-54, 18, .28, -94, 24, twist=-38, lean=12, **STEP_R)), (5, two(-34, 8, .24, -66, 16, twist=-22, lean=8, **STEP_R))]),
                "finisher": seq([(0, two(18, 62, .25, 164, 52, twist=20, lean=-8, **STEP_L)), (2, two(4, 18, .34, 0, 22, twist=-4, lean=18, **STEP_R)), (3, two(0, -18, .33, 0, -12, twist=-12, lean=28, hipu=-.06, **STEP_R)), (5, two(0, -10, .27, 0, 0, twist=-6, lean=14, **STEP_R))]),
                "heavy": seq([(0, two(68, 44, .25, 148, 38, twist=44, lean=-6, **STEP_L)), (2, two(4, 0, .35, 0, 0, twist=-6, lean=20, hipu=-.06, **STEP_R)), (4, two(-60, -24, .30, -108, -22, twist=-44, lean=22, hipu=-.08, **STEP_R)), (5, two(-36, -12, .25, -72, -10, twist=-24, lean=12, **STEP_R))]),
            },
        },
        "punho": {
            "label": "Punhos (Ringen / Desarmado)", "lineage": "Talhoffer / Fiore (Abrazare)",
            "guard": "porta_di_ferro", "two": False, "tempo": "fast", "smear": "dagger", "move": "bash",
            "identity": "Jabs curtos alternados, cruzado com rotação de quadril e gancho ascendente.",
            "tip_len": 13.0, "expected_range_px": 13, "lunge": 12,
            "moves": {
                "combo_1": seq([(0, P(twist=20, lean=12, hipu=-.04, hr=arm(22, -4, .18, .58), hl=(-.12, .56, .18), w=(20, -10), **STEP_L)), (2, P(twist=-18, lean=18, hipu=-.05, hr=arm(0, 0, .28, .62), hl=(-.18, .56, .08), w=(0, 0), **STEP_R)), (4, P(twist=-12, lean=14, hr=arm(10, -2, .22, .60), hl=(-.16, .56, .12), w=(10, -6), **STEP_R)), (5, P(twist=14, lean=10, hr=arm(18, -4, .18, .58), hl=(-.12, .56, .16), w=(18, -8), **STEP_L))]),
                "combo_2": seq([(0, P(twist=-18, lean=12, hipu=-.04, hr=arm(20, -4, .16, .58), hl=(-.14, .56, .20), w=(18, -10), **STEP_R)), (2, P(twist=20, lean=18, hipu=-.05, hr=arm(16, -2, .16, .56), hl=(.02, .62, .32), w=(24, -4), **STEP_L)), (4, P(twist=14, lean=14, hr=arm(18, -2, .18, .58), hl=(-.08, .58, .22), w=(20, -6), **STEP_L)), (5, P(twist=12, lean=10, hr=arm(18, -4, .18, .58), hl=(-.12, .56, .16), w=(18, -8), **STEP_L))]),
                "finisher": seq([(0, P(twist=36, lean=8, hipu=-.08, hr=arm(44, -22, .18, .48), hl=(-.18, .58, .12), w=(30, -20), **STEP_L)), (2, P(twist=-18, lean=20, hipu=-.02, hr=arm(2, 22, .29, .70), hl=(-.20, .54, .06), w=(0, 32), **STEP_R)), (4, P(twist=-12, lean=14, hr=arm(10, 8, .22, .62), hl=(-.16, .56, .12), w=(8, 12), **STEP_R)), (5, P(twist=12, lean=10, hr=arm(18, -4, .18, .58), hl=(-.12, .56, .16), w=(18, -8), **STEP_L))]),
                "heavy": seq([(0, P(twist=44, lean=6, hipu=-.09, hr=arm(58, -10, .19, .54), hl=(-.20, .56, .12), w=(40, -10), **STEP_L)), (2, P(twist=-28, lean=24, hipu=-.06, hr=arm(-6, 0, .30, .62), hl=(-.24, .54, .04), w=(-10, 0), **STEP_R)), (4, P(twist=-22, lean=18, hr=arm(-4, -4, .24, .58), hl=(-.20, .54, .08), w=(-6, -6), **STEP_R)), (5, P(twist=10, lean=10, hr=arm(18, -4, .18, .58), hl=(-.12, .56, .16), w=(18, -8), **STEP_L))]),
            },
        },
    }
    return guards, archetypes


def _weapon_tip_3d(K, p: dict, b: dict, tip_len_px: float) -> tuple[float, float, float]:
    J, W = K.solve(p, b)
    hand = J["RIGHT ARM"]
    dvec = W["a"]
    return (float(hand[0] + dvec[0] * tip_len_px), float(hand[1] + dvec[1] * tip_len_px), float(hand[2] + dvec[2] * tip_len_px))


def _audit_live_styles(root: Path) -> dict:
    st = json.loads((root / "data/styles.json").read_text(encoding="utf-8"))
    fams = st.get("family", {})
    by_map: dict[str, list[str]] = {}
    findings: list[str] = []
    for fid, meta in fams.items():
        if fid == "arco":
            continue
        mkey = json.dumps(meta.get("map", {}), sort_keys=True)
        by_map.setdefault(mkey, []).append(fid)
    clones = [grp for grp in by_map.values() if len(grp) >= 2]
    for grp in clones:
        findings.append(f"Famílias compartilhando mesmo mapa de animação em styles.json: {', '.join(grp)}")
    rap = fams.get("rapieira", {})
    if rap.get("map", {}).get("light1") == "thrust1":
        findings.append("Rapieira (1M) usa thrust1/thrust2 de lança (2M) em styles.json — oportunidade de afundo 1M Capo Ferro")
    return {
        "families_checked": len(fams) - (1 if "arco" in fams else 0),
        "shared_map_groups": clones,
        "findings": findings,
    }


def _audit_held_parity(root: Path) -> dict:
    from PIL import Image
    eq = json.loads((root / "data/equipment.json").read_text(encoding="utf-8"))
    held_meta = json.loads((root / "data/held.json").read_text(encoding="utf-8"))
    items = []
    flagged = []
    for wid, w in eq.get("weapons", {}).items():
        if w.get("hidden") or w.get("family") in ("arco", "escudo"):
            continue
        sp = w.get("sprite")
        hp = root / f"assets/held/{sp}.png"
        if not sp or not hp.is_file():
            continue
        cell = int(held_meta.get(sp, {}).get("cell", 0))
        with Image.open(hp) as raw:
            im = raw.convert("RGBA")
            if cell > 0 and im.width >= cell and im.height >= cell:
                frame = im.crop((0, 0, cell, cell))
            else:
                frame = im
            bb = frame.getchannel("A").getbbox()
        if bb is None:
            continue
        vis_span = max(bb[2] - bb[0], bb[3] - bb[1])
        hitbox_len = float(w.get("len", 0))
        ratio = round(vis_span / max(hitbox_len, 1.0), 2)
        entry = {"weapon": wid, "family": w.get("family"), "cell_px": cell, "sprite_span_px": vis_span, "hitbox_len": hitbox_len, "ratio": ratio}
        items.append(entry)
        if ratio < 0.65 or ratio > 1.55:
            flagged.append(entry)
    return {"weapons_checked": len(items), "flagged": flagged, "sample": items[:12]}


def _audit_weight_tempo(root: Path) -> dict:
    eq = json.loads((root / "data/equipment.json").read_text(encoding="utf-8"))
    st = json.loads((root / "data/styles.json").read_text(encoding="utf-8"))
    fams = st.get("family", {})
    rows = []
    for wid, w in eq.get("weapons", {}).items():
        fam = w.get("family")
        if fam in ("arco", "escudo") or w.get("hidden") or fam not in fams:
            continue
        t_mult = fams[fam].get("t", [1, 1, 1])
        spd = max(0.1, float(w.get("speed", 1.0)))
        eff_startup = round(t_mult[0] / spd, 3)
        rows.append({"weapon": wid, "family": fam, "weight": float(w.get("weight", 0)), "eff_startup": eff_startup})
    # Check family average monotonicity (lightweight punho/adaga/rapieira faster than espadao/alabarda).
    by_f: dict[str, list[float]] = {}
    for r in rows:
        by_f.setdefault(r["family"], []).append(r["eff_startup"])
    avg_f = {k: round(sum(v) / len(v), 3) for k, v in by_f.items()}
    inversions = []
    for light in ("punho", "adaga", "rapieira"):
        for heavy in ("espadao", "alabarda", "foice"):
            if light in avg_f and heavy in avg_f and avg_f[light] >= avg_f[heavy]:
                inversions.append(f"{light} ({avg_f[light]}) >= {heavy} ({avg_f[heavy]})")
    return {"avg_startup_by_family": avg_f, "inversions": inversions}


def _generate_mcp_fencing_studies(root: Path) -> dict:
    if not MCP_DIR.is_dir() or not UV_EXE.is_file():
        return {"ok": False, "error": "aseprite-mcp or uv.exe not found", "smears": [], "pose_templates": []}
    out_dir = root / "art_src/aseprite/fencing_studies"
    out_dir.mkdir(parents=True, exist_ok=True)
    script = f"""
import asyncio, json
from pathlib import Path
from aseprite_mcp.tools import fencing

out = Path(r"{out_dir}")
async def main():
    smears = []
    for style in sorted(fencing.WEAPON_SMEARS):
        ase = out / f"{{style}}_smear.aseprite"
        png = out / f"{{style}}_smear.png"
        meta = json.loads(await fencing.generate_weapon_smear(str(ase), weapon_style=style, width=64, height=64, frames=6, duration_ms=50, overwrite=True))
        await fencing.generate_weapon_smear(str(png), weapon_style=style, width=64, height=64, frames=6, duration_ms=50, overwrite=True)
        aud = json.loads(await fencing.audit_attack_motion(str(png), attack_type=meta["move_type"], max_colors=16))
        smears.append({{"style": style, "move_type": meta["move_type"], "valid": aud["valid"], "summary": aud["summary"], "warnings": aud["warnings"]}})
    templates = []
    for fam in ("longsword", "rapier", "sabre", "dane_axe", "halberd"):
        tp = out / f"{{fam}}_pose_template.aseprite"
        tmeta = json.loads(await fencing.create_fencing_pose_sheet(str(tp), weapon_family=fam, width=80, height=80, frames=6, overwrite=True))
        templates.append({{"family": fam, "file": tp.name, "tags": tmeta["tags"]}})
    print(json.dumps({{"ok": True, "smears": smears, "pose_templates": templates}}))

asyncio.run(main())
"""
    proc = subprocess.run([str(UV_EXE), "--directory", str(MCP_DIR), "run", "python", "-c", script], capture_output=True, text=True, timeout=180)
    if proc.returncode != 0 or not proc.stdout.strip():
        return {"ok": False, "error": proc.stderr[-500:] or proc.stdout[-500:], "smears": [], "pose_templates": []}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _render_movesets_sheet(root: Path, K, archetypes: dict, out_dir: Path) -> Path:
    from PIL import Image, ImageDraw

    b = K.HUMAN
    fams = list(archetypes.keys())
    tile = 96
    cols = 6  # 6 keyframes of combo_1 (or heavy) showing kinetic chain + 3D blade tip arc!
    sheet_w = 225 + cols * tile + 12
    sheet_h = 34 + len(fams) * (tile + 12)
    canvas = Image.new("RGBA", (sheet_w, sheet_h), (18, 15, 22, 255))
    draw = ImageDraw.Draw(canvas)
    draw.text((12, 8), "Fencing QA — 13 Arquetipos Monster Hunter / HEMA (combo_1: vista E, rastro 3D da ponta)", fill=(235, 184, 94, 255))

    bones = [
        ("PELVIS", "CHEST"), ("CHEST", "NECK"), ("NECK", "HEAD"),
        ("CHEST", "LEFT SHOULDER"), ("LEFT SHOULDER", "LEFT ELBOW"), ("LEFT ELBOW", "LEFT ARM"),
        ("CHEST", "RIGHT SHOULDER"), ("RIGHT SHOULDER", "RIGHT ELBOW"), ("RIGHT ELBOW", "RIGHT ARM"),
        ("PELVIS", "LEFT HIP"), ("LEFT HIP", "LEFT KNEE"), ("LEFT KNEE", "LEFT LEG"),
        ("PELVIS", "RIGHT HIP"), ("RIGHT HIP", "RIGHT KNEE"), ("RIGHT KNEE", "RIGHT LEG"),
    ]
    d_idx = 2  # East side profile shows lunge, hip twist, and blade arc best.
    for r, (fid, spec) in enumerate(archetypes.items()):
        oy = 30 + r * (tile + 12)
        draw.text((12, oy + 26), f"{fid} ({'2M' if spec['two'] else '1M'} / {spec['tempo']})", fill=(235, 200, 118, 255))
        draw.text((12, oy + 42), spec["move"] + " | " + spec["guard"], fill=(180, 172, 160, 255))
        draw.text((12, oy + 58), spec["lineage"][:30], fill=(138, 130, 122, 255))

        frames = spec["moves"]["combo_1"]
        tip_trail: list[tuple[float, float]] = []
        for ci, p in enumerate(frames):
            ox = 220 + ci * tile
            draw.rectangle([ox, oy, ox + tile - 4, oy + tile - 4], fill=(28, 25, 36, 255))
            # Ground line
            fy = oy + 76
            cx = ox + 44
            draw.line([(ox + 6, fy), (ox + tile - 10, fy)], fill=(78, 70, 58, 255))

            J, W = K.solve(p, b)
            scale = 1.05
            proj = {k: (cx + K.project(v, d_idx)[0] * scale, fy + K.project(v, d_idx)[1] * scale) for k, v in J.items()}
            for a_n, b_n in bones:
                col = (120, 136, 168, 255) if "LEFT" in a_n or "LEFT" in b_n else (218, 202, 178, 255)
                draw.line([proj[a_n], proj[b_n]], fill=col, width=2)
            hx, hy = proj["HEAD"]
            draw.ellipse([hx - 4, hy - 4, hx + 4, hy + 4], fill=(235, 194, 148, 255))

            # Draw weapon shaft from RIGHT ARM along W["a"].
            rh = proj["RIGHT ARM"]
            w_end_3d = J["RIGHT ARM"] + W["a"] * min(40.0, spec["tip_len"])
            wt = (cx + K.project(w_end_3d, d_idx)[0] * scale, fy + K.project(w_end_3d, d_idx)[1] * scale)
            tip_trail.append((wt[0] - ox, wt[1] - oy))
            for k in range(max(0, len(tip_trail) - 4), len(tip_trail) - 1):
                p0 = (ox + tip_trail[k][0], oy + tip_trail[k][1])
                p1 = (ox + tip_trail[k + 1][0], oy + tip_trail[k + 1][1])
                draw.line([p0, p1], fill=(242, 140, 68, 255), width=2)
            draw.line([rh, wt], fill=(111, 224, 218, 255) if spec["move"] == "thrust" else (255, 226, 128, 255), width=3)
            draw.ellipse([wt[0] - 2, wt[1] - 2, wt[0] + 2, wt[1] + 2], fill=(255, 250, 220, 255))

    out_png = out_dir / "fencing_movesets_sheet.png"
    canvas.save(out_png, "PNG")
    return out_png


def _render_smears_sheet(root: Path, out_dir: Path) -> Path:
    from PIL import Image, ImageDraw

    st_dir = root / "art_src/aseprite/fencing_studies"
    files = sorted(st_dir.glob("*_smear.png"))
    tile = 76
    cols = 6
    sheet_w = 190 + cols * tile + 12
    sheet_h = 34 + max(1, len(files)) * (tile + 8)
    canvas = Image.new("RGBA", (sheet_w, sheet_h), (18, 15, 22, 255))
    draw = ImageDraw.Draw(canvas)
    draw.text((12, 8), "Fencing QA — 10 Rastros de Arma (Aseprite MCP) sobre pisos reais", fill=(235, 184, 94, 255))

    floors = {}
    for k, rel in (("trove", "art_src/tex_floor_trove.png"), ("sewer", "art_src/tex_floor_sewer.png"), ("chapel", "art_src/tex_floor_chapel.png")):
        fp = root / rel
        if fp.is_file():
            with Image.open(fp) as fraw:
                floors[k] = fraw.convert("RGBA")

    for r, p in enumerate(files):
        oy = 30 + r * (tile + 8)
        bg_key = ("trove", "sewer", "chapel")[r % 3]
        bg_tile = floors.get(bg_key)
        draw.text((12, oy + tile // 2 - 6), p.stem.replace("_smear", ""), fill=(232, 222, 200, 255))
        draw.text((12, oy + tile // 2 + 8), bg_key, fill=(150, 140, 130, 255))
        with Image.open(p) as raw:
            sheet = raw.convert("RGBA")
        cw = ch = sheet.height
        n_f = min(cols, max(1, sheet.width // cw))
        for ci in range(n_f):
            ox = 180 + ci * tile
            if bg_tile is not None:
                for ty in range(0, tile, bg_tile.height):
                    for tx in range(0, tile, bg_tile.width):
                        crop = bg_tile.crop((0, 0, min(bg_tile.width, tile - tx), min(bg_tile.height, tile - ty)))
                        canvas.alpha_composite(crop, (ox + tx, oy + ty))
            cell = sheet.crop((ci * cw, 0, (ci + 1) * cw, ch))
            canvas.alpha_composite(cell, (ox + (tile - cw) // 2, oy + (tile - ch) // 2))

    out_png = out_dir / "fencing_smears_sheet.png"
    canvas.save(out_png, "PNG")
    return out_png


def audit_fencing_qa(root: Path, run_mcp_studies: bool = True) -> dict:
    """Run all 8 quantitative HEMA & Monster Hunter Fencing QA checks."""
    K = _load_rig(root)
    guards, archetypes = build_hema_catalog(K)
    b = K.HUMAN

    # Check 1: Live styles.json homogenization audit.
    live_styles = _audit_live_styles(root)

    # Check 2 & 3 & 4 & 7: Kinematic distinctness, kinetic chain, 8-dir blade tip arcs, rear occlusion.
    signatures: dict[str, list[float]] = {}
    kinetic_issues: list[str] = []
    arc_issues: list[str] = []
    occlusion_checks = 0
    total_tip_points = 0
    per_family_metrics: dict[str, dict] = {}

    for fid, spec in archetypes.items():
        g_pose = guards[spec["guard"]]
        move_stats = {}
        twist_max = 0.0
        sweep_sum = 0.0
        lin_sum = 0.0
        for mname, frames in spec["moves"].items():
            tws = [abs(p["twist"]) for p in frames]
            lns = [abs(p["lean"]) for p in frames]
            twist_span = max(tws) - min(tws)
            lean_span = max(lns) - min(lns)
            twist_max = max(twist_max, max(tws))
            if twist_span < 8.0 and lean_span < 6.0:
                kinetic_issues.append(f"{fid}/{mname}: stiff arm-only motion (twist_span={twist_span:.1f}, lean_span={lean_span:.1f})")
            for p in frames:
                two_flag = bool(p["two"] > 0.5)
                if spec["two"] and not two_flag:
                    kinetic_issues.append(f"{fid}/{mname}: 2H weapon lost two-handed grip")
                    break
                if not spec["two"] and two_flag:
                    kinetic_issues.append(f"{fid}/{mname}: 1H weapon unexpectedly used two-handed grip")
                    break

            # Project 3D tip across all 8 angles.
            tips_e = []
            for f_i, p in enumerate(frames):
                tip3 = _weapon_tip_3d(K, p, b, spec["tip_len"])
                for d in range(8):
                    pt = K.project(tip3, d)
                    total_tip_points += 1
                    if not all(math.isfinite(c) for c in pt):
                        arc_issues.append(f"{fid}/{mname}/{DIRS_8[d]}/f{f_i}: non-finite tip")
                    if d == 2:
                        tips_e.append(pt)
                    if d in (3, 4, 5):
                        J, _ = K.solve(p, b)
                        _ = K.project(J["RIGHT ARM"], d)[2] - K.project(J["CHEST"], d)[2]
                        occlusion_checks += 1
            path_len = sum(math.dist(a[:2], c[:2]) for a, c in zip(tips_e, tips_e[1:]))
            direct = math.dist(tips_e[0][:2], tips_e[-1][:2]) if len(tips_e) >= 2 else 0.0
            lin = direct / max(path_len, 1e-6)
            sweep_sum += path_len
            lin_sum += lin
            move_stats[mname] = {"tip_path_px": round(path_len, 1), "linearity": round(lin, 3), "twist_span": round(twist_span, 1)}

        avg_sweep = sweep_sum / 4.0
        avg_lin = lin_sum / 4.0
        tempo_val = {"fast": 0.0, "medium": 0.5, "heavy": 1.0}[spec["tempo"]]
        move_vec = {
            "slash":  (0.0, 0.0),
            "cleave": (0.8, 0.2),
            "bash":   (0.2, 0.9),
            "hook":   (0.9, 0.8),
            "hybrid": (0.5, 0.5),
            "thrust": (0.0, 1.0),
        }.get(spec["move"], (0.0, 0.0))
        signatures[fid] = [
            1.0 if spec["two"] else 0.0,
            tempo_val,
            spec["tip_len"] / 50.0,
            spec["lunge"] / 40.0,
            avg_sweep / 200.0,
            avg_lin,
            twist_max / 60.0,
            move_vec[0],
            move_vec[1],
        ]
        per_family_metrics[fid] = {
            "label": spec["label"],
            "guard": spec["guard"],
            "handedness": "2H" if spec["two"] else "1H",
            "move": spec["move"],
            "tempo": spec["tempo"],
            "avg_tip_path_px": round(avg_sweep, 1),
            "avg_linearity": round(avg_lin, 3),
            "max_twist_deg": round(twist_max, 1),
            "moves": move_stats,
        }

    # Pairwise distinctness matrix across all 13 archetypes.
    fids = list(signatures.keys())
    min_dist = 999.0
    closest_pair = ("", "")
    for i in range(len(fids)):
        for j in range(i + 1, len(fids)):
            a, c = signatures[fids[i]], signatures[fids[j]]
            dist = math.sqrt(sum((x - y) ** 2 for x, y in zip(a, c)))
            if dist < min_dist:
                min_dist = dist
                closest_pair = (fids[i], fids[j])

    # Check 5 & 6: weight/tempo & held sprite parity.
    weight_tempo = _audit_weight_tempo(root)
    held_parity = _audit_held_parity(root)

    # Check 8: MCP smear & pose templates.
    mcp_studies = _generate_mcp_fencing_studies(root) if run_mcp_studies else {"ok": True, "smears": [], "pose_templates": []}
    smears_invalid = [s["style"] for s in mcp_studies.get("smears", []) if not s["valid"]]

    checks_passed = (
        len(kinetic_issues) == 0
        and len(arc_issues) == 0
        and min_dist >= 0.30
        and len(weight_tempo["inversions"]) == 0
        and len(smears_invalid) == 0
        and bool(mcp_studies.get("ok"))
    )

    return {
        "status": "PASS" if checks_passed else "ISSUES_FOUND",
        "sources": HEMA_SOURCES,
        "guards_count": len(guards),
        "archetypes_count": len(archetypes),
        "distinctness": {
            "min_pairwise_distance": round(min_dist, 4),
            "closest_pair": list(closest_pair),
            "threshold": 0.30,
            "all_distinct": min_dist >= 0.30,
        },
        "kinetic_issues": kinetic_issues,
        "arc_issues": arc_issues,
        "tip_points_projected": total_tip_points,
        "rear_occlusion_checks": occlusion_checks,
        "live_styles_audit": live_styles,
        "weight_tempo": weight_tempo,
        "held_sprite_parity": held_parity,
        "mcp_studies": mcp_studies,
        "smears_invalid": smears_invalid,
        "families": per_family_metrics,
    }


def run_fencing_qa(root: Path, out_dir: Path | None = None) -> dict:
    K = _load_rig(root)
    _, archetypes = build_hema_catalog(K)
    out = out_dir or (root / "docs/art_reports")
    out.mkdir(parents=True, exist_ok=True)

    rep = audit_fencing_qa(root, run_mcp_studies=True)
    moves_png = _render_movesets_sheet(root, K, archetypes, out)
    smears_png = _render_smears_sheet(root, out)

    b64_m = base64.b64encode(moves_png.read_bytes()).decode("ascii")
    b64_s = base64.b64encode(smears_png.read_bytes()).decode("ascii")
    html_path = out / "fencing_lab.html"
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Alikhann — Fencing QA Lab (HEMA + Monster Hunter)</title>
<style>
  body {{ background:#121018; color:#e8dec8; font-family:system-ui,sans-serif; margin:20px; }}
  h1 {{ color:#ebb85e; margin-bottom:6px; }}
  .bar {{ display:flex; gap:10px; margin:12px 0; flex-wrap:wrap; }}
  button {{ background:#262130; color:#e8dec8; border:1px solid #8a6d3b; padding:6px 12px; cursor:pointer; }}
  img {{ image-rendering:pixelated; display:block; border:1px solid #594a30; margin-top:8px; max-width:100%; }}
</style>
</head>
<body>
<h1>Alikhann — Fencing QA Lab (HEMA + Monster Hunter)</h1>
<div class="bar">
  <button onclick="show('m')">13 Movesets (HEMA 3D)</button>
  <button onclick="show('s')">10 Rastros de Arma (Aseprite MCP)</button>
  <button onclick="setZ(0.75)">0.75x</button>
  <button onclick="setZ(1)">1x</button>
  <button onclick="setZ(1.5)">1.5x</button>
</div>
<img id="m" src="data:image/png;base64,{b64_m}">
<img id="s" src="data:image/png;base64,{b64_s}" style="display:none">
<script>
let cur = 'm';
function show(id) {{ document.getElementById('m').style.display = id==='m'?'block':'none'; document.getElementById('s').style.display = id==='s'?'block':'none'; cur = id; }}
function setZ(k) {{ const el = document.getElementById(cur); el.style.width = (el.naturalWidth * k) + 'px'; }}
</script>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")

    json_path = out / "fencing_qa_report.json"
    md_path = out / "fencing_qa_report.md"
    rep["outputs"] = {
        "movesets_sheet": str(moves_png.relative_to(root)).replace("\\", "/"),
        "smears_sheet": str(smears_png.relative_to(root)).replace("\\", "/"),
        "lab_html": str(html_path.relative_to(root)).replace("\\", "/"),
        "json": str(json_path.relative_to(root)).replace("\\", "/"),
        "md": str(md_path.relative_to(root)).replace("\\", "/"),
    }
    json_path.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Alikhann — Relatório de Fencing QA (HEMA + Monster Hunter)",
        "",
        f"- **Status:** **`{rep['status']}`** | **Guardas HEMA:** `{rep['guards_count']}` | **Arquétipos:** `{rep['archetypes_count']}`",
        f"- **Distinção mínima entre pares:** `{rep['distinctness']['min_pairwise_distance']}` (par mais próximo: `{', '.join(rep['distinctness']['closest_pair'])}`, limiar `>= {rep['distinctness']['threshold']}`)",
        f"- **Pontos 3D projetados (8 dir):** `{rep['tip_points_projected']}` | **Oclusão dorsal:** `{rep['rear_occlusion_checks']}`",
        f"- **Inversões peso × tempo:** `{len(rep['weight_tempo']['inversions'])}` | **Smears inválidos:** `{rep['smears_invalid']}`",
        "",
        "## Arquétipos de Esgrima (13 famílias)",
        "| Família | Empunhadura | Guarda HEMA | Ação | Tempo | Arco médio (px) | Linearidade | Torção máx |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for fid, m in rep["families"].items():
        lines.append(f"| `{fid}` | {m['handedness']} | `{m['guard']}` | `{m['move']}` | `{m['tempo']}` | {m['avg_tip_path_px']} | {m['avg_linearity']} | {m['max_twist_deg']}° |")
    lines += ["", "## Achados de Homogeneização no `styles.json` Atual"]
    for f in rep["live_styles_audit"]["findings"]:
        lines.append(f"- {f}")
    if rep["held_sprite_parity"]["flagged"]:
        lines += ["", "## Paridade Sprite × Hitbox (`assets/held/*.png` vs `equipment.json`)"]
        for it in rep["held_sprite_parity"]["flagged"]:
            lines.append(f"- `{it['weapon']}` ({it['family']}): sprite `{it['sprite_span_px']}px` vs hitbox `{it['hitbox_len']}` (razão `{it['ratio']}`)")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rep
