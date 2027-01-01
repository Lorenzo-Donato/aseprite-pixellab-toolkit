"""Unit tests for Alikhann Narrative Pose & Pixel-Art Cutscene QA Engine."""
import json
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import cutscene_pose_engine as cpe

ROOT = Path(__file__).resolve().parents[2]


class TestCutscenePoseEngine(unittest.TestCase):
    def test_catalog_specs(self) -> None:
        self.assertEqual(len(cpe.POSE_PACK_SPECS), 12)
        self.assertEqual(len(cpe.CUTSCENE_SHOT_SPECS), 4)
        species = {sp for _s, _p, sp, _pr in cpe.POSE_PACK_SPECS}
        self.assertEqual(species, {"human", "dwarf", "amurrun", "isok", "elf"})

    def test_live_scripts_audit(self) -> None:
        if not (ROOT / "data/cutscenes.json").is_file():
            self.skipTest("Requires Alikhann project data")
        rep = cpe.audit_cutscene_scripts(ROOT)
        self.assertEqual(rep["total"], 13)
        self.assertEqual(rep["issues"], [], rep["issues"])

    def test_generated_packs_and_reports(self) -> None:
        poses_dir = ROOT / "art_src/aseprite/cutscene_poses"
        if not poses_dir.is_dir():
            self.skipTest("cutscene_poses pack not generated yet")
        for stem, *_ in cpe.POSE_PACK_SPECS:
            png = poses_dir / f"{stem}.png"
            ase = poses_dir / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (320, 640), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)

        qa_p = ROOT / "docs/art_reports/cutscene_qa.json"
        self.assertTrue(qa_p.is_file())
        qa = json.loads(qa_p.read_text(encoding="utf-8"))
        self.assertTrue(qa["poses_all_valid"])
        self.assertGreaterEqual(qa["avg_pose_silhouette_score"], 85.0)
        self.assertTrue(qa["sequence_qa"]["valid"], qa["sequence_qa"])
        self.assertTrue((ROOT / "docs/art_reports/cutscene_poses_catalog_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/cutscene_8dir_turnaround_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/cutscene_qa_shots_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/cutscene_demo_reel.gif").is_file())


if __name__ == "__main__":
    unittest.main()
