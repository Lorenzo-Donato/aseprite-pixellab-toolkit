"""Unit tests for Cavalry, Mounts & Stables Pack."""
import json
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import cavalry_engine as ce

ROOT = Path(__file__).resolve().parents[2]


class TestCavalryEngine(unittest.TestCase):
    def test_specs_defined(self) -> None:
        self.assertGreaterEqual(len(ce.MOUNT_SPECS), 6)
        self.assertEqual(len(ce.RIDER_SPECS), 5)
        self.assertEqual(len(ce.STABLE_PROPS), 5)

    def test_cavalry_pack_and_reports_exist(self) -> None:
        pack = ROOT / "art_src/aseprite/cavalry_pack"
        if not pack.is_dir():
            self.skipTest("cavalry_pack not generated yet")
        for stem, *_ in ce.MOUNT_SPECS:
            png = pack / "mounts" / f"{stem}.png"
            ase = pack / "mounts" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (ce.CW * 6, ce.CH * 8), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)
        for stem, *_ in ce.RIDER_SPECS:
            self.assertTrue((pack / "riders" / f"{stem}.png").is_file(), stem)
            self.assertTrue((pack / "riders" / f"{stem}.aseprite").is_file(), stem)
        for pt in ce.STABLE_PROPS:
            self.assertTrue((pack / "stables" / f"stable_{pt}.png").is_file(), pt)
            self.assertTrue((pack / "stables" / f"stable_{pt}.aseprite").is_file(), pt)

        sockets_p = ROOT / "docs/art_reports/cavalry_sockets.json"
        self.assertTrue(sockets_p.is_file())
        sk = json.loads(sockets_p.read_text(encoding="utf-8"))
        self.assertIn("mount_warhorse_iron", sk)
        self.assertIn("mount_strider_avian", sk)

        self.assertTrue((ROOT / "docs/art_reports/cavalry_mounts_turnaround_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/cavalry_multi_species_fit_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/cavalry_stables_diorama_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/cavalry_gaits_demo.gif").is_file())


if __name__ == "__main__":
    unittest.main()
