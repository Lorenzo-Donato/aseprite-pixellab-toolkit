"""Tests for Alikhann Environment, Flora, Crops, Produce Icons & Enterable Mountains."""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from PIL import Image

from aseprite_mcp.tools import environment, guide


def test_all_trees_and_harvest_variant() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for tt in environment.TREE_TYPES:
            out = p / f"{tt}.png"
            r = json.loads(asyncio.run(environment.generate_tree_sprite(str(out), tree_type=tt, overwrite=True)))
            assert r["ok"] is True, (tt, r)
            aud = json.loads(asyncio.run(environment.audit_environment_asset(str(out), max_colors=36)))
            assert aud["valid"] is True, (tt, aud["issues"])

        harv = p / "apple_harvested.png"
        rh = json.loads(asyncio.run(environment.generate_tree_sprite(str(harv), tree_type="apple_tree", variant="harvested", overwrite=True)))
        assert rh["ok"] is True
        audh = json.loads(asyncio.run(environment.audit_environment_asset(str(harv), max_colors=36)))
        assert audh["valid"] is True, audh["issues"]

        ase = p / "tree.aseprite"
        ra = json.loads(asyncio.run(environment.generate_tree_sprite(str(ase), tree_type="apple_tree", overwrite=True)))
        assert ra["ok"] is True and ase.is_file() and ase.stat().st_size > 100


def test_all_crops_and_stages() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for ct in environment.CROP_TYPES:
            out = p / f"{ct}.png"
            r = json.loads(asyncio.run(environment.generate_crop_sprite(str(out), crop_type=ct, stage="ripe", overwrite=True)))
            assert r["ok"] is True, (ct, r)
            aud = json.loads(asyncio.run(environment.audit_environment_asset(str(out), max_colors=36)))
            assert aud["valid"] is True, (ct, aud["issues"])

        for ct in ("wheat_plot", "pumpkin_patch"):
            for st in ("sprout", "harvested"):
                out = p / f"{ct}_{st}.png"
                r = json.loads(asyncio.run(environment.generate_crop_sprite(str(out), crop_type=ct, stage=st, overwrite=True)))
                assert r["ok"] is True
                aud = json.loads(asyncio.run(environment.audit_environment_asset(str(out), max_colors=36)))
                assert aud["valid"] is True, (ct, st, aud["issues"])

        ase = p / "crop.aseprite"
        ra = json.loads(asyncio.run(environment.generate_crop_sprite(str(ase), crop_type="pumpkin_patch", overwrite=True)))
        assert ra["ok"] is True and ase.is_file() and ase.stat().st_size > 100


def test_all_15_produce_icons() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for it in environment.PRODUCE_ITEMS:
            out = p / f"{it}.png"
            r = json.loads(asyncio.run(environment.generate_produce_icon(str(out), item_type=it, size=28, overwrite=True)))
            assert r["ok"] is True, (it, r)
            aud = json.loads(asyncio.run(environment.audit_environment_asset(str(out), category="icon", max_colors=16)))
            assert aud["valid"] is True, (it, aud["issues"])

        ase = p / "apple.aseprite"
        ra = json.loads(asyncio.run(environment.generate_produce_icon(str(ase), item_type="apple", size=28, overwrite=True)))
        assert ra["ok"] is True and ase.is_file() and ase.stat().st_size > 100


def test_all_mountains_and_enterable_corridors() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for mt in environment.MOUNTAIN_TYPES:
            w, h = (128, 96) if mt == "cliff_outcrop" else (240, 196)
            out = p / f"{mt}.png"
            r = json.loads(asyncio.run(environment.generate_mountain_structure(str(out), mountain_type=mt, width=w, height=h, overwrite=True)))
            assert r["ok"] is True, (mt, r)
            ent = mt in ("cavern_mountain", "mine_mountain", "taltaria_cavern")
            aud = json.loads(asyncio.run(environment.audit_environment_asset(
                str(out),
                max_colors=36,
                check_portal_opening=ent,
                collision_boxes=r.get("boxes") if ent else None,
            )))
            assert aud["valid"] is True, (mt, aud["issues"])
            if ent:
                assert aud["portal_dark_ratio"] >= 0.50
                assert aud["corridor_clear"] is True

        ase = p / "cavern.aseprite"
        ra = json.loads(asyncio.run(environment.generate_mountain_structure(str(ase), mountain_type="cavern_mountain", overwrite=True)))
        assert ra["ok"] is True and ase.is_file() and ase.stat().st_size > 100


def test_fault_injection_and_guide() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        good = p / "cav.png"
        r = json.loads(asyncio.run(environment.generate_mountain_structure(str(good), mountain_type="cavern_mountain", overwrite=True)))
        with Image.open(good) as raw:
            bad = raw.convert("RGBA")
        # Inject half-alpha, isolated orphan pixel at (1, 1), and stray mana-cyan pixel
        bad.putpixel((1, 1), (200, 200, 200, 255))
        bad.putpixel((120, 40), (10, 220, 220, 255))
        bad.putpixel((122, 40), (200, 200, 200, 128))
        bad_p = p / "bad.png"
        bad.save(bad_p)
        aud = json.loads(asyncio.run(environment.audit_environment_asset(
            str(bad_p),
            check_portal_opening=True,
            collision_boxes=[[-20, -40, 40, 40]],
        )))
        assert aud["valid"] is False
        assert aud["half_alpha_pixels"] >= 1
        assert aud["orphan_pixels"] >= 1
        assert aud["cyan_pixels"] >= 1
        assert aud["corridor_clear"] is False

    txt = asyncio.run(guide.animation_workflow_guide("environment_assets"))
    assert "generate_mountain_structure" in txt
    assert "audit_environment_asset" in txt


def test_all_four_hero_landmarks_and_ruin_portal() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for lm in environment.LANDMARK_TYPES:
            out = p / f"{lm}.png"
            r = json.loads(asyncio.run(environment.generate_landmark_structure(str(out), landmark_type=lm, overwrite=True)))
            assert r["ok"] is True, (lm, r)
            is_portal = lm == "ruin_mountain_portal"
            aud = json.loads(asyncio.run(environment.audit_environment_asset(
                str(out),
                max_colors=36,
                check_portal_opening=is_portal,
                collision_boxes=r.get("boxes") if is_portal else None,
            )))
            assert aud["valid"] is True, (lm, aud["issues"])
            if is_portal:
                assert aud["portal_dark_ratio"] >= 0.50
                assert aud["corridor_clear"] is True

        ase = p / "forge.aseprite"
        ra = json.loads(asyncio.run(environment.generate_landmark_structure(str(ase), landmark_type="dwarf_forge", overwrite=True)))
        assert ra["ok"] is True and ase.is_file() and ase.stat().st_size > 100
