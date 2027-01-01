"""Tests for proportions, Wikimedia reference catalog, 8-dir anatomy coherence, templates, and Chaos Monkeys."""
import json
import tempfile
import unittest
from pathlib import Path

from tools.art_toolkit import anatomy_engine, aseprite_cli, chaos_monkey, proportions, reference_library

ROOT = Path(__file__).resolve().parents[2]
PROFILE = json.loads((Path(__file__).parent / "profiles/alikhann.json").read_text(encoding="utf-8"))


class TestChaosAndProportions(unittest.TestCase):
    def test_archetypes_and_skin_ramps(self) -> None:
        self.assertGreaterEqual(len(proportions.BODY_ARCHETYPES), 18)
        audit = proportions.audit_skin_contrast(ROOT)
        self.assertEqual(audit["monk_scales"], 10)
        self.assertEqual(audit["warnings"], [])
        for meta in audit["ramps"].values():
            self.assertTrue(meta["monotonic"], meta["label"])

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_anatomy_engine_8dir_symmetry(self) -> None:
        an = anatomy_engine.audit_anatomy(ROOT, PROFILE)
        human = an["bodies"]["human"]
        self.assertEqual(len(human["mirror_pairs"]), 3)
        self.assertIn("S", human["proportion_bands"])
        for pair in human["mirror_pairs"]:
            self.assertGreater(pair["flipped_iou"], 0.62, pair)

    def test_license_filter(self) -> None:
        self.assertTrue(reference_library.is_open_license("Public domain"))
        self.assertTrue(reference_library.is_open_license("CC BY-SA 4.0"))
        self.assertTrue(reference_library.is_open_license("CC0"))
        self.assertFalse(reference_library.is_open_license("CC BY-NC 4.0"))
        self.assertFalse(reference_library.is_open_license("Fair use"))
        self.assertFalse(reference_library.is_open_license(""))

    def test_anatomy_template_via_aseprite(self) -> None:
        exe = aseprite_cli.find_aseprite()
        if not exe:
            self.skipTest("Aseprite CLI unavailable")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "tpl.aseprite"
            res = aseprite_cli.create_anatomy_template(out, archetype="tall_slender", skin_ramp="mst_08", exe=exe)
            self.assertTrue(res["ok"], res)
            ins = aseprite_cli.inspect_file(out, exe=exe)
            self.assertTrue(ins["ok"], ins)
            self.assertEqual(ins["data"]["frames"], 8)
            self.assertEqual([t["name"] for t in ins["data"]["tags"]], ["S", "SE", "E", "NE", "N", "NW", "W", "SW"])

    def test_reference_catalog_integrity(self) -> None:
        cat_path = ROOT / "art_src/references/catalog.json"
        if not cat_path.is_file():
            self.skipTest("Reference catalog not fetched yet")
        val = reference_library.validate_catalog(ROOT)
        self.assertTrue(val["ok"], val)
        self.assertGreaterEqual(val["total_plates"], 40)

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_vfx_engine_and_studies(self) -> None:
        from tools.art_toolkit import vfx_engine
        live = vfx_engine.audit_project_vfx(ROOT)
        self.assertEqual(live["total_sheets"], 11)
        self.assertEqual(live["half_alpha_sheets"], [])
        self.assertEqual(live["edge_bleed_sheets"], [])
        for name in vfx_engine.LEGACY_HALF_ALPHA_FX:
            stem = Path(name).stem
            self.assertTrue((ROOT / f"art_src/aseprite/vfx/{stem}.aseprite").is_file(), stem)
        study_dir = ROOT / "art_src/aseprite/vfx_studies"
        self.assertTrue((study_dir / "hit_spark.aseprite").is_file())
        self.assertTrue((study_dir / "fireball.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/vfx_contact_sheet.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/vfx_cleanup_before_after.png").is_file())
        self.assertTrue((ROOT / "docs/art_reports/symmetry_diagnostic.png").is_file())

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_chaos_monkeys_fast(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rep = chaos_monkey.run_chaos(ROOT, out_dir=Path(td), seed=7, rounds=24)
            # Every monkey executes cleanly and outputs exist.
            self.assertIn("rig_morphology", rep["monkeys"])
            self.assertIn("vfx_particles", rep["monkeys"])
            self.assertIn("fencing_qa", rep["monkeys"])
            self.assertIn("animatic_engine", rep["monkeys"])
            self.assertIn("combat_physics", rep["monkeys"])
            self.assertIn("customization_qa", rep["monkeys"])
            self.assertIn("chaos_arena_lighting", rep["monkeys"])
            self.assertIn("dwarf_craft_qa", rep["monkeys"])
            self.assertIn("pixel_craft_detail", rep["monkeys"])
            self.assertIn("blood_bleed_poison_qa", rep["monkeys"])
            self.assertIn("hair_qa_strands", rep["monkeys"])
            self.assertIn("cavalry_mounts_stables_qa", rep["monkeys"])
            self.assertIn("weather_particles_qa", rep["monkeys"])
            self.assertIn("environment_scenery_qa", rep["monkeys"])
            self.assertIn("nitpick_feedback_loop_qa", rep["monkeys"])
            self.assertIn("cutscene_pose_qa", rep["monkeys"])
            self.assertIn("dragon_great_beast_qa", rep["monkeys"])
            self.assertTrue((Path(td) / "chaos_monkeys_sheet.png").is_file())
            self.assertTrue(rep["monkeys"]["rig_morphology"]["passed"], rep["monkeys"]["rig_morphology"]["issues"])
            self.assertTrue(rep["monkeys"]["skin_contrast"]["passed"], rep["monkeys"]["skin_contrast"]["issues"])
            self.assertTrue(rep["monkeys"]["aseprite_engine"]["passed"], rep["monkeys"]["aseprite_engine"]["issues"])
            self.assertTrue(rep["monkeys"]["vfx_particles"]["passed"], rep["monkeys"]["vfx_particles"]["issues"])
            self.assertTrue(rep["monkeys"]["fencing_qa"]["passed"], rep["monkeys"]["fencing_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["animatic_engine"]["passed"], rep["monkeys"]["animatic_engine"]["issues"])
            self.assertTrue(rep["monkeys"]["combat_physics"]["passed"], rep["monkeys"]["combat_physics"]["issues"])
            self.assertTrue(rep["monkeys"]["customization_qa"]["passed"], rep["monkeys"]["customization_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["chaos_arena_lighting"]["passed"], rep["monkeys"]["chaos_arena_lighting"]["issues"])
            self.assertTrue(rep["monkeys"]["dwarf_craft_qa"]["passed"], rep["monkeys"]["dwarf_craft_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["pixel_craft_detail"]["passed"], rep["monkeys"]["pixel_craft_detail"]["issues"])
            self.assertTrue(rep["monkeys"]["blood_bleed_poison_qa"]["passed"], rep["monkeys"]["blood_bleed_poison_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["hair_qa_strands"]["passed"], rep["monkeys"]["hair_qa_strands"]["issues"])
            self.assertTrue(rep["monkeys"]["cavalry_mounts_stables_qa"]["passed"], rep["monkeys"]["cavalry_mounts_stables_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["weather_particles_qa"]["passed"], rep["monkeys"]["weather_particles_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["environment_scenery_qa"]["passed"], rep["monkeys"]["environment_scenery_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["nitpick_feedback_loop_qa"]["passed"], rep["monkeys"]["nitpick_feedback_loop_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["cutscene_pose_qa"]["passed"], rep["monkeys"]["cutscene_pose_qa"]["issues"])
            self.assertTrue(rep["monkeys"]["dragon_great_beast_qa"]["passed"], rep["monkeys"]["dragon_great_beast_qa"]["issues"])


if __name__ == "__main__":
    unittest.main()
