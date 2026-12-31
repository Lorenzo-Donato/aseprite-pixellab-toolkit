"""Tests for pixel-art particle, projectile, strip-export, and VFX audit tools."""
import json
from pathlib import Path

from PIL import Image

from conftest import ok, run
from aseprite_mcp.tools import animation, guide, vfx


def test_all_particle_presets_png_and_aseprite(tmp_path):
    for preset in vfx.PARTICLE_PRESETS:
        out_png = tmp_path / f"{preset}.png"
        meta = json.loads(ok(run(vfx.generate_particle_vfx(str(out_png), preset=preset, width=48, height=48, frames=6))))
        assert out_png.is_file()
        assert meta["frames"] == 6
        audit = json.loads(ok(run(vfx.audit_vfx_sheet(str(out_png), max_colors=16))))
        assert audit["valid"] is True, (preset, audit["warnings"])
        assert audit["summary"]["half_alpha_total"] == 0
        assert audit["summary"]["edge_bleed_frames"] == []

    ase = tmp_path / "fire_burst.aseprite"
    res = json.loads(ok(run(vfx.generate_particle_vfx(str(ase), preset="fire_burst", width=64, height=64, frames=8, duration_ms=60))))
    assert ase.is_file()
    assert res["layers"] == ["vfx_outline", "vfx_core", "vfx_particles"]
    info = json.loads(ok(run(animation.get_sprite_info(str(ase)))))
    assert info["frames"] == 8
    audit_ase = json.loads(ok(run(vfx.audit_vfx_sheet(str(ase), max_colors=16, expect_dissipation=True))))
    assert audit_ase["valid"] is True, audit_ase["warnings"]


def test_all_projectile_presets_and_loop(tmp_path):
    for preset in vfx.PROJECTILE_PRESETS:
        out_png = tmp_path / f"{preset}.png"
        meta = json.loads(ok(run(vfx.generate_projectile_vfx(str(out_png), preset=preset, width=32, height=32, frames=6))))
        assert out_png.is_file()
        assert meta["loop"] is True
        audit = json.loads(ok(run(vfx.audit_vfx_sheet(str(out_png), max_colors=16, expect_loop=True))))
        assert audit["valid"] is True, (preset, audit["warnings"])


def test_audit_vfx_sheet_catches_faults(tmp_path):
    bad = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    # Frame 1: edge bleed + semi-transparent pixel.
    bad.putpixel((0, 0), (255, 100, 50, 128))
    bad.putpixel((10, 10), (255, 255, 255, 255))
    # Frame 2: larger area than frame 1 so dissipation fails.
    for y in range(6, 26):
        for x in range(38, 58):
            bad.putpixel((x, y), ((x * 7) % 255, (y * 11) % 255, 180, 255))
    p = tmp_path / "bad_vfx.png"
    bad.save(p)

    rep = json.loads(run(vfx.audit_vfx_sheet(str(p), max_colors=8, expect_dissipation=True)))
    assert rep["valid"] is False
    assert rep["summary"]["half_alpha_total"] >= 1
    assert 1 in rep["summary"]["edge_bleed_frames"]
    assert rep["summary"]["dissipates_cleanly"] is False


def test_export_vfx_strip_and_guide(tmp_path):
    ase = tmp_path / "slash_arc.aseprite"
    ok(run(vfx.generate_particle_vfx(str(ase), preset="slash_arc", width=48, height=48, frames=5, duration_ms=55)))
    strip = tmp_path / "slash_strip.png"
    res = json.loads(ok(run(vfx.export_vfx_strip(str(ase), str(strip)))))
    assert strip.is_file()
    assert Path(res["json"]).is_file()
    assert res["strip_size"] == [240, 48]
    assert res["durations_ms"] == [55, 55, 55, 55, 55]

    g = run(guide.animation_workflow_guide("vfx"))
    assert "generate_particle_vfx" in g
    assert "audit_vfx_sheet" in g
