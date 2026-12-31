"""Tests for Cavalry, Mounts & Stables Engine (3-layer occlusion, multi-species fit, props, QA)."""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from PIL import Image

from aseprite_mcp.tools import cavalry, guide


def test_all_mounts_and_gaits_pass_audit() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for mt in cavalry.MOUNT_TYPES:
            for g in cavalry.GAITS:
                out = p / f"{mt}_{g}.png"
                r = json.loads(asyncio.run(cavalry.generate_mount_rig_sheet(
                    str(out), mount_type=mt, gait=g, frames=4, directions=8, overwrite=True,
                )))
                assert r["ok"] is True, (mt, g)
                assert r["audit"]["valid"] is True, (mt, g, r["audit"]["issues"])
                assert r["audit"]["metrics"]["diag_se_ne_delta"] >= 0.10, (mt, g, r["audit"]["metrics"])
                for lbl, sc in r["audit"]["metrics"]["mirror_iou"].items():
                    assert sc >= 0.90, (mt, g, lbl, sc)
        ase = p / "warhorse.aseprite"
        r_ase = json.loads(asyncio.run(cavalry.generate_mount_rig_sheet(str(ase), mount_type="warhorse", gait="gallop", frames=4, overwrite=True)))
        assert r_ase["ok"] is True and ase.is_file() and ase.stat().st_size > 100


def test_multi_species_pelvis_fit_and_stirrup_scaling() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        drops = {}
        for sp, mt, wp in (
            ("elfo", "strider_avian", "bow"),
            ("humano", "warhorse", "lance"),
            ("dwarf_heroic_m", "mountain_pony", "axe"),
            ("halfling", "strider_avian", "none"),
            ("kobold", "warhorse", "saber"),
        ):
            out = p / f"{sp}_{mt}.png"
            r = json.loads(asyncio.run(cavalry.compose_mounted_rider(
                str(out), mount_type=mt, species=sp, gait="gallop", weapon=wp, frames=4, directions=8, overwrite=True,
            )))
            assert r["ok"] is True and r["audit"]["valid"] is True, (sp, r["audit"]["issues"])
            drops[sp] = r["fit_report"]["stirrup_drop_px"]
        assert drops["elfo"] > drops["dwarf_heroic_m"]
        assert drops["elfo"] > drops["halfling"]


def test_stable_props_and_fault_injection() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for pt in cavalry.STABLE_PROPS:
            out = p / f"{pt}.png"
            r = json.loads(asyncio.run(cavalry.generate_stable_prop(str(out), prop_type=pt, overwrite=True)))
            assert r["ok"] is True and r["unique_colors"] <= 32
            with Image.open(out) as raw:
                assert all(a in (0, 255) for a in raw.convert("RGBA").getchannel("A").tobytes())

        # Fault injection on audit_mounted_sprite
        good = p / "good.png"
        asyncio.run(cavalry.generate_mount_rig_sheet(str(good), mount_type="warhorse", frames=2, directions=8, overwrite=True))
        with Image.open(good) as raw:
            bad = raw.convert("RGBA")
        bad.putpixel((20, 20), (255, 0, 0, 128))
        bad.putpixel((0, 10), (255, 255, 255, 255))
        bad_p = p / "bad.png"
        bad.save(bad_p)
        aud = json.loads(asyncio.run(cavalry.audit_mounted_sprite(str(bad_p), cell_width=112, cell_height=96, directions=8, frames=2)))
        assert aud["valid"] is False
        assert any("half_alpha" in x for x in aud["issues"])
        assert any("edge_bleed" in x for x in aud["issues"])


def test_cavalry_guide_present() -> None:
    txt = asyncio.run(guide.animation_workflow_guide("cavalry"))
    assert "PELVIS" in txt
    assert "strider_avian" in txt
