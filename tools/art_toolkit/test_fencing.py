"""Unit & QA tests for HEMA Fencing QA Engine, Monster Hunter weapon distinctness, and Fechtbuch catalog."""
import json
import unittest
from pathlib import Path

from tools.art_toolkit import fencing_engine, reference_library

ROOT = Path(__file__).resolve().parents[2]


class TestFencingQA(unittest.TestCase):
    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_hema_catalog_and_distinctness(self) -> None:
        qa = fencing_engine.audit_fencing_qa(ROOT, run_mcp_studies=False)
        self.assertEqual(qa["guards_count"], 10)
        self.assertEqual(qa["archetypes_count"], 13)
        self.assertTrue(qa["distinctness"]["all_distinct"], qa["distinctness"])
        self.assertEqual(qa["kinetic_issues"], [])
        self.assertEqual(qa["arc_issues"], [])
        self.assertEqual(qa["weight_tempo"]["inversions"], [])
        self.assertGreater(qa["tip_points_projected"], 2000)
        self.assertGreater(qa["held_sprite_parity"]["weapons_checked"], 20)

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_live_styles_homogenization_reported(self) -> None:
        qa = fencing_engine.audit_fencing_qa(ROOT, run_mcp_studies=False)
        self.assertGreater(len(qa["live_styles_audit"]["findings"]), 0)

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_fencing_studies_and_sheets(self) -> None:
        st_dir = ROOT / "art_src/aseprite/fencing_studies"
        self.assertTrue((st_dir / "longsword_smear.aseprite").is_file())
        self.assertTrue((st_dir / "rapier_smear.png").is_file())
        self.assertTrue((st_dir / "sabre_pose_template.aseprite").is_file())
        self.assertTrue((ROOT / "docs/art_reports/fencing_movesets_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/fencing_smears_sheet.png").is_file())

    def test_fechtbuch_open_license_catalog(self) -> None:
        cat_path = ROOT / "art_src/references/catalog.json"
        if not cat_path.is_file():
            self.skipTest("catalog missing")
        val = reference_library.validate_catalog(ROOT)
        self.assertTrue(val["ok"], val)
        cat = json.loads(cat_path.read_text(encoding="utf-8"))
        self.assertIn("fechtbuch_german", cat["category_counts"])
        self.assertIn("fechtbuch_italian", cat["category_counts"])
        self.assertGreater(cat["category_counts"]["fechtbuch_german"] + cat["category_counts"]["fechtbuch_italian"], 0)


if __name__ == "__main__":
    unittest.main()
