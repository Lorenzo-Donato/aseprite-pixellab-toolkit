"""Unit tests for chaos_arena_engine (16-fighter combinatorial roster, sprites, duels)."""
import unittest
from pathlib import Path

from tools.art_toolkit import chaos_arena_engine as cae

ROOT = Path(__file__).resolve().parents[2]


class TestChaosArena(unittest.TestCase):
    def test_roster_covers_all_9_species_and_unique(self) -> None:
        roster = cae.forge_chaos_roster(ROOT, seed=42, count=16)
        self.assertEqual(len(roster), 16)
        self.assertEqual(len({r["species"] for r in roster}), 9)
        sigs = {(r["species"], r["gender"], r["face"], r["frill"], r["hair"], r["acc"], r["weapon"]) for r in roster}
        self.assertEqual(len(sigs), 16)

    def test_fighter_sprite_binary_alpha(self) -> None:
        roster = cae.forge_chaos_roster(ROOT, seed=7, count=9)
        for sp in roster:
            im = cae.render_fighter_sprite(ROOT, sp, dir_idx=0, canvas_sz=84)
            self.assertEqual(im.size, (84, 84))
            self.assertTrue(all(a in (0, 255) for a in im.getchannel("A").tobytes()))

    def test_duel_specs_complete(self) -> None:
        self.assertEqual(len(cae.DUEL_SPECS), 4)
        for ds in cae.DUEL_SPECS:
            self.assertIn("left", ds)
            self.assertIn("right", ds)
            self.assertEqual(len(ds["lights"]), 2)


if __name__ == "__main__":
    unittest.main()
