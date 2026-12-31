"""Unit tests for Hair QA & Multi-Strand Overhaul Engine."""
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import customization_engine as ce
from tools.art_toolkit import hair_engine as he

ROOT = Path(__file__).resolve().parents[2]


class TestHairEngine(unittest.TestCase):
    def test_twelve_revisited_pack_hairs_valid(self) -> None:
        self.assertEqual(len(ce.NEW_HAIRS), 12)
        seen = set()
        for hid in ce.NEW_HAIRS:
            im = ce.generate_hair_or_cap(hid)
            self.assertEqual(im.size, (448, 56), hid)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), hid)
            if not hid.startswith("fungo_cab_"):
                px = im.load()
                for y in range(56):
                    for x in range(448):
                        r, g, b, a = px[x, y]
                        if a > 0:
                            self.assertTrue(r == g == b, f"{hid} non-gray ({r},{g},{b})")
            seen.add(im.tobytes())
        self.assertEqual(len(seen), 12)

    def test_hair_overhaul_pack_and_reports(self) -> None:
        pack = ROOT / "art_src/aseprite/hair_overhaul"
        if not pack.is_dir():
            self.skipTest("hair_overhaul pack not generated yet")
        for sid in he.COMPLEX_HAIR_IDS:
            png = pack / "new_complex" / f"{sid}.png"
            ase = pack / "new_complex" / f"{sid}.aseprite"
            self.assertTrue(png.is_file(), sid)
            self.assertTrue(ase.is_file(), sid)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (448, 56), sid)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), sid)

        self.assertTrue((ROOT / "docs/art_reports/hair_before_after_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/hair_complex_catalog_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/hair_macro_closeup_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/hair_qa_report.json").is_file())


if __name__ == "__main__":
    unittest.main()
