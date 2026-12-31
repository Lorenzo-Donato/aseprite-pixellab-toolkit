"""Unit tests for Nitpick Engine v2 refinement loop, hero landmarks & cross-engine pack."""
import json
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import nitpick_refinement_engine as nre

ROOT = Path(__file__).resolve().parents[2]


class TestNitpickRefinementEngine(unittest.TestCase):
    def test_specs_defined(self) -> None:
        self.assertEqual(len(nre.LANDMARK_SPECS), 4)
        self.assertEqual(len(nre.REFINE_ENV_OBJECTS), 8)
        self.assertEqual(len(nre.REFINE_PRODUCE_ICONS), 4)

    def test_pack_and_reports_exist(self) -> None:
        pack = ROOT / "art_src/aseprite/nitpick_pack"
        if not pack.is_dir():
            self.skipTest("nitpick_pack not generated yet")
        for stem, _lt, w, h, _sd, _ent in nre.LANDMARK_SPECS:
            png = pack / "landmarks" / f"{stem}.png"
            ase = pack / "landmarks" / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (w, h), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)
        qa_p = ROOT / "docs/art_reports/nitpick_qa.json"
        self.assertTrue(qa_p.is_file())
        qa = json.loads(qa_p.read_text(encoding="utf-8"))
        self.assertTrue(qa["ok"])
        self.assertGreaterEqual(qa["avg_after_score"], qa["avg_before_score"])
        self.assertTrue((ROOT / "docs/art_reports/nitpick_before_after_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/nitpick_landmarks_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/nitpick_masterpiece_showcase.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/nitpick_chaos_epic.gif").is_file())


if __name__ == "__main__":
    unittest.main()
