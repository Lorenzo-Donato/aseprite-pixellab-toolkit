"""Unit tests for the Alikhann 16+ Blood, Bleed & Poison Engine pack."""
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import blood_engine as be

ROOT = Path(__file__).resolve().parents[2]


class TestBloodEngine(unittest.TestCase):
    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_actor_blood_colors_extracted(self) -> None:
        cols = be.extract_actor_blood_colors(ROOT)
        self.assertGreaterEqual(len(cols), 4)
        self.assertEqual(cols[0][1], "#6b0a12")

    def test_all_14_assets_and_visual_reports_exist(self) -> None:
        pack = ROOT / "art_src/aseprite/blood_engine"
        if not pack.is_dir():
            self.skipTest("blood_engine pack not generated yet")
        for stem, _et, w, h, n, *_rest, chk_g in be.FX_SPECS:
            png = pack / "fx" / f"{stem}.png"
            ase = pack / "fx" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (w * n, h), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)
            if chk_g:
                px = im.load()
                for y in range(im.height):
                    for x in range(im.width):
                        r, g, b, a = px[x, y]
                        if a > 0:
                            self.assertTrue(r == g == b, f"{stem} non-gray ({r},{g},{b})")

        for stem, _dt, w, h, n, _tm in be.DECAL_SPECS:
            png = pack / "decals" / f"{stem}.png"
            ase = pack / "decals" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (w * n, h), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)

        self.assertTrue((ROOT / "docs/art_reports/blood_engine_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/blood_combat_showcase.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/blood_engine_demo.gif").is_file())


if __name__ == "__main__":
    unittest.main()
