"""Unit tests for Alikhann Environment, Flora, Crops, Produce Icons & Enterable Mountains Toolkit."""
import json
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import environment_engine as ee

ROOT = Path(__file__).resolve().parents[2]


class TestEnvironmentEngine(unittest.TestCase):
    def test_catalog_specs_and_json_parity(self) -> None:
        self.assertEqual(len(ee.TREE_SPECS), 8)
        self.assertEqual(len(ee.CROP_SPECS), 8)
        self.assertEqual(len(ee.MOUNTAIN_SPECS), 5)
        self.assertEqual(len(ee.PRODUCE_SPECS), 15)
        env_p = ROOT / "data/environment.json"
        if env_p.is_file():
            env_d = json.loads(env_p.read_text(encoding="utf-8"))
            self.assertEqual(len(env_d["produce"]), 15)
            self.assertGreaterEqual(len(env_d["enterable_mountains"]), 4)

    def test_all_36_assets_and_reports_exist(self) -> None:
        pack = ROOT / "art_src/aseprite/environment_pack"
        if not pack.is_dir():
            self.skipTest("environment_pack not generated yet")
        for sub, specs in (
            ("trees", ee.TREE_SPECS),
            ("crops", ee.CROP_SPECS),
            ("mountains", ee.MOUNTAIN_SPECS),
        ):
            for spec in specs:
                stem, _kind, w, h = spec[0], spec[1], spec[2], spec[3]
                png = pack / sub / f"{stem}.png"
                ase = pack / sub / f"{stem}.aseprite"
                self.assertTrue(png.is_file(), stem)
                self.assertTrue(ase.is_file(), stem)
                with Image.open(png) as raw:
                    im = raw.convert("RGBA")
                self.assertEqual(im.size, (w, h), stem)
                self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)

        for stem, _it in ee.PRODUCE_SPECS:
            png = pack / "produce" / f"{stem}.png"
            ase = pack / "produce" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (28, 28), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)

        self.assertEqual(ee.validate_environment_json(ROOT, pack), [])
        self.assertTrue((ROOT / "docs/art_reports/environment_flora_crops_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/environment_mountains_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/environment_world_diorama.png").is_file())


if __name__ == "__main__":
    unittest.main()
