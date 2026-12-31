"""Tests for anatomy proportion, 8-direction coherence, template, and reference-study tools."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

from conftest import ok, run
from aseprite_mcp.tools import anatomy, animation, guide


def _make_figure(size=(80, 80), cx=40, feet_y=64, h=50, sh_w=14, hip_w=10, offset_x=0, color=(210, 150, 100, 255)):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    top = feet_y - h
    cx += offset_x
    # Head
    head_h = max(4, int(round(h * 0.22)))
    torso_end = top + int(round(h * 0.56))
    legs_start = top + int(round(h * 0.72))
    d.ellipse([cx - 5, top, cx + 5, top + head_h], fill=color)
    # Torso
    d.rectangle([cx - sh_w // 2, top + head_h + 1, cx + sh_w // 2, torso_end], fill=(120, 130, 150, 255))
    # Hips & legs
    d.rectangle([cx - hip_w // 2, torso_end + 1, cx + hip_w // 2, max(torso_end + 2, legs_start)], fill=(80, 70, 60, 255))
    d.rectangle([cx - hip_w // 2, legs_start, cx - 1, feet_y], fill=(60, 50, 45, 255))
    d.rectangle([cx + 1, legs_start, cx + hip_w // 2, feet_y], fill=(60, 50, 45, 255))
    return img


def test_direction_coherence_grid_clean_and_faulty(tmp_path):
    clean_sheet = Image.new("RGBA", (80, 80 * 8), (0, 0, 0, 0))
    for d in range(8):
        clean_sheet.alpha_composite(_make_figure(), (0, d * 80))
    clean_path = tmp_path / "clean_8dir.png"
    clean_sheet.save(clean_path)

    res = json.loads(ok(run(anatomy.check_direction_coherence(
        str(clean_path), directions=8, cell_width=80, cell_height=80,
    ))))
    assert res["coherent"] is True
    assert res["summary"]["height_drift_px"] == 0
    assert res["summary"]["feet_drift_px"] == 0
    assert all(p["flipped_iou"] == 1.0 for p in res["mirror_pairs"])

    # Inject height + feet + E/W asymmetry faults.
    bad_sheet = clean_sheet.copy()
    bad_sheet.paste((0, 0, 0, 0), (0, 2 * 80, 80, 3 * 80))
    bad_sheet.alpha_composite(_make_figure(feet_y=70, h=40, sh_w=26), (0, 2 * 80))
    bad_path = tmp_path / "bad_8dir.png"
    bad_sheet.save(bad_path)

    bad = json.loads(run(anatomy.check_direction_coherence(
        str(bad_path), directions=8, cell_width=80, cell_height=80,
    )))
    assert bad["coherent"] is False
    assert bad["summary"]["height_drift_px"] >= 9
    assert bad["summary"]["feet_drift_px"] >= 5
    ew = next(p for p in bad["mirror_pairs"] if p["pair"] == "E_W")
    assert ew["valid"] is False
    assert ew["flipped_iou"] < 0.85


def test_analyze_anatomy_proportions(tmp_path):
    fig = _make_figure(sh_w=18, hip_w=10)
    p = tmp_path / "hero.png"
    fig.save(p)
    rep = json.loads(ok(run(anatomy.analyze_anatomy_proportions(str(p)))))
    assert rep["empty"] is False
    assert 48 <= rep["height_px"] <= 52
    assert rep["ratios"]["shoulder_to_hip"] > 1.3
    assert rep["half_alpha_pixels"] == 0


def test_create_anatomy_template_and_check_multiframe(tmp_path):
    out = tmp_path / "template_8dir.aseprite"
    res = json.loads(ok(run(anatomy.create_anatomy_template(
        str(out), width=80, height=80, directions=8, figure_height=50, feet_y=64,
        palette=["#161016", "#A4673F", "#D79A62", "#ECC292"],
    ))))
    assert out.is_file()
    assert res["tags"] == ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
    info = json.loads(ok(run(animation.get_sprite_info(str(out)))))
    assert info["frames"] == 8
    assert [l["name"] for l in info["layers"]] == [
        "guide_anatomy", "silhouette", "body", "clothing", "head", "detail",
    ]
    coh = json.loads(ok(run(anatomy.check_direction_coherence(str(out), directions=8, layer_name="guide_anatomy"))))
    assert coh["coherent"] is True


def test_convert_reference_to_study_png_and_aseprite(tmp_path):
    # Synthetic engraving-style light-paper reference plate.
    ref = Image.new("RGBA", (320, 480), (242, 236, 222, 255))
    d = ImageDraw.Draw(ref)
    d.ellipse([130, 40, 190, 110], fill=(70, 52, 42, 255))
    d.rectangle([110, 112, 210, 265], fill=(92, 70, 58, 255))
    d.rectangle([120, 266, 155, 440], fill=(60, 46, 38, 255))
    d.rectangle([165, 266, 200, 440], fill=(60, 46, 38, 255))
    ref_path = tmp_path / "plate.png"
    ref.save(ref_path)

    out_png = tmp_path / "study.png"
    run(anatomy.convert_reference_to_study(
        str(ref_path), str(out_png), width=80, height=80, figure_height=50, feet_y=64,
        colors=8, background="auto", tolerance=24,
    ))
    assert out_png.is_file()
    with Image.open(out_png) as im:
        assert im.size == (80, 80)
        assert set(im.getchannel("A").get_flattened_data()) <= {0, 255}
        bb = im.getchannel("A").getbbox()
        assert bb is not None and 48 <= (bb[3] - bb[1]) <= 52

    out_ase = tmp_path / "study.aseprite"
    res = json.loads(ok(run(anatomy.convert_reference_to_study(
        str(ref_path), str(out_ase), width=80, height=80, figure_height=50, feet_y=64,
        colors=8, background="auto", add_guides=True,
    ))))
    assert out_ase.is_file()
    assert res["guides"] is True
    info = json.loads(ok(run(animation.get_sprite_info(str(out_ase)))))
    assert [l["name"] for l in info["layers"]] == ["reference_study", "guide_anatomy", "draw"]


def test_guide_anatomy_and_eight_dir():
    a = run(guide.animation_workflow_guide("anatomy"))
    b = run(guide.animation_workflow_guide("eight_dir"))
    assert "create_anatomy_template" in a
    assert "check_direction_coherence" in b
