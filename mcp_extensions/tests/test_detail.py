"""Tests for Fine Pixel Craft Engine (sel-out, directional form relief, jaggie cleanup, craft_score)."""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from aseprite_mcp.tools import detail, guide


def _make_flat_sprite(path: Path) -> None:
    im = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Chunky flat sprite with pure black outline and large solid interior fill.
    d.rectangle([12, 10, 35, 38], fill=(160, 120, 96, 255), outline=(0, 0, 0, 255))
    # Add an extra L-double outer corner pixel at top-left.
    im.putpixel((11, 10), (0, 0, 0, 255))
    im.putpixel((12, 9), (0, 0, 0, 255))
    im.save(path)


def test_analyze_flags_noisy_half_alpha_sprite() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "bad.png"
        _make_flat_sprite(p)
        im = Image.open(p).convert("RGBA")
        # Inject semi-transparent fringe + isolated orphan pixels.
        im.putpixel((20, 20), (255, 0, 255, 128))
        im.putpixel((24, 24), (10, 250, 10, 255))
        im.putpixel((28, 28), (250, 250, 10, 255))
        im.save(p)
        rep = json.loads(asyncio.run(detail.analyze_pixel_craft_quality(str(p))))
        assert rep["valid"] is False
        assert rep["metrics"]["half_alpha_total"] >= 1
        assert rep["metrics"]["orphan_pixels"] >= 2
        assert rep["craft_score"] < 70.0


def test_refine_pixel_craft_improves_score_and_exports_aseprite() -> None:
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "flat.png"
        out_png = Path(td) / "refined.png"
        out_ase = Path(td) / "refined.aseprite"
        _make_flat_sprite(src)

        r_png = json.loads(asyncio.run(detail.refine_pixel_craft(
            str(src), str(out_png), light_dir="top_left", outline_mode="selective",
            form_shading=0.45, cleanup_jaggies=True, overwrite=True,
        )))
        assert r_png["ok"] is True
        assert r_png["after_score"] > r_png["before_score"]
        assert r_png["after_metrics"]["half_alpha_total"] == 0
        assert r_png["after_metrics"]["sel_out_ratio"] > r_png["before_metrics"]["sel_out_ratio"]
        assert r_png["after_metrics"]["value_contrast_range"] > r_png["before_metrics"]["value_contrast_range"]

        with Image.open(out_png) as im:
            assert all(a in (0, 255) for a in im.convert("RGBA").getchannel("A").tobytes())

        r_ase = json.loads(asyncio.run(detail.refine_pixel_craft(
            str(src), str(out_ase), light_dir="top_left", overwrite=True,
        )))
        assert r_ase["ok"] is True
        assert out_ase.is_file() and out_ase.stat().st_size > 100


def test_pixel_craft_guide_present() -> None:
    txt = asyncio.run(guide.animation_workflow_guide("pixel_craft"))
    assert "sel-out" in txt
    assert "refine_pixel_craft" in txt
