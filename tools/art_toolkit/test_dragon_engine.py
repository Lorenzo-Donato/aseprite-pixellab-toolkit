"""Unit tests for Alikhann Dragon & Great Beast Engine (`tools/art_toolkit/dragon_engine.py`)."""
import json
import unittest
from pathlib import Path

from PIL import Image

from tools.art_toolkit import dragon_engine as de

ROOT = Path(__file__).resolve().parents[2]


class TestDragonEngine(unittest.TestCase):
    def test_catalog_specs(self) -> None:
        self.assertEqual(len(de.ARCHETYPE_PACK_SPECS), 8)
        self.assertEqual(len(de.ANIM_DEMO_SPECS), 6)
        self.assertEqual(len(de.PATTERN_THEME_SPECS), 8)
        archetypes = {a for _s, a, *_ in de.ARCHETYPE_PACK_SPECS}
        self.assertEqual(
            archetypes,
            {"western_dragon", "wyvern", "drake", "lindworm", "amphiptere", "long_chinese", "ryu_japanese", "yong_korean"},
        )

    def test_reference_plates_present(self) -> None:
        if not (ROOT / "art_src/references/catalog.json").is_file():
            self.skipTest("Reference catalog not fetched")
        refs = de._audit_reference_library(ROOT)
        self.assertGreaterEqual(refs["total_dragon_refs"], 24)
        self.assertGreaterEqual(refs["counts"]["dragon_western"], 8)
        self.assertGreaterEqual(refs["counts"]["dragon_eastern"], 8)
        self.assertGreaterEqual(refs["counts"]["big_beast_anatomy"], 8)

    def test_generated_dragon_pack_and_reports(self) -> None:
        pack = ROOT / "art_src/aseprite/dragon_pack/archetypes"
        if not pack.is_dir():
            self.skipTest("dragon_pack not generated yet")
        for stem, *_ in de.ARCHETYPE_PACK_SPECS:
            png = pack / f"{stem}.png"
            ase = pack / f"{stem}.aseprite"
            self.assertTrue(png.is_file(), stem)
            self.assertTrue(ase.is_file(), stem)
            with Image.open(png) as raw:
                im = raw.convert("RGBA")
            self.assertEqual(im.size, (160 * 4, 160 * 8), stem)
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()), stem)

        qa_p = ROOT / "docs/art_reports/dragon_qa.json"
        self.assertTrue(qa_p.is_file())
        qa = json.loads(qa_p.read_text(encoding="utf-8"))
        self.assertTrue(qa["archetypes_all_valid"])
        self.assertGreaterEqual(qa["avg_dragon_score"], 95.0)
        for key in ("archetypes_catalog", "patterns_themes", "scale_comparison", "animations_sheet", "boss_demo_gif"):
            self.assertTrue((ROOT / qa["outputs"][key]).is_file(), key)


if __name__ == "__main__":
    unittest.main()
