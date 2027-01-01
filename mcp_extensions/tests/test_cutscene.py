"""Tests for narrative cutscene poses, 8-dir silhouette QA, shot composition, and multi-shot cutscene QA."""
import json
from pathlib import Path

from PIL import Image

from conftest import ok, run
from aseprite_mcp.tools import cutscene, guide


def test_all_12_poses_and_5_species_silhouette_qa(tmp_path):
    # Test all 12 poses across the 5 species (covering every pose and every species)
    species_cycle = ("human", "dwarf", "amurrun", "isok", "elf")
    for idx, pose_name in enumerate(sorted(cutscene.CUTSCENE_POSES)):
        sp = species_cycle[idx % len(species_cycle)]
        out = tmp_path / f"pose_{sp}_{pose_name}.png"
        res = json.loads(ok(run(cutscene.generate_cutscene_pose_sprite(
            str(out), pose=pose_name, species=sp, directions=8, frames=4, width=80, height=80, overwrite=True,
        ))))
        assert out.is_file()
        assert res["sheet_size"] == [320, 640]
        assert res["unique_colors"] <= 32

        aud = json.loads(run(cutscene.audit_pose_silhouette(str(out), cell_width=80, cell_height=80, expected_dirs=8, max_colors=32)))
        assert aud["valid"] is True, f"{sp}/{pose_name}: {aud['issues']}"
        assert aud["silhouette_score"] >= 80.0, f"{sp}/{pose_name}: score={aud['silhouette_score']}"
        assert aud["metrics"]["half_alpha_px"] == 0
        assert aud["metrics"]["edge_bleed_px"] == 0


def test_pose_silhouette_fault_injection(tmp_path):
    # 1. Half-alpha + edge bleed
    good = tmp_path / "good.png"
    ok(run(cutscene.generate_cutscene_pose_sprite(str(good), pose="oath_salute", species="human", directions=8, frames=2, overwrite=True)))
    bad = Image.open(good).convert("RGBA")
    bad.putpixel((0, 0), (200, 120, 90, 255))
    bad.putpixel((40, 40), (180, 180, 180, 128))
    bad_p = tmp_path / "bad.png"
    bad.save(bad_p)
    rep = json.loads(run(cutscene.audit_pose_silhouette(str(bad_p))))
    assert rep["valid"] is False
    assert any("half_alpha" in i for i in rep["issues"])
    assert any("edge_bleed" in i for i in rep["issues"])

    # 2. Empty sprite
    empty = Image.new("RGBA", (320, 640), (0, 0, 0, 0))
    ep = tmp_path / "empty.png"
    empty.save(ep)
    rep_e = json.loads(run(cutscene.audit_pose_silhouette(str(ep))))
    assert rep_e["valid"] is False
    assert any("empty_row" in i for i in rep_e["issues"])


def test_pose_aseprite_export_layers(tmp_path):
    ase = tmp_path / "dwarf_kneel.aseprite"
    res = json.loads(ok(run(cutscene.generate_cutscene_pose_sprite(
        str(ase), pose="kneel_oath", species="dwarf", directions=8, frames=2, overwrite=True,
    ))))
    assert ase.is_file()
    assert res["frames"] == 2
    assert res["directions"] == 8


def test_compose_shot_and_cutscene_qa(tmp_path):
    strip = tmp_path / "shot1_strip.png"
    ase = tmp_path / "shot1.aseprite"
    spec = {
        "id": "shot_01_test",
        "backdrop": "trove_gate",
        "camera": "pan_right",
        "actors": [
            {"id": "hero", "species": "human", "pose": "inspect_letter", "dir": "E", "x": 112, "y": 134},
            {"id": "guard", "species": "dwarf", "pose": "lantern_raise", "dir": "W", "x": 208, "y": 134},
        ],
    }
    res = json.loads(ok(run(cutscene.compose_cutscene_shot(
        str(ase), spec, width=320, height=180, frames=6, fps=8, export_strip=str(strip), overwrite=True,
    ))))
    assert ase.is_file() and strip.is_file()
    im = Image.open(strip)
    assert im.size == (320 * 8, 180)

    aud = json.loads(run(cutscene.audit_cutscene_qa(
        str(strip), metadata_json=json.dumps(res["shot_meta"]), frame_count=6, max_colors=64,
    )))
    assert aud["valid"] is True, aud["issues"]
    assert aud["cutscene_score"] >= 88.0, aud
    assert aud["metrics"]["eyeline_ok"] is True


def test_cutscene_qa_and_sequence_fault_injection(tmp_path):
    # Shot A valid
    s1 = tmp_path / "s1.png"
    r1 = json.loads(ok(run(cutscene.compose_cutscene_shot(
        str(s1),
        {
            "id": "s1",
            "backdrop": "trove_gate",
            "camera": "static",
            "actors": [
                {"id": "a", "species": "human", "pose": "oath_salute", "dir": "E", "x": 110, "y": 132},
                {"id": "b", "species": "dwarf", "pose": "lantern_raise", "dir": "W", "x": 210, "y": 132},
            ],
        },
        frames=4,
        overwrite=True,
    ))))

    # Subtitle occlusion fault
    bad_meta = json.loads(json.dumps(r1["shot_meta"]))
    bad_meta["actors"][0]["head_bbox"] = [100, 145, 118, 165]
    bad_meta["actors"][0]["dir"] = "W"
    bad_meta["actors"][0]["facing_x"] = -1.0
    rep_bad = json.loads(run(cutscene.audit_cutscene_qa(str(s1), metadata_json=json.dumps(bad_meta), frame_count=4, max_colors=64)))
    assert rep_bad["valid"] is False
    assert any("subtitle_occludes_actor" in i for i in rep_bad["issues"])
    assert any("broken_eyeline" in i for i in rep_bad["issues"])

    # Palette bloat + wrong size fault
    bloat = Image.new("RGB", (300, 160), (0, 0, 0))
    px = bloat.load()
    for y in range(160):
        for x in range(300):
            px[x, y] = ((x * 9) % 255, (y * 13) % 255, ((x + y) * 7) % 255)
    bp = tmp_path / "bloat.png"
    bloat.save(bp)
    rep_bloat = json.loads(run(cutscene.audit_cutscene_qa(str(bp), expected_width=320, expected_height=180, max_colors=48)))
    assert rep_bloat["valid"] is False
    assert any("cell_size_mismatch" in i for i in rep_bloat["issues"])
    assert any("palette_bloat" in i for i in rep_bloat["issues"])

    # 180-degree rule violation in sequence
    s2 = tmp_path / "s2.png"
    r2 = json.loads(ok(run(cutscene.compose_cutscene_shot(
        str(s2),
        {
            "id": "s2",
            "backdrop": "mist_road",
            "camera": "static",
            "actors": [
                {"id": "b", "species": "dwarf", "pose": "lantern_raise", "dir": "E", "x": 110, "y": 132},
                {"id": "a", "species": "human", "pose": "oath_salute", "dir": "W", "x": 210, "y": 132},
            ],
        },
        frames=4,
        overwrite=True,
    ))))
    seq_rep = json.loads(run(cutscene.audit_cutscene_sequence([str(s1), str(s2)], shot_metas=[r1["shot_meta"], r2["shot_meta"]], max_colors=64)))
    assert seq_rep["valid"] is False
    assert any("180_rule_violation" in i for i in seq_rep["sequence_issues"])

    # Valid sequence (consistent left-right order)
    s2_ok = tmp_path / "s2_ok.png"
    r2_ok = json.loads(ok(run(cutscene.compose_cutscene_shot(
        str(s2_ok),
        {
            "id": "s2_ok",
            "backdrop": "mist_road",
            "camera": "pan_left",
            "actors": [
                {"id": "a", "species": "human", "pose": "point_accuse", "dir": "E", "x": 112, "y": 132},
                {"id": "b", "species": "dwarf", "pose": "whisper_conspire", "dir": "W", "x": 208, "y": 132},
            ],
        },
        frames=4,
        overwrite=True,
    ))))
    seq_ok = json.loads(run(cutscene.audit_cutscene_sequence([str(s1), str(s2_ok)], shot_metas=[r1["shot_meta"], r2_ok["shot_meta"]], max_colors=64)))
    assert seq_ok["valid"] is True, seq_ok
    assert seq_ok["sequence_score"] >= 88.0

    # Guide check
    g = run(guide.animation_workflow_guide("cutscene"))
    assert "generate_cutscene_pose_sprite" in g
    assert "audit_cutscene_qa" in g
    assert "audit_cutscene_sequence" in g
