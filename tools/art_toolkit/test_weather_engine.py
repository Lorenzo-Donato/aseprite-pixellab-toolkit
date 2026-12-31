"""Unit tests for the Alikhann Top-Down Weather, Particles & Lightning Toolkit Engine."""
import json
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import weather_engine as we

ROOT = Path(__file__).resolve().parents[2]


class TestWeatherEngine(unittest.TestCase):
    def test_specs_and_weather_json(self) -> None:
        self.assertEqual(len(we.PARTICLE_SPECS), 10)
        self.assertEqual(len(we.LIGHTNING_SPECS), 5)
        self.assertEqual(len(we.OVERLAY_SPECS), 5)
        jp = ROOT / "data/weather.json"
        if jp.is_file():
            data = json.loads(jp.read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(data["presets"]), 12)
            self.assertEqual(len(data["themes"]), 5)

    def test_all_20_assets_and_reports_exist(self) -> None:
        pack = ROOT / "art_src/aseprite/weather_pack"
        if not pack.is_dir():
            self.skipTest("weather_pack not generated yet")
        for stem, _wt, w, h, n, *_ in we.PARTICLE_SPECS:
            png = pack / "particles" / f"{stem}.png"
            ase = pack / "particles" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (w * n, h), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)
        for stem, _var, w, h, n, *_ in we.LIGHTNING_SPECS:
            png = pack / "lightning" / f"{stem}.png"
            ase = pack / "lightning" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (w * n, h), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)
        for stem, _ov, w, h, n, *_ in we.OVERLAY_SPECS:
            png = pack / "overlays" / f"{stem}.png"
            ase = pack / "overlays" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (w * n, h), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)

        self.assertEqual(we.validate_weather_json(ROOT, pack), [])
        self.assertTrue((ROOT / "docs/art_reports/weather_particles_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/weather_biomes_showcase.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/weather_events_demo.gif").is_file())


if __name__ == "__main__":
    unittest.main()
