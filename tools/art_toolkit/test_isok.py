"""Integration checks for Isok overlays and the separate Skarg throw study."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from . import aseprite_cli, companion_outfit as outfit, isok_helm as gear

ROOT = Path(__file__).resolve().parents[2]
HEADS = ROOT / "assets/characters/head"
SOURCES = ROOT / "art_src/aseprite"


def sheet(path):
    with Image.open(path) as im:
        return np.array(im.convert("RGBA"))


def connected(mask):
    points = set(zip(*np.where(mask)))
    if not points:
        return False
    pending = [points.pop()]
    while pending:
        y, x = pending.pop()
        for i in range(y-1, y+2):
            for j in range(x-1, x+2):
                if (i, j) in points:
                    points.remove((i, j))
                    pending.append((i, j))
    return not points


class TestIsok(unittest.TestCase):
    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_live_head_layers(self):
        self.assertEqual(len(gear.MATERIALS), 5)
        silhouettes = set()
        for style in gear.MATERIALS:
            grids = [gear._custom_grid(style, d) for d in range(8)]
            w, h, rgba = gear._paint_strip(grids, style=style)
            self.assertEqual((w, h), (448, 56))
            pixels = np.frombuffer(rgba, dtype=np.uint8).reshape(h, w, 4)
            silhouettes.add(pixels[..., 3].tobytes())
            self.assertEqual(set(np.unique(pixels[..., 3])), {0, 255})
            for sex in ("isok", "isok_f"):
                atlas = sheet(HEADS / f"{sex}_{style}.png")
                self.assertTrue(np.array_equal(atlas, pixels))
                for d, tile in enumerate(np.hsplit(atlas, 8)):
                    mask = tile[:, :, 3] != 0
                    self.assertTrue(connected(mask), (style, sex, d))
                    # Ear centers from the rig at idle, indexed S to SW.
                    x, y = ((-6,-3),(-6,-3),(-4,-3),(-5,-3),(5,-3),(5,-3),(3,-3),(5,-3))[d]
                    self.assertFalse(mask[y+28,x+28], (style, sex, d))
                    for skin in range(3):
                        eyes = sheet(HEADS / f"{sex}_face{skin}.png")
                        iris = np.hsplit(eyes, 8)[d][28:30,:,3] != 0
                        if d == 0:
                            iris[:,27:29] = False  # bridge of nose
                        self.assertFalse((iris & mask[28:30]).any(), (style, sex, skin, d))
        self.assertEqual(len(silhouettes), len(gear.MATERIALS))

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_throw_sockets(self):
        layers, meta = outfit.throw_layers(ROOT)
        stored = json.loads((SOURCES / "skarg_throw.json").read_text())
        self.assertEqual(json.loads(json.dumps(meta)), stored)
        self.assertEqual(len(meta["right"]), 8)
        self.assertEqual(sum(meta["ms"]), 500)
        for name, im in layers.items():
            self.assertEqual(im.size, (640, 640), name)
            self.assertEqual(set(np.unique(np.array(im)[:,:,3])), {0, 255})
        mask = np.logical_or.reduce([np.array(im)[:,:,3] > 0 for im in layers.values()])
        for d, row in enumerate(meta["right"]):
            for frame, (x,y,*_) in enumerate(row):
                self.assertTrue(connected(mask[d*80:d*80+80, frame*80:frame*80+80]), (d, frame))
                u, v = 40+round(x)+frame*80, 64+round(y)+d*80
                self.assertEqual(layers["Casaco"].getpixel((u,v))[3],255,(d,frame))
        self.assertLess(meta["right"][2][2][0], -5)
        self.assertGreater(meta["right"][2][meta["release"]][0], 18)

    @unittest.skipUnless(aseprite_cli.find_aseprite(), "Aseprite CLI unavailable")
    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_sources_match_png(self):
        with tempfile.TemporaryDirectory() as td:
            for name in [f"isok_{s}" for s in gear.MATERIALS] + ["skarg_throw"]:
                source = SOURCES / f"{name}.aseprite"
                actual = Path(td) / f"{name}.png"
                info = aseprite_cli.inspect_file(source)["data"]
                self.assertEqual([t["name"] for t in info["tags"]], gear.DIRS)
                self.assertTrue(aseprite_cli.export_spritesheet(source,actual)["ok"])
                if name == "skarg_throw":
                    art = Image.new("RGBA", (640,640))
                    for layer in outfit.throw_layers(ROOT)[0].values():
                        art.alpha_composite(layer)
                    expected = np.hstack(np.vsplit(np.array(art), 8))
                else:
                    expected = sheet(HEADS / f"{name}.png")
                self.assertTrue(np.array_equal(expected,sheet(actual)), name)
