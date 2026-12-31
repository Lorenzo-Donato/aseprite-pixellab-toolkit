"""Tests for Alikhann Top-Down Weather, Environmental Particles & Lightning Engine."""
from __future__ import annotations

import asyncio
import json
import tempfile
from pathlib import Path

from PIL import Image

from aseprite_mcp.tools import guide, weather


def test_all_weather_particle_types_and_audit() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for wt in weather.WEATHER_PARTICLE_TYPES:
            out = p / f"{wt}.png"
            r = json.loads(asyncio.run(weather.generate_weather_particle_strip(
                str(out), weather_type=wt, width=32, height=32, frames=6, overwrite=True,
            )))
            assert r["ok"] is True, (wt, r)
            aud = json.loads(asyncio.run(weather.audit_weather_fx(
                str(out), expected_frames=6, cell_width=32, cell_height=32, max_colors=16,
            )))
            assert aud["valid"] is True, (wt, aud["issues"])

        ase = p / "rain.aseprite"
        ra = json.loads(asyncio.run(weather.generate_weather_particle_strip(
            str(ase), weather_type="rain_drop", width=32, height=32, frames=4, overwrite=True,
        )))
        assert ra["ok"] is True and ase.is_file() and ase.stat().st_size > 100


def test_all_lightning_variants_and_palettes() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for var in weather.LIGHTNING_VARIANTS:
            for pal in weather.LIGHTNING_PALETTES:
                w, h, n = (64, 48, 6) if var == "ground_scorch" else ((96, 64, 6) if var == "sheet_flash_arc" else (64, 128, 8))
                out = p / f"{var}_{pal}.png"
                r = json.loads(asyncio.run(weather.generate_lightning_event(
                    str(out), variant=var, width=w, height=h, frames=n, palette=pal, overwrite=True,
                )))
                assert r["ok"] is True, (var, pal, r)
                aud = json.loads(asyncio.run(weather.audit_weather_fx(
                    str(out),
                    expected_frames=n,
                    cell_width=w,
                    cell_height=h,
                    allow_top_entry=var in ("sky_strike", "fork_bolt"),
                    max_colors=24,
                )))
                assert aud["valid"] is True, (var, pal, aud["issues"])

        ase = p / "bolt.aseprite"
        ra = json.loads(asyncio.run(weather.generate_lightning_event(
            str(ase), variant="sky_strike", width=64, height=128, frames=4, overwrite=True,
        )))
        assert ra["ok"] is True and ase.is_file() and ase.stat().st_size > 100


def test_all_tileable_overlays_loop_and_quadrants() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for ov in weather.WEATHER_OVERLAY_TYPES:
            out = p / f"{ov}.png"
            r = json.loads(asyncio.run(weather.generate_weather_tile_overlay(
                str(out), weather_type=ov, width=64, height=64, frames=6, overwrite=True,
            )))
            assert r["ok"] is True, (ov, r)
            aud = json.loads(asyncio.run(weather.audit_weather_fx(
                str(out),
                expected_frames=6,
                cell_width=64,
                cell_height=64,
                check_tileable=True,
                check_loop=True,
                max_colors=16,
            )))
            assert aud["valid"] is True, (ov, aud["issues"])


def test_compose_weather_scene_and_fault_injection() -> None:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        floor = p / "floor.png"
        Image.new("RGBA", (32, 32), (62, 60, 72, 255)).save(floor)
        png_out = p / "scene.png"
        gif_out = p / "scene.gif"
        r1 = json.loads(asyncio.run(weather.compose_weather_scene(
            str(floor), str(png_out), weather_preset="storm", frames=6, width=192, height=128, overwrite=True,
        )))
        r2 = json.loads(asyncio.run(weather.compose_weather_scene(
            str(floor), str(gif_out), weather_preset="storm", frames=6, width=192, height=128, overwrite=True,
        )))
        assert r1["ok"] is True and png_out.is_file()
        assert r2["ok"] is True and gif_out.is_file() and gif_out.stat().st_size > 200

        # Fault injection: half-alpha, edge bleed, and vanished last frame on check_loop=True
        good = p / "good.png"
        asyncio.run(weather.generate_weather_particle_strip(str(good), weather_type="snow_flake", width=32, height=32, frames=6, overwrite=True))
        with Image.open(good) as im:
            bad = im.convert("RGBA")
        bad.putpixel((10, 10), (200, 220, 255, 128))
        bad.putpixel((0, 10), (255, 255, 255, 255))
        # Clear last frame completely to trigger loop discontinuity
        for y in range(32):
            for x in range(32 * 5, 32 * 6):
                bad.putpixel((x, y), (0, 0, 0, 0))
        bad_p = p / "bad.png"
        bad.save(bad_p)
        aud = json.loads(asyncio.run(weather.audit_weather_fx(
            str(bad_p), expected_frames=6, cell_width=32, cell_height=32, check_loop=True,
        )))
        assert aud["valid"] is False
        assert aud["half_alpha_pixels"] >= 1
        assert 1 in aud["edge_bleed_frames"]
        assert any("Loop discontinuity" in x for x in aud["issues"])


def test_weather_guide_present() -> None:
    txt = asyncio.run(guide.animation_workflow_guide("weather"))
    assert "generate_lightning_event" in txt
    assert "audit_weather_fx" in txt
