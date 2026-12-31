"""Tests for Hair QA, Multi-Strand Enhancer, and 3D Complex Hair Generator."""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from aseprite_mcp.tools import guide, hair


def test_audit_flags_flat_helmet_with_specks_and_static_2d() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "weird.png"
        im = Image.new("RGBA", (448, 56), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(8):
            ox = i * 56
            d.ellipse([ox + 18, 12, ox + 38, 30], fill=(120, 120, 120, 255), outline=(30, 30, 30, 255))
            # Add floating detached speck
            im.putpixel((ox + 10, 10), (140, 140, 140, 255))
        im.save(p)
        rep = json.loads(asyncio.run(hair.audit_hair_strip(str(p))))
        assert rep["valid"] is False
        assert "flat_helmet_blob" in rep["weirdness_flags"]
        assert "detached_floating_specks" in rep["weirdness_flags"]
        assert "static_2d_cutout" in rep["weirdness_flags"]
        assert "low_tone_depth" in rep["weirdness_flags"]


def test_enhance_hair_strands_improves_score_and_exports_aseprite() -> None:
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "flat.png"
        out_png = Path(td) / "enh.png"
        out_ase = Path(td) / "enh.aseprite"
        im = Image.new("RGBA", (448, 56), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(8):
            ox = i * 56
            rx = 10 if i in (0, 4) else (8 if i in (2, 6) else 9)
            d.ellipse([ox + 28 - rx, 12, ox + 28 + rx, 32], fill=(128, 128, 128, 255), outline=(30, 30, 30, 255))
            im.putpixel((ox + 11, 11), (140, 140, 140, 255))
        im.save(src)
        r = json.loads(asyncio.run(hair.enhance_hair_strands(str(src), str(out_png), overwrite=True)))
        assert r["ok"] is True
        assert r["after_score"] > r["before_score"], r
        assert r["after_metrics"]["detached_specks"] == 0
        assert r["after_metrics"]["non_grayscale_pixels"] == 0
        assert r["after_metrics"]["half_alpha_total"] == 0

        r_ase = json.loads(asyncio.run(hair.enhance_hair_strands(str(src), str(out_ase), overwrite=True)))
        assert r_ase["ok"] is True and out_ase.is_file() and out_ase.stat().st_size > 100


def test_all_ten_complex_hairs_pass_audit() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for sid in hair.COMPLEX_HAIRS:
            out = p / f"{sid}.png"
            r = json.loads(asyncio.run(hair.generate_complex_hair(str(out), style_id=sid, overwrite=True)))
            assert r["ok"] is True, sid
            assert r["valid"] is True, (sid, r["hair_score"], r["weirdness_flags"])
            assert r["hair_score"] >= 65.0, (sid, r["hair_score"])
            assert r["metrics"]["detached_specks"] == 0, sid
            assert r["metrics"]["non_grayscale_pixels"] == 0, sid
            assert r["metrics"]["half_alpha_total"] == 0, sid
        ase = p / "crown.aseprite"
        r2 = json.loads(asyncio.run(hair.generate_complex_hair(str(ase), style_id="cab_tranca_coroa", overwrite=True)))
        assert r2["ok"] is True and ase.is_file()


def test_hair_guide_present() -> None:
    txt = asyncio.run(guide.animation_workflow_guide("hair"))
    assert "audit_hair_strip" in txt
    assert "generate_complex_hair" in txt
