"""Unit tests for combat_physics_engine (weapon gravity, choked axe, boxing, wall clang, archery, spell slots)."""
import unittest
from pathlib import Path

from tools.art_toolkit import combat_physics_engine as cpe

ROOT = Path(__file__).resolve().parents[2]


class TestCombatPhysics(unittest.TestCase):
    def test_weapon_gravity_and_choked_axe(self) -> None:
        self.assertGreaterEqual(len(cpe.WEAPON_PHYSICS), 17)
        gm = {k: cpe.compute_gravity_metrics(v) for k, v in cpe.WEAPON_PHYSICS.items()}
        self.assertGreater(gm["espada_gigante"]["inertia_kgm2"], gm["montante"]["inertia_kgm2"])
        self.assertGreater(gm["montante"]["inertia_kgm2"], gm["espada_1m"]["inertia_kgm2"])
        self.assertGreater(gm["espada_1m"]["inertia_kgm2"], gm["adaga_cqc"]["inertia_kgm2"])
        self.assertGreater(gm["adaga_cqc"]["inertia_kgm2"], gm["monge_boxe"]["inertia_kgm2"])
        # Choked-up axe grip must drastically cut rotational inertia vs 2H full haft.
        self.assertLess(gm["machado_enforcado"]["inertia_kgm2"], gm["machado_2m_cabo"]["inertia_kgm2"] * 0.45)

    def test_wall_clang_dark_souls_corridors(self) -> None:
        wc = cpe.simulate_wall_clang()
        self.assertTrue(wc["espada_gigante"]["44"]["clanged"])
        self.assertTrue(wc["montante"]["44"]["clanged"])
        self.assertTrue(wc["machado_2m_cabo"]["44"]["clanged"])
        self.assertFalse(wc["adaga_cqc"]["44"]["clanged"])
        self.assertFalse(wc["monge_boxe"]["44"]["clanged"])
        self.assertFalse(wc["machado_enforcado"]["44"]["clanged"])
        self.assertFalse(wc["rapieira"]["44"]["clanged"])

    def test_dagger_cqc_and_throw(self) -> None:
        self.assertGreaterEqual(cpe.WEAPON_PHYSICS["adaga_cqc"]["crit_bonus_cqc"], 0.20)
        self.assertTrue(cpe.WEAPON_PHYSICS["adaga_arremesso"]["throwable"])
        self.assertEqual(len(cpe.COMBAT_VIDEO_REFS), 7)

    def test_archery_quiver_and_spell_slots(self) -> None:
        arch = cpe.simulate_archery_draw()
        self.assertTrue(arch["quiver_test"]["blocked_when_empty"])
        self.assertTrue(any(p["zone"] == "sweet_spot" and p["dmg_mult"] > 1.3 for p in arch["draw_curve"]))
        magic = cpe.simulate_spell_economy()
        self.assertEqual(magic["passive_combat_regen"], 0.0)
        self.assertTrue(magic["spam_blocked"])

    def test_boxing_moves_and_live_audit(self) -> None:
        bmoves = cpe.build_boxing_moves(ROOT)
        self.assertEqual(set(bmoves.keys()), {"jab", "cross", "lead_hook", "rear_hook", "uppercut", "overhand", "slip"})
        aud = cpe.audit_live_archery_and_magic(ROOT)
        self.assertIn("archery_checks_ammo", aud)
        self.assertIn("actor_passive_mp_tick", aud)


if __name__ == "__main__":
    unittest.main()
