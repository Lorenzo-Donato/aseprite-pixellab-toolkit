"""Unit tests for the Warcraft / LOTR Heroic Dwarf Overhaul Engine."""
import unittest
from pathlib import Path

from tools.art_toolkit import dwarf_craft_engine as dce
from tools.art_toolkit import proportions

ROOT = Path(__file__).resolve().parents[2]


class TestDwarfCraft(unittest.TestCase):
    def test_heroic_dwarf_archetypes(self) -> None:
        hm = proportions.BODY_ARCHETYPES["humano"]
        dm = proportions.BODY_ARCHETYPES["dwarf_heroic_m"]
        df = proportions.BODY_ARCHETYPES["dwarf_heroic_f"]
        di = proportions.BODY_ARCHETYPES["dwarf_ironbreaker"]
        self.assertGreater(dm["shw"], hm["shw"] * 1.5)
        self.assertGreaterEqual(dm["shoulder_width_px"], 21)
        self.assertGreater(df["shw"], hm["shw"] * 1.3)
        self.assertGreaterEqual(di["shoulder_width_px"], dm["shoulder_width_px"])

    def test_eight_monumental_grayscale_beards(self) -> None:
        self.assertEqual(len(dce.DWARF_BEARDS), 8)
        hashes = set()
        for bid in dce.DWARF_BEARDS:
            im = dce.generate_dwarf_beard(bid)
            self.assertEqual(im.size, (448, 56))
            px = im.load()
            for y in range(56):
                for x in range(448):
                    r, g, b, a = px[x, y]
                    self.assertIn(a, (0, 255), f"{bid} half-alpha at ({x},{y})")
                    if a > 0:
                        self.assertTrue(r == g == b, f"{bid} non-gray pixel {(r,g,b)} at ({x},{y})")
            bbox = im.crop((0, 0, 56, 56)).getchannel("A").getbbox()
            self.assertIsNotNone(bbox)
            self.assertGreaterEqual(bbox[3] - bbox[1], 16, f"{bid} too short")
            hashes.add(im.tobytes())
        self.assertEqual(len(hashes), 8)

    def test_eight_sculpted_faces(self) -> None:
        hashes = set()
        for g in ("m", "f"):
            for st in dce.DWARF_FACE_STYLES:
                im = dce.generate_dwarf_face(g, st)
                self.assertEqual(im.size, (448, 56))
                self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()))
                hashes.add(im.tobytes())
        self.assertEqual(len(hashes), 8)

    def test_eight_dir_bodies_wider_than_human(self) -> None:
        bm = dce.build_dwarf_body_sheet("m")
        bf = dce.build_dwarf_body_sheet("f")
        for im in (bm, bf):
            self.assertEqual(im.size, (640, 80))
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()))
        self.assertGreaterEqual(dce._measure_shoulder_width(bm, 0), 24)
        self.assertGreaterEqual(dce._measure_shoulder_width(bf, 0), 20)


if __name__ == "__main__":
    unittest.main()
