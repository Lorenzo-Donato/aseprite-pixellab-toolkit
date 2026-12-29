"""Build modular combat outfit layers for A Ordem de Trov companions.

Generates:
  - assets/characters/human/skarg_coat.png      (weathered trench coat + grey scarf + dark trousers matching skarg/base.png)
  - assets/characters/human/juboganja_tunic.png (warm terracotta/ochre traveler vest + leather strap + linen trim)
  - art_src/aseprite/skarg_coat.aseprite        (editable 8-direction idle preview source with Alikhann palette)
  - art_src/aseprite/juboganja_tunic.aseprite   (editable 8-direction idle preview source with Alikhann palette)

Weapons are NEVER drawn on body/outfit sprites. Binary alpha only. Cyan never used outside mana.
"""
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from . import aseprite_cli

CELL = 80
COLS = 110


def _hex(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


INK = _hex("1d1021")
# Sampled directly from assets/characters/skarg/base.png idle front
SKARG_COAT = np.array([_hex(x) for x in ("251627", "3c232e", "533130", "754a36", "88593f", "926344")], np.uint8)
SKARG_SCARF = np.array([_hex(x) for x in ("3c3c3d", "4a4645", "614e4a", "767666", "a59483", "b7a48f")], np.uint8)
SKARG_PANTS = np.array([_hex(x) for x in ("1d1021", "2c1e2c", "372734", "4b393d", "5a4644", "6d5752")], np.uint8)

# Grounded traveler/scout vest for Juboganja (replacing placeholder red samurai laca_chest)
JUBO_VEST = np.array([_hex(x) for x in ("341b1a", "592c25", "8a4432", "b66041", "d8845a", "eda97c")], np.uint8)
JUBO_STRAP = np.array([_hex(x) for x in ("211518", "38221e", "56362b", "784d3a", "9a684d", "bc8a6a")], np.uint8)
JUBO_TRIM = np.array([_hex(x) for x in ("463935", "6c5850", "997e6e", "c3a893", "e2cbb4", "f3e3d0")], np.uint8)


def _head_anchors(root: Path) -> np.ndarray:
    rig = json.loads((root / "data/rig.json").read_text(encoding="utf-8"))
    heads = rig["chars"]["human"]["head"]
    return np.array([[(40 + q[0], 64 + q[1]) for q in d] for d in heads])


def _rel_coords(shape: tuple[int, int], anchors: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    h, w = shape
    y, x = np.mgrid[0:h, 0:w]
    ax = anchors[y // CELL, np.minimum(x // CELL, anchors.shape[1] - 1)]
    return x % CELL - ax[..., 0], y % CELL - ax[..., 1]


def _tone(lum: np.ndarray, mask: np.ndarray) -> np.ndarray:
    vals = lum[mask]
    lo = float(np.percentile(vals, 4)) if vals.size else 0.0
    hi = float(np.percentile(vals, 97)) if vals.size else 255.0
    return np.clip((lum - lo) / max(hi - lo, 1.0) * 4.2 + 0.6, 0.0, 5.0)


def _apply_ramp(rgb: np.ndarray, mask: np.ndarray, ramp: np.ndarray, k: np.ndarray) -> None:
    idx = np.clip(np.round(k), 0, 5).astype(int)
    rgb[mask] = ramp[idx[mask]]


def _hem_mask(mask: np.ndarray, ink: np.ndarray, fill: np.ndarray) -> np.ndarray:
    h, w = mask.shape
    fora = ~mask
    up = np.zeros_like(fill)
    up[:-2] = fill[:-2] & ink[1:-1] & fora[2:]
    up[:-1] |= fill[:-1] & fora[1:]
    y = np.arange(h)[:, None]
    return up & ((y % CELL) < CELL - 1)


def _build_skarg_coat(root: Path) -> Path:
    dst = root / "assets/characters/human/skarg_coat.png"
    anchors = _head_anchors(root)
    human = root / "assets/characters/human"
    # Base from full trench coat for continuous sleeves/skirt, strictly masked below neck (ry >= 3)
    # so zero human head pixels remain and Skarg's real Isok head/snout/ears/tail sit cleanly on top.
    arr = np.array(Image.open(human / "leather_full.png").convert("RGBA"))
    rx, ry = _rel_coords(arr.shape[:2], anchors)
    arr[ry < 3] = 0
    # Ensure leather gloves/boots/legs fill any seam gaps
    alpha = arr[..., 3]
    mask = alpha > 0
    arr[mask, 3] = 255
    arr[~mask] = 0
    f = arr[..., :3].astype(float)
    lum = f @ (0.3, 0.59, 0.11)
    ink = mask & (lum < 26)
    fill = mask & ~ink
    k = _tone(lum, fill)

    scarf = fill & (ry <= 6)
    pants = fill & (ry >= 25)
    coat = fill & ~scarf & ~pants
    hem = _hem_mask(mask, ink, fill) & coat

    rgb = arr[..., :3]
    rgb[ink] = INK
    _apply_ramp(rgb, coat, SKARG_COAT, k * 0.9 + 0.1)
    seam = coat & (ry >= 9) & (ry <= 22) & (rx == 0) & ((ry % 4) == 0)
    _apply_ramp(rgb, seam, SKARG_COAT, np.clip(k * 0.4, 0, 1))
    _apply_ramp(rgb, scarf, SKARG_SCARF, k * 0.85 + 0.2)
    _apply_ramp(rgb, pants, SKARG_PANTS, k * 0.82)
    _apply_ramp(rgb, hem, SKARG_COAT, np.full_like(k, 1.0))

    Image.fromarray(arr).save(dst)
    return dst


def _build_juboganja_tunic(root: Path) -> Path:
    src = root / "assets/characters/human/leather_chest.png"
    dst = root / "assets/characters/human/juboganja_tunic.png"
    anchors = _head_anchors(root)
    arr = np.array(Image.open(src).convert("RGBA"))
    alpha = arr[..., 3]
    mask = alpha > 0
    arr[mask, 3] = 255
    arr[~mask] = 0
    f = arr[..., :3].astype(float)
    lum = f @ (0.3, 0.59, 0.11)
    ink = mask & (lum < 26)
    fill = mask & ~ink
    rx, ry = _rel_coords(mask.shape, anchors)
    k = _tone(lum, fill)

    belt = fill & (ry >= 17) & (ry <= 19)
    strap = fill & (ry >= 3) & (ry <= 16) & (np.abs(rx * 1.15 + (ry - 10.5)) <= 1.2)
    trim = (_hem_mask(mask, ink, fill) & ~belt) | (fill & (ry <= 2))
    vest = fill & ~belt & ~strap & ~trim

    rgb = arr[..., :3]
    rgb[ink] = INK
    _apply_ramp(rgb, vest, JUBO_VEST, k * 0.88 + 0.2)
    _apply_ramp(rgb, strap, JUBO_STRAP, k * 0.8 + 0.2)
    _apply_ramp(rgb, belt, JUBO_STRAP, k * 0.65)
    buckle = belt & (rx == 0) & (ry == 18)
    _apply_ramp(rgb, buckle, JUBO_TRIM, np.full_like(k, 4.0))
    _apply_ramp(rgb, trim, JUBO_TRIM, k * 0.5 + 1.0)

    Image.fromarray(arr).save(dst)
    return dst


def _export_aseprite_preview(png_path: Path, ase_path: Path, palette: np.ndarray, exe: str) -> None:
    """Save an editable 8-direction idle preview .aseprite with named direction tags."""
    ase_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        strip_path = Path(td) / "strip.png"
        arr = np.array(Image.open(png_path).convert("RGBA"))
        # Assemble 8 directions of idle frame 0 horizontally (640x80)
        strip = np.zeros((CELL, CELL * 8, 4), np.uint8)
        for d in range(8):
            strip[:, d * CELL:(d + 1) * CELL] = arr[d * CELL:(d + 1) * CELL, 0:CELL]
        Image.fromarray(strip).save(strip_path)
        pal_lua = ",".join(f"{{{int(c[0])},{int(c[1])},{int(c[2])},255}}" for c in palette)
        lua = Path(td) / "build.lua"
        lua.write_text(f"""
local strip = Image{{ fromFile = {json.dumps(strip_path.as_posix())} }}
local spr = Sprite({CELL}, {CELL}, ColorMode.RGB)
local cols = {{ {{0,0,0,0}}, {{{INK[0]},{INK[1]},{INK[2]},255}}, {pal_lua} }}
local pal = Palette(#cols)
for i, c in ipairs(cols) do pal:setColor(i - 1, Color{{ r=c[1], g=c[2], b=c[3], a=c[4] }}) end
spr:setPalette(pal)
spr.layers[1].name = "outfit"
for f = 2, 8 do spr:newEmptyFrame() end
local dirs = {{ "S", "SE", "E", "NE", "N", "NO", "O", "SO" }}
for d = 1, 8 do
  local img = Image({CELL}, {CELL}, ColorMode.RGB)
  img:drawImage(strip, Point(-(d - 1) * {CELL}, 0))
  spr:newCel(spr.layers[1], d, img, Point(0, 0))
  local tag = spr:newTag(d, d)
  tag.name = dirs[d]
end
spr:saveAs({json.dumps(ase_path.as_posix())})
spr:close()
""", encoding="utf-8")
        subprocess.run([exe, "-b", "--script", str(lua)], check=True, capture_output=True, text=True, timeout=60)


# Shared IK uses heights relative to the shoulder. Skarg winds up over his right
# shoulder, extends on frame 4, follows through and recovers. No baked projectile.
THROW = (
    (10,  6, 0,    0,    (-.17,.49,.12), (.18,.48,.10), 0),
    (26,  4, .01,  .01,  (-.17,.61,.26), (.24,.68,-.02), 0),
    (48, -4, .012, .025, (-.12,.69,.39), (.27,.88,-.19), 0),
    (42, -2, .018, .035, (-.09,.69,.36), (.19,.99,-.16), 0),
    (-9, 14, .004, .030, (-.23,.61,.09), (.08,.86,.43), 0),
    (-30,22, 0,    .015, (-.24,.54,-.08),(-.08,.66,.43), 0),
    (-19,17, 0,    .005, (-.22,.47,-.04),(-.04,.49,.28), 0),
    ( 2,  9, 0,    0,    (-.18,.46,.09), (.13,.46,.14), 0),
)
THROW_MS = (55, 65, 80, 65, 45, 50, 65, 75)
RELEASE = 4


def throw_layers(root: Path) -> tuple[dict[str, Image.Image], dict]:
    """Build a separate, editable art study. Runtime actions remain unchanged."""
    from .archery import maps

    chars = root / "assets/characters"
    anchors = json.loads((root / "data/rig.json").read_text())["chars"]["isok"]["head"]
    with Image.open(chars / "isok/skin1.png") as skin:
        bare = skin.crop((0, 0, CELL, 8*CELL)).convert("RGBA")
    eyes = Image.new("RGBA", bare.size)
    with Image.open(chars / "head/isok_face1.png") as face:
        for d in range(8):
            dx, dy, _, i = anchors[d][0]
            eyes.alpha_composite(face.crop((i*56, 0, i*56+56, 56)), (40+dx-28, 64+dy-28+d*CELL))
    body = np.array(bare)
    iris = np.array(eyes)
    with Image.open(chars / "human/skarg_coat.png") as base:
        coat = np.array(base.crop((0, 0, CELL, 8*CELL)).convert("RGBA"))
    with Image.open(chars / "human/skarg_coat_2m.png") as base:
        legs = np.array(base.crop((0, 0, CELL, 8*CELL)).convert("RGBA"))
    with Image.open(chars / "isok/tail1_2m.png") as base:
        tail = np.array(base.crop((0, 0, CELL, 8*CELL)).convert("RGBA"))
    sheets = {k: Image.new("RGBA", (CELL*len(THROW), CELL*8)) for k in
              ("Casaco", "Focinho", "Olhos", "Cauda")}
    sockets = {"cell": CELL, "origin": [40, 64], "release": RELEASE, "ms": THROW_MS, "right": []}
    y, x = np.mgrid[:CELL, :CELL]
    for d in range(8):
        sockets["right"].append([])
        hx, hy = anchors[d][0][:2]
        for frame, key in enumerate(THROW):
            part, u, v, sock = maps(key, d)
            sockets["right"][-1].append(sock["r"])
            dx, dy = sock["offset"]
            art = coat[v,u].copy()
            art[part==0] = 0
            lower = part==1
            art[lower] = legs[y[lower]+CELL*d,x[lower]]
            art[lower & (y<46) & (abs(x-40)>6)] = 0
            art[part==3] = (*INK,255)
            art[(part==4) & (art[:,:,3]==0)] = (*SKARG_COAT[2],255)
            # Use the actual idle head, preserving the full width of the ears and snout.
            head = np.zeros_like(art)
            keep = (abs(x-40-hx-dx)<=10) & (y-64-hy-dy<=5) & (y-64-hy-dy>=-10)
            keep &= ((part < 3) | (abs(x-40-hx-dx)<4))
            head[keep] = body[y[keep]-dy+CELL*d, x[keep]-dx]
            # A raised wrist can pass behind the face but above the Isok ear
            # in the SW wind-up. Restore the glove cropped by the human head mask.
            wx, wy = (round(a) for a in sock["r"][:2])
            wrist = (x-40-wx)**2 + (y-64-wy)**2
            exposed = (art[:,:,3]==0) & (head[:,:,3]==0)
            art[exposed & (wrist<=5)] = (*INK,255)
            art[exposed & (wrist<=2)] = (*SKARG_COAT[2],255)
            at = (frame*CELL, d*CELL)
            eyes_only = np.zeros_like(art)
            eyes_only[keep] = iris[y[keep]-dy+CELL*d, x[keep]-dx]
            sheets["Olhos"].paste(Image.fromarray(eyes_only), at)
            sheets["Cauda"].paste(Image.fromarray(tail[CELL*d:CELL*(d+1)]), at)
            sheets["Casaco"].paste(Image.fromarray(art), at)
            sheets["Focinho"].paste(Image.fromarray(head), at)
    return sheets, sockets


def build_skarg_throw(root: Path, exe: str | None = None) -> Path:
    from .isok_helm import DIRS
    exe = exe or aseprite_cli.find_aseprite()
    if not exe:
        raise RuntimeError("Aseprite CLI not found")
    sheets, sockets = throw_layers(root)
    dest = root / "art_src/aseprite/skarg_throw.aseprite"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        for i, im in enumerate(sheets.values()):
            im.save(Path(td) / f"{i+1}.png")
        colors = sorted({c for layer in sheets.values() for _, c in layer.getcolors(65536) if c[3]})
        palette = ",".join("{%d,%d,%d}" % c[:3] for c in colors)
        script = Path(td) / "pose.lua"
        script.write_text(f"""
local spr = Sprite({CELL}, {CELL}, ColorMode.RGB)
local colors = {{{palette}}}
local pal=Palette(#colors+1)
pal:setColor(0, Color{{r=0,g=0,b=0,a=0}})
for i,c in ipairs(colors) do pal:setColor(i, Color{{r=c[1],g=c[2],b=c[3],a=255}}) end
spr:setPalette(pal)
local names = {{{','.join(json.dumps(k) for k in sheets)}}}
local dirs = {{{','.join(json.dumps(k) for k in DIRS)}}}
local ms = {{{','.join(map(str, THROW_MS))}}}
for f=2,#ms*#dirs do spr:newEmptyFrame() end
for i,name in ipairs(names) do
    local layer = i==1 and spr.layers[1] or spr:newLayer()
    layer.name = name
    local strip = Image{{fromFile={json.dumps(Path(td).as_posix())}.."/"..i..".png"}}
    for d=1,#dirs do
        for f=1,#ms do
            local num = (d-1)*#ms+f
            local tile = Image({CELL}, {CELL}, ColorMode.RGB)
            tile:drawImage(strip, Point(-(f-1)*{CELL}, -(d-1)*{CELL}))
            spr:newCel(layer,num,tile,Point(0,0))
            spr.frames[num].duration=ms[f]/1000
        end
    end
end
for d,name in ipairs(dirs) do
    local tag=spr:newTag((d-1)*#ms+1,d*#ms)
    tag.name=name
end
spr:saveAs({json.dumps(dest.as_posix())})
spr:close()
""",encoding="utf8")
        subprocess.run([exe, "-b", "--script", str(script)], check=True, timeout=60)
    dest.with_suffix(".json").write_text(json.dumps(sockets, indent=1)+"\n", encoding="utf8")
    return dest


def build_all(root: Path, exe: str | None = None) -> dict:
    skarg_png = _build_skarg_coat(root)
    jubo_png = _build_juboganja_tunic(root)
    exe = exe or aseprite_cli.find_aseprite()
    ase_files: list[str] = []
    if exe:
        skarg_ase = root / "art_src/aseprite/skarg_coat.aseprite"
        jubo_ase = root / "art_src/aseprite/juboganja_tunic.aseprite"
        _export_aseprite_preview(skarg_png, skarg_ase, np.vstack([SKARG_COAT, SKARG_SCARF, SKARG_PANTS]), exe)
        _export_aseprite_preview(jubo_png, jubo_ase, np.vstack([JUBO_VEST, JUBO_STRAP, JUBO_TRIM]), exe)
        ase_files = [str(skarg_ase.relative_to(root)), str(jubo_ase.relative_to(root))]
        ase_files.append(str(build_skarg_throw(root, exe).relative_to(root)))
    return {
        "outputs": [str(skarg_png.relative_to(root)), str(jubo_png.relative_to(root))],
        "aseprite_sources": ase_files,
        "size": [COLS * CELL, 8 * CELL],
    }
