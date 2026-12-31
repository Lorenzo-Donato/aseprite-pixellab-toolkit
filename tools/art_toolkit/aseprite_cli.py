"""Aseprite CLI wrapper and source inventory (read-only inspection + non-destructive export)."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

CANDIDATE_PATHS = [
    r"C:\Program Files\Aseprite\Aseprite.exe",
    r"C:\Program Files (x86)\Steam\steamapps\common\Aseprite\Aseprite.exe",
    r"C:\Aseprite\Aseprite.exe",
    "/usr/bin/aseprite",
    "/Applications/Aseprite.app/Contents/MacOS/aseprite",
]

TEMPLATES: dict[str, dict] = {
    "object": {"width": 64, "height": 64, "frames": 1, "layers": "shadow,base,detail", "tag": ""},
    "weapon": {"width": 48, "height": 24, "frames": 1, "layers": "handle,blade,highlight", "tag": ""},
    "portrait": {"width": 64, "height": 64, "frames": 1, "layers": "bg,body,head,accent", "tag": ""},
    "head_strip": {"width": 448, "height": 56, "frames": 1, "layers": "base,detail,outline", "tag": ""},
    "char_sheet": {"width": 8800, "height": 640, "frames": 1, "layers": "body,armor,detail", "tag": ""},
    "anim_strip": {"width": 80, "height": 80, "frames": 4, "layers": "body,fx", "tag": "idle"},
}


def find_aseprite() -> str | None:
    on_path = shutil.which("aseprite")
    if on_path:
        return on_path
    for c in CANDIDATE_PATHS:
        if os.path.exists(c):
            return c
    return None


def inventory_sources(root: Path) -> dict:
    files = sorted((root / "art_src").rglob("*.aseprite")) if (root / "art_src").exists() else []
    by_folder: dict[str, int] = {}
    for p in files:
        rel = p.relative_to(root / "art_src").parts
        key = rel[0] if len(rel) > 1 else "(root)"
        by_folder[key] = by_folder.get(key, 0) + 1
    return {
        "aseprite_exe": find_aseprite(),
        "total_aseprite_files": len(files),
        "by_folder": by_folder,
        "sample_files": [str(p.relative_to(root)) for p in files[:10]],
        "templates": sorted(TEMPLATES.keys()),
    }


def inspect_file(aseprite_path: Path, exe: str | None = None) -> dict:
    exe = exe or find_aseprite()
    if not exe:
        return {"ok": False, "error": "Aseprite executable not found"}
    bridge = Path(__file__).parent / "aseprite_bridge.lua"
    with tempfile.TemporaryDirectory() as td:
        out_json = Path(td) / "inspect.json"
        cmd = [
            exe,
            "-b",
            str(aseprite_path),
            "--script-param",
            "mode=inspect",
            "--script-param",
            f"out={out_json}",
            "--script",
            str(bridge),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        if out_json.exists():
            try:
                data = json.loads(out_json.read_text(encoding="utf-8"))
                return {"ok": True, "data": data}
            except json.JSONDecodeError as exc:
                return {"ok": False, "error": f"Bad JSON from Lua bridge: {exc}"}
        return {"ok": False, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def export_spritesheet(aseprite_path: Path, out_png: Path, exe: str | None = None) -> dict:
    """Export an .aseprite file headlessly to a horizontal PNG spritesheet + JSON metadata."""
    exe = exe or find_aseprite()
    if not exe:
        return {"ok": False, "error": "Aseprite executable not found"}
    out_png.parent.mkdir(parents=True, exist_ok=True)
    bridge = Path(__file__).parent / "aseprite_bridge.lua"
    cmd = [
        exe,
        "-b",
        str(aseprite_path),
        "--script-param",
        "mode=export",
        "--script-param",
        f"out={out_png}",
        "--script",
        str(bridge),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    json_path = Path(str(out_png) + ".json")
    ok = proc.returncode == 0 and out_png.exists()
    return {
        "ok": ok,
        "png": str(out_png),
        "json": str(json_path) if json_path.exists() else None,
        "returncode": proc.returncode,
        "stderr": proc.stderr,
    }


def create_template(
    out_aseprite: Path,
    kind: str = "object",
    width: int | None = None,
    height: int | None = None,
    frames: int | None = None,
    exe: str | None = None,
) -> dict:
    """Create a layered .aseprite template using Alikhann's dark-fantasy base palette."""
    exe = exe or find_aseprite()
    if not exe:
        return {"ok": False, "error": "Aseprite executable not found"}
    if kind not in TEMPLATES:
        return {"ok": False, "error": f"Unknown template kind: {kind} (choices: {sorted(TEMPLATES)})"}
    cfg = TEMPLATES[kind]
    w = int(width or cfg["width"])
    h = int(height or cfg["height"])
    n_frames = int(frames or cfg["frames"])
    out_aseprite.parent.mkdir(parents=True, exist_ok=True)
    bridge = Path(__file__).parent / "aseprite_bridge.lua"
    cmd = [
        exe,
        "-b",
        "--script-param",
        "mode=new_template",
        "--script-param",
        f"width={w}",
        "--script-param",
        f"height={h}",
        "--script-param",
        f"frames={n_frames}",
        "--script-param",
        f"layers={cfg['layers']}",
        "--script-param",
        f"tag={cfg['tag']}",
        "--script-param",
        f"out={out_aseprite}",
        "--script",
        str(bridge),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    ok = proc.returncode == 0 and out_aseprite.exists()
    return {
        "ok": ok,
        "kind": kind,
        "file": str(out_aseprite),
        "size": [w, h],
        "frames": n_frames,
        "layers": cfg["layers"].split(","),
        "returncode": proc.returncode,
        "stderr": proc.stderr,
    }


def create_anatomy_template(
    out_aseprite: Path,
    archetype: str = "average_adult",
    skin_ramp: str = "mst_05",
    directions: int = 8,
    width: int = 80,
    height: int = 80,
    feet_y: int = 64,
    exe: str | None = None,
) -> dict:
    """Create a layered 8-direction .aseprite anatomy template from proportions.py archetypes."""
    from . import proportions

    exe = exe or find_aseprite()
    if not exe:
        return {"ok": False, "error": "Aseprite executable not found"}
    if archetype not in proportions.BODY_ARCHETYPES:
        return {"ok": False, "error": f"Unknown archetype: {archetype}"}
    if skin_ramp not in proportions.SKIN_TONE_RAMPS:
        return {"ok": False, "error": f"Unknown skin ramp: {skin_ramp}"}

    arch = proportions.BODY_ARCHETYPES[archetype]
    ramp = proportions.SKIN_TONE_RAMPS[skin_ramp]["ramp"]
    # Combine skin ramp with core Alikhann ink/steel/bronze/linen accents.
    palette = list(dict.fromkeys(ramp + ["#343A48", "#5C6676", "#98A4B2", "#543622", "#926234", "#CC984E", "#382820", "#604430", "#8A664A"]))
    fig_h = max(16, min(height - 6, int(round(float(arch["H"]) * 1.08))))
    out_aseprite.parent.mkdir(parents=True, exist_ok=True)
    bridge = Path(__file__).parent / "aseprite_bridge.lua"
    tags = "S,SE,E,NE,N,NW,W,SW" if directions == 8 else ",".join(f"dir_{i+1}" for i in range(directions))
    cmd = [
        exe,
        "-b",
        "--script-param", "mode=anatomy_guide",
        "--script-param", f"width={width}",
        "--script-param", f"height={height}",
        "--script-param", f"directions={directions}",
        "--script-param", f"figure_height={fig_h}",
        "--script-param", f"feet_y={feet_y}",
        "--script-param", f"head_ratio={arch['head_ratio']}",
        "--script-param", f"shoulder_width={arch['shoulder_width_px']}",
        "--script-param", f"hip_width={arch['hip_width_px']}",
        "--script-param", f"palette={','.join(palette)}",
        "--script-param", f"tags={tags}",
        "--script-param", f"out={out_aseprite}",
        "--script", str(bridge),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    ok = proc.returncode == 0 and out_aseprite.exists()
    return {
        "ok": ok,
        "file": str(out_aseprite),
        "archetype": archetype,
        "skin_ramp": skin_ramp,
        "size": [width, height],
        "figure_height": fig_h,
        "feet_y": feet_y,
        "directions": directions,
        "palette_size": len(palette),
        "returncode": proc.returncode,
        "stderr": proc.stderr,
    }


def combat_frames(root: Path, exe: str | None = None) -> None:
    """Rebuild the editable source sheets and project textures with Aseprite."""
    exe = exe or find_aseprite()
    if not exe:
        raise FileNotFoundError("Aseprite")
    bridge = Path(__file__).with_name("combat_frames.lua")
    subprocess.run([exe, "-b", "--script-param", f"root={root.as_posix()}",
                    "--script", str(bridge)], check=True, cwd=root)
