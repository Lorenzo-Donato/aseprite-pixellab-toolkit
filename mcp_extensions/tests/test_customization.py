"""Tests for 8-direction head customization QA and Aseprite packing tools."""
import json

from PIL import Image, ImageDraw

from conftest import ok, run
from aseprite_mcp.tools import animation, customization, guide


def _make_strip(grayscale: bool = True, half_alpha: bool = False) -> Image.Image:
    im = Image.new("RGBA", (448, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = (140, 140, 140, 255) if grayscale else (200, 90, 60, 255)
    out = (30, 30, 30, 255)
    for i in range(8):
        x0 = i * 56
        d.ellipse([x0 + 21, 20, x0 + 35, 34], fill=col, outline=out)
    if half_alpha:
        im.putpixel((28, 28), (120, 120, 120, 128))
    return im


def test_audit_head_strip_and_pack_aseprite(tmp_path):
    png = tmp_path / "frill.png"
    _make_strip(grayscale=True).save(png)
    rep = json.loads(ok(run(customization.audit_head_strip(str(png), check_grayscale=True, check_symmetry=True))))
    assert rep["valid"] is True, rep["issues"]
    assert rep["metrics"]["non_empty_dirs"] == 8

    ase = tmp_path / "frill.aseprite"
    pk = json.loads(ok(run(customization.pack_head_strip_to_aseprite(str(png), str(ase), layer_name="frill", overwrite=True))))
    assert ase.is_file()
    assert pk["tags"] == ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
    info = json.loads(ok(run(animation.get_sprite_info(str(ase)))))
    assert info["frames"] == 8

    rep_ase = json.loads(ok(run(customization.audit_head_strip(str(ase), check_grayscale=True, check_symmetry=True))))
    assert rep_ase["valid"] is True, rep_ase["issues"]


def test_audit_head_strip_fault_injection(tmp_path):
    bad = tmp_path / "bad.png"
    _make_strip(grayscale=False, half_alpha=True).save(bad)
    rep = json.loads(run(customization.audit_head_strip(str(bad), check_grayscale=True)))
    assert rep["valid"] is False
    assert any("half_alpha" in i for i in rep["issues"])
    assert any("non_grayscale_pixels" in i for i in rep["issues"])

    wrong = tmp_path / "wrong.png"
    Image.new("RGBA", (300, 56), (0, 0, 0, 0)).save(wrong)
    rep2 = json.loads(run(customization.audit_head_strip(str(wrong))))
    assert rep2["valid"] is False
    assert any("strip_size_mismatch" in i for i in rep2["issues"])

    g = run(guide.animation_workflow_guide("customization"))
    assert "audit_head_strip" in g
    assert "pack_head_strip_to_aseprite" in g
