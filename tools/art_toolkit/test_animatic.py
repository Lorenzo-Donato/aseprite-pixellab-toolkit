"""Unit tests for the Animatic Engine Toolkit (acting rigs, live cine audit, offline PixelLab bridge)."""
import json
import tempfile
import unittest
from pathlib import Path

from tools.art_toolkit import animatic_engine, blender_acting_rig

ROOT = Path(__file__).resolve().parents[2]


class TestAnimaticEngine(unittest.TestCase):
    def test_video_refs_and_blender_specs(self) -> None:
        self.assertEqual(len(animatic_engine.CINEMA_VIDEO_REFS), 6)
        for sc in blender_acting_rig.DEMO_SCENES:
            spec = blender_acting_rig.scene_spec(sc)
            self.assertEqual((spec["width"], spec["height"]), (320, 180))

    def test_all_acting_scenes_invariants(self) -> None:
        for sid in ("lift_ally", "channel_ritual", "blasphemous_idle", "standoff_dolly", "ally_shield_brace"):
            sd = animatic_engine.render_acting_scene(sid)
            self.assertFalse(sd["nan_detected"], sid)
            self.assertGreaterEqual(len(sd["images"]), 8, sid)
            self.assertEqual(sd["images"][0].size, (320, 180), sid)
            if sid == "lift_ally":
                self.assertLess(min(sd["contact_dists_h"]), 0.45, sd["contact_dists_h"])
            if sid == "channel_ritual":
                self.assertGreater(sd["arcane_heights"][-1], sd["arcane_heights"][0])

    def test_pixellab_offline_recipes_zero_api_calls(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "recipes.json"
            res = animatic_engine.export_pixellab_animatic_recipes(ROOT, out)
            self.assertEqual(res["api_calls_made"], 0)
            self.assertTrue(out.is_file())
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn("lift_ally", data["recipes"])
            self.assertIn("channel_ritual", data["recipes"])
            self.assertEqual(len(data["recipes"]["lift_ally"]["skeleton_frames_south"][0]), 18)

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_live_cine_audit(self) -> None:
        aud = animatic_engine.audit_existing_cine(ROOT)
        self.assertEqual(aud["summary"]["total"], 9)
        self.assertEqual(aud["summary"]["with_aseprite_source"], 9)


if __name__ == "__main__":
    unittest.main()
