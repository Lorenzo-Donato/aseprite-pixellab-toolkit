"""Custom Isok headgear generator (8 directions, 56x56 cells, snout visor + ear cutouts)."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from . import aseprite_cli, png_io

DIRS = ["S", "SE", "E", "NE", "N", "NO", "O", "SO"]
CELL = 56

OUTLINE = (26, 27, 34, 255)
STEEL_DK = (58, 63, 74, 255)
STEEL_MD = (84, 92, 106, 255)
STEEL_LT = (122, 132, 148, 255)
STEEL_HI = (158, 168, 184, 255)
BRONZE_DK = (108, 76, 36, 255)
BRONZE_MD = (156, 114, 54, 255)
BRONZE_HI = (202, 156, 86, 255)

# Pixel art templates (16x13 anchored at x=20, y=22 inside 56x56 cell):
# .=transparent, O=outline, d=dark steel, m=mid steel, l=light steel, h=highlight, b=bronze dk, g=bronze md, y=bronze hi
S_VIEW = [
    "................",
    ".....OOOOOO.....",
    "....OllhhllO....",
    "...OlmllllmmO...",
    "...OmmlllmmmO...",
    "..OOgyggggygOO..",
    "..ObO..gg..ObO..",
    ".OdmO..gy..OmdO.",
    ".OdmO......OmdO.",
    ".OdmO......OmdO.",
    "..Ogb......bgO..",
    "...OO......OO...",
    "................",
]

SE_VIEW = [
    "................",
    ".....OOOOOO.....",
    "....OllhhmlO....",
    "...OdmlmllmmO...",
    "...OdmmmmmmmO...",
    "..OOdbgbyygOO...",
    "..OddmO..OgyO...",
    ".OddmmO...Ogg...",
    ".OddmmO....OO...",
    "..OdmmgO........",
    "..OOggbO........",
    "...OOOOO........",
    "................",
]

E_VIEW = [
    "................",
    ".....OOOOOO.....",
    "....OllhhmlO....",
    "...OdmllllmmO...",
    "...OdmmmmmmmO...",
    "..OOdmmgyyygO...",
    ".OddmmmO..OggO..",
    ".OddmmmO...OO...",
    ".OddmmdO........",
    "..OddmmgO.......",
    "...OgggbO.......",
    "....OOOOO.......",
    "................",
]

NE_VIEW = [
    "................",
    ".....OOOOOO.....",
    "....OdmllmmO....",
    "...OddmllmmmO...",
    "..OOddmmmmmmO...",
    "..OddmllllmmO...",
    "..OddmmmmmmO....",
    ".OddmmmmmmdO....",
    ".OdgbyggbgOO....",
    "..OObbbbggO.....",
    "....OOOOOO......",
    "................",
    "................",
]

N_VIEW = [
    "................",
    ".....OOOOOO.....",
    "....OmmllmmO....",
    "...OdmllllmdO...",
    "...OdmmllmmmdO..",
    "..OddmmmmmmddO..",
    "..OddmmllmmddO..",
    "..OddmmmmmmddO..",
    ".OdbbggggggbbdO.",
    ".OObbbbbbbbbbOO.",
    "...OOOOOOOOOO...",
    "................",
    "................",
]

PALETTE_MAP = {
    ".": (0, 0, 0, 0),
    "O": OUTLINE,
    "d": STEEL_DK,
    "m": STEEL_MD,
    "l": STEEL_LT,
    "h": STEEL_HI,
    "b": BRONZE_DK,
    "g": BRONZE_MD,
    "y": BRONZE_HI,
}


def _flip_rows(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def _cell_grids() -> list[list[str]]:
    return [
        S_VIEW,             # 0: S
        SE_VIEW,            # 1: SE
        E_VIEW,             # 2: E
        NE_VIEW,            # 3: NE
        N_VIEW,             # 4: N
        _flip_rows(NE_VIEW),  # 5: NO
        _flip_rows(E_VIEW),   # 6: O
        _flip_rows(SE_VIEW),  # 7: SO
    ]


# Keys are material ramp, then accent ramp. Ears use the live skin underneath.
MATERIALS = {
    "helm_black": "190f20 29243a 46435a 777589 adb1bf 74302b b95d3a eaae59",
    "helm_kettle": "271522 553022 84522f bb7e3e e8b55f 653521 d69741 ffe59e",
    "helm_kabuto": "220f1d 56131f 8f2226 be3932 e56945 98511d e6a238 ffec89",
    "hood_leather": "261422 472327 67382c 925939 ba8050 522429 a96638 ecc183",
    "hood_wolf": "241925 483338 765850 a58972 dbc5a1 67504c c6ae93 fce8bd",
}


def _custom_grid(style: str, direction: int) -> list[str]:
    """Stamp visor, cheek guards and crown around the actual Isok eye sockets."""
    view = min(direction, 8 - direction)
    rows = [list("." * 24) for _ in range(22)]

    def stamp(x: int, y: int, *lines: str) -> None:
        for j, line in enumerate(lines):
            for i, c in enumerate(line):
                if c != ".":
                    rows[y + j + 12][x + i + 12] = c

    # A narrower crown leaves both front ear openings clear. In profile, the
    # near ear lies in front of the shell, so the brow sits below its base.
    cx = -1 if view == 1 else 0
    stamp(cx - 4, -6, "..OOOO..", ".OlhlmO.", "OlllmmdO", "OlmmmddO", "OmmmdddO")
    if view == 2:
        for y in range(-4, -1):
            for x in range(-5, -1):
                rows[y+12][x+12] = "."
    if view == 3:
        for y in range(-4, -1):
            rows[y+12][8] = "."
    stamp(-5, -1, ["OgggyygggO", "OmmgggyygO", "OddmgggyygO", "OddmmmmmggO", "OddmmmmddO"][view])
    if view == 0:
        stamp(-5, 0, "Om......mO", "Om......mO", "Od......dO", "Ob......bO", ".O......O.")
    elif view in (1, 2):
        stamp(-5, 0, "OmdO", "OmmO", "OmmO", "OdmgO", ".OOO")
        stamp(3 if view == 1 else 4, 0, "gO", "bO")
    else:
        stamp(-5, 0, "OdmmmmmdmO", "OddmmmmddO", ".ObggggbO", "..OOOOOO")
    if style == "helm_black":
        # Riveted dark bronze visor and red horsehair crest.
        stamp([-2, -4, -6, -3, -2][view], -10, *[
            (".OO.", "ObgO", "OggO", ".bbO", ".gbO"),
            ("..OOO", ".ObggO", "ObggbO", "ObbO", ".OO"),
            ("...OOOO", "..ObgggO", ".ObggbbO", "ObbOOOO", "OO"),
            (".OOOO", "ObggbO", "ObggbO", "ObbbO", ".OO"),
            (".OO.", "ObgO", "OggO", "ObbO", ".bbO")][view])
        if view == 0:
            stamp(-1, -5, "yg", "gb", "gb", "gb", "yy", "gb", "gb", "bb")
        elif view >= 3:
            stamp(-1, -4, "gb", "gb", "gb", "gb", "gb", "bb")
        else:
            stamp(view, -4, "yg", "gb", "gb")
    elif style == "helm_kettle":
        stamp(cx - 3, -7, ".OOOO.", "OyhhlO", "hhlmmd")
        stamp(-8, -2, ".OmmllhhllmmddO.", "ObggyyggggggggbO")
        if view <= 2:
            stamp(-5, 0, "Og", "Od", "Og", "OO")
        if view == 0:
            stamp(2, 0, ".gO", ".dO", ".gO", ".OO")

    elif style == "helm_kabuto":
        # Separate lacquer lames and a raised brass crest.
        if view == 0:
            stamp(-5, -9, "yy......yy", ".yg....gy", ".yg....gy", "..yg..gy", "...gyyg", "....gg", "....bb")
        elif view < 3:
            stamp(view - 1, -9, "....yy", "....yg", "...yg", "y.gy", ".yg", ".gb")
        if view == 0:
            for y in (0, 2, 4):
                stamp(-7, y, "OhlO......OlmO", "OddO......OddO")
        else:
            band = "OhllmO" if view < 3 else "OllllllmmmmO"
            for y in (0, 2, 4):
                stamp(-7 if view < 3 else -6, y, band, "O" + "d"*(len(band)-2) + "O")
    elif style == "hood_leather":
        stamp(cx - 4, -7, "...OOOO", "..OhlldO", ".OlmlmdO")
        stamp(-5, -1, "OdlhlllmmdO")
        if view < 3:
            stamp(-6, 1, "OlO", "Omd", "Odm", "OmmO")
        stamp(-7, 5, "..OlllmmmmddO", ".OmmdddmmmlmdO", "OdlmmmllyggddO", ".OOddmmmgbbdO", "...OOOOOOOOO")
        if view >= 3:
            stamp(-5, 2, "OdmmmmmdmO", "OdmmmmdmdO", "OdmllmdddO")
    elif style == "hood_wolf":
        stamp(cx - 4, -9, "O......O", "OlO..OlO", "OhmOOmlO", "OdhhhmdO", ".ydbbdy", "..mOOm", "...dd")
        stamp(-5, -1, "OghllhhllgO")
        if view < 3:
            stamp(-4, -4, "OhdbbdhO", ".lyOOyl", "..gOOg")
            stamp(-6, 0, "Oyl", ".yO", "Ohd", "OllO", ".OmmdO", "..OgO")
            if view == 0:
                stamp(3, 0, "lyO", "Oy", "dhO", "llO", "mO")
        else:
            stamp(-5, 1, "OdlhmmlddO", ".OmlhlmmO", "..OllmmO", "..OdmdO", "...OdO")
    if view == 1:
        rows[12][10] = '.'  # SE eyelash of the female Isok.
    return ["".join(reversed(r) if direction > 4 else r) for r in rows]


def _paint_strip(grids: list[list[str]], trim_only: bool = False, steel_only: bool = False, style: str = 'helm_iron') -> tuple[int, int, bytearray]:
    w, h = CELL * 8, CELL
    buf = png_io.make_canvas(w, h, (0, 0, 0, 0))
    palette = PALETTE_MAP
    if style in MATERIALS:
        palette = {k: (*bytes.fromhex(c), 255) for k, c in zip("Odmlhbgy", MATERIALS[style].split())}
    for d, rows in enumerate(grids):
        ox = d * CELL + (CELL - len(rows[0])) // 2
        oy = 22 if style == 'helm_iron' else 16
        for ry, row in enumerate(rows):
            for rx, ch in enumerate(row):
                if ch == ".":
                    continue
                is_trim = ch in ("b", "g", "y")
                if trim_only and not is_trim:
                    continue
                if steel_only and is_trim:
                    continue
                png_io.set_pixel(w, h, buf, ox + rx, oy + ry, palette[ch])
    return w, h, buf


def _make_aseprite(style: str, steel_png: Path, trim_png: Path, out_ase: Path) -> bool:
    exe = aseprite_cli.find_aseprite()
    if not exe:
        return False
    colors = MATERIALS.get(style)
    palette = [bytes.fromhex(c) for c in colors.split()] if colors else list(PALETTE_MAP.values())[1:]
    palette_lua = ",".join("{%d,%d,%d}" % tuple(c[:3]) for c in palette)
    lua = f"""
local spr = Sprite({CELL}, {CELL}, ColorMode.RGB)
local swatches = {{{palette_lua}}}
local pal = Palette(#swatches + 1)
pal:setColor(0, Color{{r=0,g=0,b=0,a=0}})
for i,c in ipairs(swatches) do pal:setColor(i,Color{{r=c[1],g=c[2],b=c[3],a=255}}) end
spr:setPalette(pal)
local steel = Image{{fromFile={json.dumps(steel_png.as_posix())}}}
local trim = Image{{fromFile={json.dumps(trim_png.as_posix())}}}
local l_steel = spr.layers[1]
l_steel.name = "{style}"
local l_trim = spr:newLayer()
l_trim.name = "Borda"
local dirs = {{{",".join(json.dumps(d) for d in DIRS)}}}
for i = 1, 8 do
  local f = (i == 1) and spr.frames[1] or spr:newEmptyFrame()
  local c1 = Image({CELL}, {CELL}, ColorMode.RGB)
  c1:drawImage(steel, Point(-((i - 1) * {CELL}), 0))
  spr:newCel(l_steel, f, c1, Point(0, 0))
  local c2 = Image({CELL}, {CELL}, ColorMode.RGB)
  c2:drawImage(trim, Point(-((i - 1) * {CELL}), 0))
  spr:newCel(l_trim, f, c2, Point(0, 0))
end
for i = 1, 8 do
  local tag = spr:newTag(i, i)
  tag.name = dirs[i]
end
spr:saveAs({json.dumps(out_ase.as_posix())})
"""
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False, encoding="utf-8") as tf:
        tf.write(lua)
        script = Path(tf.name)
    try:
        out_ase.parent.mkdir(parents=True, exist_ok=True)
        res = subprocess.run([str(exe), "-b", "--script", str(script)], capture_output=True, text=True, check=False)
        return res.returncode == 0 and out_ase.is_file()
    finally:
        script.unlink(missing_ok=True)


def _build_one(root: Path, style: str) -> dict:
    grids = _cell_grids() if style == 'helm_iron' else [_custom_grid(style, d) for d in range(8)]
    w, h, full = _paint_strip(grids, style=style)
    # Keep the CLI report compatible with the iron helm generator.
    lone = 0
    for y in range(h):
        for x in range(w):
            if full[4 * (y * w + x) + 3] == 0:
                continue
            nbrs = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and full[4 * (ny * w + nx) + 3] > 0:
                        nbrs += 1
            if nbrs == 0:
                lone += 1
    out_m = root / f"assets/characters/head/isok_{style}.png"
    out_f = root / f"assets/characters/head/isok_f_{style}.png"
    png_io.write_png(out_m, w, h, full)
    png_io.write_png(out_f, w, h, full)

    with tempfile.TemporaryDirectory() as td:
        _, _, st_buf = _paint_strip(grids, style=style, steel_only=True)
        _, _, tr_buf = _paint_strip(grids, style=style, trim_only=True)
        sp = Path(td) / "steel.png"
        tp = Path(td) / "trim.png"
        png_io.write_png(sp, w, h, st_buf)
        png_io.write_png(tp, w, h, tr_buf)
        ase_ok = _make_aseprite(style, sp, tp, root / f"art_src/aseprite/isok_{style}.aseprite")

    return {
        "outputs": [str(out_m.relative_to(root)), str(out_f.relative_to(root))],
        "aseprite_saved": ase_ok,
        "size": [w, h],
        "lone_pixels": lone,
    }


def build_isok_helm(root: Path) -> dict:
    variants = {name: _build_one(root, name) for name in ("helm_iron", *MATERIALS)}
    return {
        "outputs": [p for v in variants.values() for p in v["outputs"]],
        "aseprite_saved": all(v["aseprite_saved"] for v in variants.values()),
        "lone_pixels": sum(v["lone_pixels"] for v in variants.values()),
        "size": [CELL * 8, CELL],
        "variants": variants,
    }
