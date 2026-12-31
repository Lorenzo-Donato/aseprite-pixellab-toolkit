"""Tests for Alikhann 16+ Blood, Bleed, Poison & Ground-Decal Engine."""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from PIL import Image

from aseprite_mcp.tools import blood, guide


def test_all_eight_blood_effects_and_audit() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for et in blood.EFFECT_TYPES:
            out = p / f"{et}.png"
            r = json.loads(asyncio.run(blood.generate_blood_fx(
                str(out), effect_type=et, width=64, height=64, frames=8, intensity="heavy", tint_mode="crimson" if "poison" not in et else "venom", overwrite=True,
            )))
            assert r["ok"] is True
            aud = json.loads(asyncio.run(blood.audit_blood_fx(str(out), expected_frames=8, cell_width=64, cell_height=64, max_colors=24)))
            assert aud["valid"] is True, (et, aud["issues"])


def test_all_four_decals_and_aseprite_export() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for dt in blood.DECAL_TYPES:
            out = p / f"{dt}.png"
            r = json.loads(asyncio.run(blood.generate_ground_decal(
                str(out), decal_type=dt, width=64, height=48, frames=6, tint_mode="venom" if "poison" in dt else "crimson", overwrite=True,
            )))
            assert r["ok"] is True
            aud = json.loads(asyncio.run(blood.audit_blood_fx(str(out), expected_frames=6, cell_width=64, cell_height=48, max_colors=24)))
            assert aud["valid"] is True, (dt, aud["issues"])

        ase_fx = p / "spray.aseprite"
        r_ase = json.loads(asyncio.run(blood.generate_blood_fx(str(ase_fx), effect_type="arterial_spray", frames=4, overwrite=True)))
        assert r_ase["ok"] is True and ase_fx.is_file() and ase_fx.stat().st_size > 100

        ase_dc = p / "pool.aseprite"
        r_dc = json.loads(asyncio.run(blood.generate_ground_decal(str(ase_dc), decal_type="blood_pool", frames=4, overwrite=True)))
        assert r_dc["ok"] is True and ase_dc.is_file() and ase_dc.stat().st_size > 100


def test_grayscale_tint_and_fault_injection() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        gray = p / "gray.png"
        asyncio.run(blood.generate_blood_fx(str(gray), effect_type="bleed_rupture", frames=6, tint_mode="grayscale", overwrite=True))
        aud_ok = json.loads(asyncio.run(blood.audit_blood_fx(str(gray), expected_frames=6, cell_width=64, cell_height=64, check_grayscale=True)))
        assert aud_ok["valid"] is True, aud_ok["issues"]

        # Inject half-alpha, edge bleed, and non-gray color pixel
        with Image.open(gray) as im:
            bad = im.convert("RGBA")
        bad.putpixel((20, 20), (220, 40, 40, 128))
        bad.putpixel((0, 10), (200, 200, 200, 255))
        bad_p = p / "bad.png"
        bad.save(bad_p)
        aud_bad = json.loads(asyncio.run(blood.audit_blood_fx(str(bad_p), expected_frames=6, cell_width=64, cell_height=64, check_grayscale=True)))
        assert aud_bad["valid"] is False
        assert aud_bad["half_alpha_pixels"] >= 1
        assert aud_bad["non_gray_pixels"] >= 1
        assert 1 in aud_bad["edge_bleed_frames"]


def test_blood_guide_present() -> None:
    txt = asyncio.run(guide.animation_workflow_guide("blood"))
    assert "audit_blood_fx" in txt
    assert "blood_pool" in txt
