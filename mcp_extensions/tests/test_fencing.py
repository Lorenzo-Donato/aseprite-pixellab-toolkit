"""Tests for HEMA fencing smear, pose sheet, and attack motion QA tools."""
import json

from PIL import Image

from conftest import ok, run
from aseprite_mcp.tools import animation, fencing, guide


def test_all_weapon_smears_png_and_aseprite(tmp_path):
    for style in fencing.WEAPON_SMEARS:
        out_png = tmp_path / f"{style}.png"
        meta = json.loads(ok(run(fencing.generate_weapon_smear(str(out_png), weapon_style=style, width=64, height=64, frames=6))))
        assert out_png.is_file()
        assert meta["frames"] == 6
        aud = json.loads(ok(run(fencing.audit_attack_motion(str(out_png), attack_type=meta["move_type"], max_colors=16))))
        assert aud["valid"] is True, (style, meta["move_type"], aud["warnings"])
        assert aud["summary"]["half_alpha_total"] == 0
        assert aud["summary"]["edge_bleed_frames"] == []

    ase = tmp_path / "sabre_smear.aseprite"
    res = json.loads(ok(run(fencing.generate_weapon_smear(str(ase), weapon_style="sabre", width=64, height=64, frames=6, duration_ms=45))))
    assert ase.is_file()
    assert res["layers"] == ["smear_outline", "smear_trail", "smear_edge"]
    info = json.loads(ok(run(animation.get_sprite_info(str(ase)))))
    assert info["frames"] == 6


def test_audit_attack_motion_catches_faults(tmp_path):
    bad = Image.new("RGBA", (96, 32), (0, 0, 0, 0))
    bad.putpixel((0, 0), (255, 220, 120, 128))
    # Huge final frame so tail dissipation fails.
    for y in range(4, 28):
        for x in range(68, 92):
            bad.putpixel((x, y), (255, 255, 255, 255))
    p = tmp_path / "bad_smear.png"
    bad.save(p)
    rep = json.loads(run(fencing.audit_attack_motion(str(p), attack_type="slash", max_colors=12)))
    assert rep["valid"] is False
    assert rep["summary"]["half_alpha_total"] >= 1
    assert 1 in rep["summary"]["edge_bleed_frames"]


def test_create_fencing_pose_sheet_and_guide(tmp_path):
    ase = tmp_path / "rapier_pose.aseprite"
    res = json.loads(ok(run(fencing.create_fencing_pose_sheet(str(ase), weapon_family="rapier", width=80, height=80, frames=6))))
    assert ase.is_file()
    assert res["tags"] == ["guard", "anticipation", "strike", "impact", "follow_through", "recovery"]
    info = json.loads(ok(run(animation.get_sprite_info(str(ase)))))
    assert [l["name"] for l in info["layers"]] == ["guide_stance", "body", "weapon_arc", "smear_fx"]
    g = run(guide.animation_workflow_guide("fencing"))
    assert "generate_weapon_smear" in g
    assert "audit_attack_motion" in g
    assert "generate_impact_fx" in g


def test_generate_impact_fx_all_presets(tmp_path):
    assert set(["boxing_jab", "boxing_hook", "katana_iai", "axe_choked_hook"]).issubset(fencing.WEAPON_SMEARS)
    for preset in fencing.IMPACT_PRESETS:
        out_png = tmp_path / f"{preset}.png"
        meta = json.loads(ok(run(fencing.generate_impact_fx(str(out_png), impact_type=preset, width=48, height=48, frames=6))))
        assert out_png.is_file()
        assert meta["frames"] == 6
        im = Image.open(out_png).convert("RGBA")
        alpha = im.getchannel("A").tobytes()
        assert all(a in (0, 255) for a in alpha), f"{preset}: half-alpha found"
        # Ensure 2px safety margin on top/bottom/left/right of every cell.
        px = im.load()
        for f in range(6):
            x0 = f * 48
            for y in range(48):
                for x in range(48):
                    if x < 2 or y < 2 or x >= 46 or y >= 46:
                        assert px[x0 + x, y][3] == 0, f"{preset} edge bleed f={f} ({x},{y})"

    ase = tmp_path / "wall_clang.aseprite"
    res = json.loads(ok(run(fencing.generate_impact_fx(str(ase), impact_type="wall_clang", width=48, height=48, frames=6))))
    assert ase.is_file()
    assert res["layers"] == ["fx_outline", "fx_core", "fx_sparks"]
    info = json.loads(ok(run(animation.get_sprite_info(str(ase)))))
    assert info["frames"] == 6
