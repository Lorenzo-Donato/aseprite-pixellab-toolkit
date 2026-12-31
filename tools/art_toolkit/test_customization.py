"""Unit tests for customization_engine (72 faces, 8 Kobold frills, 12 hairs/caps, 12 accessories)."""
import tempfile
import unittest
from pathlib import Path

from tools.art_toolkit import customization_engine as ce

ROOT = Path(__file__).resolve().parents[2]


class TestCustomizationEngine(unittest.TestCase):
    def test_72_faces_distinct_and_binary_alpha(self) -> None:
        self.assertEqual(len(ce.SPECIES_LIST), 9)
        self.assertEqual(len(ce.FACE_STYLES), 4)
        total = 0
        for sp in ce.SPECIES_LIST:
            for g in ce.GENDERS:
                seen = set()
                for st in ce.FACE_STYLES:
                    im = ce.generate_face_strip(sp, g, st)
                    self.assertEqual(im.size, (448, 56), f"{sp}_{g}_{st}")
                    self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()))
                    seen.add(im.tobytes())
                    total += 1
                self.assertEqual(len(seen), 4, f"Duplicate face style in {sp}_{g}")
        self.assertEqual(total, 72)

    def test_kobold_frills_grayscale_and_binary(self) -> None:
        self.assertEqual(len(ce.KOBOLD_FRILLS), 8)
        for fid in ce.KOBOLD_FRILLS:
            im = ce.generate_kobold_frill(fid)
            self.assertEqual(im.size, (448, 56), fid)
            px = im.load()
            for y in range(56):
                for x in range(448):
                    r, g, b, a = px[x, y]
                    self.assertIn(a, (0, 255))
                    if a > 0:
                        self.assertEqual((r, g, b), (r, r, r), f"{fid} non-gray ({r},{g},{b})")

    def test_hairs_and_accessories_binary_alpha(self) -> None:
        self.assertEqual(len(ce.NEW_HAIRS), 12)
        self.assertEqual(len(ce.NEW_ACCESSORIES), 12)
        for hid in ce.NEW_HAIRS:
            im = ce.generate_hair_or_cap(hid)
            self.assertEqual(im.size, (448, 56), hid)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()))
        for aid in ce.NEW_ACCESSORIES:
            im = ce.generate_accessory(aid)
            self.assertEqual(im.size, (448, 56), aid)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()))

    def test_export_pack_helper(self) -> None:
        pack = ROOT / "art_src/aseprite/customization_pack"
        if not pack.is_dir():
            self.skipTest("Run customization-qa first")
        with tempfile.TemporaryDirectory() as td:
            res = ce.export_pack_to_head_dir(ROOT, Path(td))
            self.assertEqual(res["copied"], 104)


if __name__ == "__main__":
    unittest.main()
