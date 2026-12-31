"""Tests for pixel-art animatic storyboard, Blender-to-Aseprite pixelization, film QA, and strip export."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

from conftest import ok, run
from aseprite_mcp.tools import animatic, animation, guide


def _make_render_frames(folder: Path, count: int = 4, size: tuple[int, int] = (640, 360)) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        img = Image.new("RGB", size, (18, 26, 44))
        d = ImageDraw.Draw(img)
        # Background gradient band and moving glowing orb inside safe zone.
        d.rectangle([0, size[1] // 2, size[0], size[1]], fill=(34, 42, 60))
        ox = 180 + i * 70
        oy = size[1] // 2 - 20
        d.ellipse([ox - 40, oy - 40, ox + 40, oy + 40], fill=(95, 240, 230))
        d.rectangle([ox - 80, oy + 10, ox - 50, oy + 90], fill=(200, 178, 138))
        img.save(folder / f"{i + 1:03d}.png")


def test_storyboard_and_export_cine_strip(tmp_path):
    ase = tmp_path / "board.aseprite"
    shots = [
        {"name": "open", "frames": 3, "duration_ms": 125, "bg": "#0e1424"},
        {"name": "ritual", "frames": 3, "duration_ms": 100, "bg": "#122036", "fx": "#5ff0e6"},
    ]
    res = json.loads(ok(run(animatic.create_animatic_storyboard(str(ase), shots, width=320, height=180, letterbox_px=20))))
    assert ase.is_file()
    assert res["frames"] == 6
    assert res["tags"] == ["open", "ritual"]
    info = json.loads(ok(run(animation.get_sprite_info(str(ase)))))
    assert [l["name"] for l in info["layers"]] == ["bg_far", "bg_mid", "actors", "fx_overlay", "camera_guides"]

    strip = tmp_path / "board_strip.png"
    exp = json.loads(ok(run(animatic.export_cine_strip(str(ase), str(strip), cols=8, fps=8, y_offset=12))))
    assert strip.is_file()
    assert exp["sheet_size"] == [320 * 8, 180]
    assert exp["quadros_entry"]["board"] == {"n": 6, "fps": 8, "y": 12}

    aud = json.loads(ok(run(animatic.audit_animatic_film(str(strip), frame_count=6, max_colors=48))))
    assert aud["valid"] is True, aud["issues"]
    assert aud["metrics"]["frames"] == 6


def test_pixelize_render_sequence_and_audit(tmp_path):
    src = tmp_path / "renders"
    _make_render_frames(src, count=4, size=(640, 360))
    ase = tmp_path / "shot.aseprite"
    strip = tmp_path / "shot_strip.png"
    res = json.loads(ok(run(animatic.pixelize_render_sequence(
        str(src), str(ase), width=320, height=180, colors=24, dither="bayer", fps=8, cols=8, export_strip=str(strip),
    ))))
    assert ase.is_file() and strip.is_file()
    assert res["frames"] == 4
    assert res["unique_colors"] <= 24

    aud_ase = json.loads(ok(run(animatic.audit_animatic_film(str(ase), max_colors=32))))
    assert aud_ase["valid"] is True, aud_ase["issues"]

    aud_strip = json.loads(ok(run(animatic.audit_animatic_film(str(strip), frame_count=4, max_colors=32))))
    assert aud_strip["valid"] is True, aud_strip["issues"]


def test_audit_animatic_film_catches_faults(tmp_path):
    # Color bloat + wrong resolution + huge luma jump.
    noisy = Image.new("RGB", (300, 170), (0, 0, 0))
    px = noisy.load()
    for y in range(170):
        for x in range(300):
            px[x, y] = ((x * 7) % 255, (y * 11) % 255, ((x + y) * 5) % 255)
    p = tmp_path / "bad.png"
    noisy.save(p)
    rep = json.loads(run(animatic.audit_animatic_film(str(p), expected_width=320, expected_height=180, max_colors=48)))
    assert rep["valid"] is False
    assert any("cell_size_mismatch" in x for x in rep["issues"])
    assert any("palette_bloat" in x for x in rep["issues"])

    g = run(guide.animation_workflow_guide("animatic"))
    assert "pixelize_render_sequence" in g
    assert "audit_animatic_film" in g
