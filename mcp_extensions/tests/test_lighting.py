"""Tests for 2.5D pixel-art relighting, rim highlights, cast shadows, and battle diorama tools."""
import json

from PIL import Image, ImageDraw

from conftest import ok, run
from aseprite_mcp.tools import animation, guide, lighting


def _make_fighter(path):
    im = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([18, 12, 30, 42], fill=(140, 146, 162, 255), outline=(22, 18, 24, 255))
    d.ellipse([19, 4, 29, 14], fill=(214, 174, 140, 255), outline=(22, 18, 24, 255))
    im.save(path)


def test_apply_pixel_lighting_binary_alpha_and_directional_luma(tmp_path):
    src = tmp_path / "hero.png"
    _make_fighter(src)
    out_png = tmp_path / "hero_lit.png"
    res = json.loads(ok(run(lighting.apply_pixel_lighting(
        str(src), str(out_png),
        lights=[{"x": 4, "y": 14, "color": "#ffb458", "radius": 40, "intensity": 1.6}],
        ambient="#1e2438",
        rim_strength=0.6,
        cast_shadow={"dx": 6, "dy": 0, "squash": 0.35},
        colors=24,
        overwrite=True,
    ))))
    assert out_png.is_file() and res["has_shadow"] is True
    lit = Image.open(out_png).convert("RGBA")
    assert all(a in (0, 255) for a in lit.getchannel("A").tobytes())
    # Left side (facing light) must be brighter than right side (shadow side).
    l_px = lit.getpixel((19, 24))[:3]
    r_px = lit.getpixel((29, 24))[:3]
    assert sum(l_px) > sum(r_px), (l_px, r_px)

    ase = tmp_path / "hero_lit.aseprite"
    ok(run(lighting.apply_pixel_lighting(
        str(src), str(ase),
        lights=[{"x": 4, "y": 14, "color": "#5ff0e6", "radius": 40, "intensity": 1.5}],
        cast_shadow={"dx": 4, "dy": 0, "squash": 0.35},
        overwrite=True,
    )))
    info = json.loads(ok(run(animation.get_sprite_info(str(ase)))))
    assert [l["name"] for l in info["layers"]] == ["shadow_pass", "lit_composite", "rim_pass"]


def test_compose_battle_diorama_and_guide(tmp_path):
    f1, f2 = tmp_path / "a.png", tmp_path / "b.png"
    _make_fighter(f1)
    _make_fighter(f2)
    out = tmp_path / "arena.png"
    res = json.loads(ok(run(lighting.compose_battle_diorama(
        str(out),
        sprites=[{"path": str(f1), "x": 110, "y": 142}, {"path": str(f2), "x": 210, "y": 142, "flip_x": True}],
        lights=[{"x": 60, "y": 110, "color": "#ff9642", "radius": 140, "intensity": 1.4}, {"x": 260, "y": 100, "color": "#5ff0e6", "radius": 140, "intensity": 1.4}],
        overwrite=True,
    ))))
    assert out.is_file() and res["sprites_placed"] == 2
    g = run(guide.animation_workflow_guide("lighting"))
    assert "apply_pixel_lighting" in g
    assert "compose_battle_diorama" in g
