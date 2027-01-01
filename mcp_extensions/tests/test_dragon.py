"""Tests for Dragon & Great Beast Engine (8 archetypes, 8 patterns, 8 themes, 4 anims, anatomy QA)."""
import json
from pathlib import Path

from PIL import Image

from conftest import ok, run
from aseprite_mcp.tools import dragon, guide


def test_dragon_catalog_and_guide():
    cat = json.loads(run(dragon.list_dragon_catalog()))
    assert len(cat["archetypes"]) == 8
    assert len(cat["themes"]) == 8
    assert len(cat["patterns"]) == 8
    assert set(cat["animations"].keys()) == {"idle", "fly", "roar", "breath"}
    assert cat["default_cell"] == 160
    assert cat["default_body_px"] == 128

    # Taxonomy invariants
    assert cat["archetypes"]["western_dragon"]["legs"] == 4 and cat["archetypes"]["western_dragon"]["wings"] == 2
    assert cat["archetypes"]["wyvern"]["legs"] == 2 and cat["archetypes"]["wyvern"]["wings"] == 2
    assert cat["archetypes"]["drake"]["legs"] == 4 and cat["archetypes"]["drake"]["wings"] == 0
    assert cat["archetypes"]["lindworm"]["legs"] == 2 and cat["archetypes"]["lindworm"]["wings"] == 0
    assert cat["archetypes"]["amphiptere"]["legs"] == 0 and cat["archetypes"]["amphiptere"]["wings"] == 2
    assert cat["archetypes"]["long_chinese"]["claws"] == 5 and cat["archetypes"]["long_chinese"]["wings"] == 0
    assert cat["archetypes"]["ryu_japanese"]["claws"] == 3 and cat["archetypes"]["ryu_japanese"]["wings"] == 0
    assert cat["archetypes"]["yong_korean"]["claws"] == 4 and cat["archetypes"]["yong_korean"]["wings"] == 0

    g = run(guide.animation_workflow_guide("dragon"))
    assert "generate_dragon_sprite" in g
    assert "audit_dragon_sprite" in g


def test_all_8_archetypes_8dir_idle_and_audit(tmp_path):
    for arch in dragon.ARCHETYPES:
        out = tmp_path / f"{arch}_idle.png"
        res = json.loads(ok(run(dragon.generate_dragon_sprite(
            str(out), archetype=arch, animation="idle", frames=4, directions=8, overwrite=True,
        ))))
        assert out.is_file()
        assert res["sheet_size"] == [160 * 4, 160 * 8]
        aud = json.loads(run(dragon.audit_dragon_sprite(
            str(out), archetype=arch, metadata_json=json.dumps(res),
        )))
        assert aud["valid"] is True, f"{arch}: {aud['issues']} metrics={aud['metrics']}"
        assert aud["dragon_score"] >= 90.0, f"{arch}: score={aud['dragon_score']}"
        assert aud["metrics"]["half_alpha_px"] == 0
        assert aud["metrics"]["edge_bleed_cells"] == 0
        assert aud["metrics"]["max_extent_px"] <= 132


def test_all_4_animations_and_8_patterns(tmp_path):
    # All 4 animations on western_dragon & long_chinese (1 direction for speed)
    for arch in ("western_dragon", "long_chinese"):
        for anim in ("idle", "fly", "roar", "breath"):
            out = tmp_path / f"{arch}_{anim}.png"
            res = json.loads(ok(run(dragon.generate_dragon_sprite(
                str(out), archetype=arch, animation=anim, only_dir="SE", overwrite=True,
            ))))
            assert out.is_file()
            aud = json.loads(run(dragon.audit_dragon_sprite(
                str(out), archetype=arch, metadata_json=json.dumps(res), expected_dirs=1,
                max_body_px=154 if anim == "breath" else 132,
                max_orphans_per_cell=36.0 if anim == "breath" else 14.0,
            )))
            assert aud["metrics"]["half_alpha_px"] == 0
            assert aud["metrics"]["static_rows"] == 0

    # All 8 procedural patterns produce distinct renders
    hashes = set()
    for pat in dragon.PATTERNS:
        out = tmp_path / f"pat_{pat}.png"
        ok(run(dragon.generate_dragon_sprite(
            str(out), archetype="drake", animation="idle", pattern=pat, theme="ember", frames=1, only_dir="E", overwrite=True,
        )))
        hashes.add(Image.open(out).convert("RGBA").tobytes())
    assert len(hashes) == len(dragon.PATTERNS)


def test_dragon_aseprite_layered_export(tmp_path):
    ase = tmp_path / "wyvern_fly.aseprite"
    res = json.loads(ok(run(dragon.generate_dragon_sprite(
        str(ase), archetype="wyvern", animation="fly", frames=2, directions=2, overwrite=True,
    ))))
    assert ase.is_file()
    assert res["frames"] == 2
    assert res["directions"] == 2


def test_dragon_audit_fault_injection(tmp_path):
    ok_p = tmp_path / "ok.png"
    res = json.loads(ok(run(dragon.generate_dragon_sprite(
        str(ok_p), archetype="wyvern", animation="idle", frames=2, directions=8, overwrite=True,
    ))))
    # 1. Half-alpha + edge bleed
    bad = Image.open(ok_p).convert("RGBA")
    bad.putpixel((0, 0), (220, 80, 40, 255))
    bad.putpixel((80, 80), (140, 140, 140, 128))
    bad_p = tmp_path / "bad.png"
    bad.save(bad_p)
    rep = json.loads(run(dragon.audit_dragon_sprite(str(bad_p), archetype="wyvern")))
    assert rep["valid"] is False
    assert any("half_alpha" in i for i in rep["issues"])
    assert any("edge_bleed" in i for i in rep["issues"])

    # 2. Anatomy rule violation (claiming wyvern has 4 legs or ryu has 5 claws)
    bad_meta = dict(res, legs=4, limbs=6)
    rep_anat = json.loads(run(dragon.audit_dragon_sprite(str(ok_p), archetype="wyvern", metadata_json=json.dumps(bad_meta))))
    assert rep_anat["valid"] is False
    assert any("anatomy_rule:wyvern:legs=4!=2" in i for i in rep_anat["issues"])
