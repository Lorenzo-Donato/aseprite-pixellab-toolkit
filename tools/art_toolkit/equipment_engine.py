"""Equipment Layer Engine: verifies modular separation, _2m sheet parity, and character compositing."""

import json
from pathlib import Path

from . import png_io


def audit_equipment(root: Path, profile: dict) -> dict:
    eq = json.loads((root / "data/equipment.json").read_text(encoding="utf-8"))
    held = json.loads((root / "data/held.json").read_text(encoding="utf-8"))
    looks = json.loads((root / "data/looks.json").read_text(encoding="utf-8"))
    actors = json.loads((root / "data/actors.json").read_text(encoding="utf-8"))

    missing = []
    warnings = []

    held_ok = 0
    for wid, meta in held.items():
        p = root / f"assets/held/{wid}.png"
        if not p.exists():
            missing.append(f"held/{wid}.png")
        else:
            held_ok += 1

    armor_layers = set()
    for aid, meta in eq.get("armor", {}).items():
        layer = meta.get("layer")
        if layer:
            armor_layers.add(layer)
            male = root / f"assets/characters/{layer}.png"
            fem = root / f"assets/characters/{layer.replace('/', '_f/')}.png"
            if not male.exists():
                missing.append(f"characters/{layer}.png")
            if not fem.exists():
                missing.append(f"characters/{layer.replace('/', '_f/')}.png")
            male_2m = root / f"assets/characters/{layer}_2m.png"
            if male.exists() and not male_2m.exists():
                warnings.append(f"missing 2H grip sheet: characters/{layer}_2m.png")
        head = meta.get("head")
        if head:
            for sp_head in ("human", "human_f", "isok", "isok_f"):
                hp = root / f"assets/characters/head/{sp_head}_{head}.png"
                if not hp.exists():
                    missing.append(f"characters/head/{sp_head}_{head}.png")

    ear_sheets = 0
    for sp_id, meta in actors.get("species", {}).items():
        ears = meta.get("ears")
        if ears:
            skin_indices = sorted({int(str(row[0])[-1]) for row in looks["skin"].get(sp_id, []) if str(row[0])})
            for idx in skin_indices:
                ep = root / f"assets/characters/head/{ears}{idx}.png"
                if not ep.exists():
                    missing.append(f"characters/head/{ears}{idx}.png")
                else:
                    ear_sheets += 1

    weapon_count = len(eq.get("weapons", {}))
    weapons_with_held = sum(1 for w in eq.get("weapons", {}).values() if w.get("hidden") or w.get("sprite") in held)

    return {
        "weapons_total": weapon_count,
        "weapons_modular_ok": weapons_with_held,
        "held_sprites_ok": held_ok,
        "armor_layers_checked": len(armor_layers),
        "ear_variant_sheets_ok": ear_sheets,
        "closed_helmets": profile.get("closed_helmets", []),
        "missing": missing,
        "warnings": warnings,
    }


def compose_character_frame(
    root: Path,
    body_id: str,
    layer_names: list[str],
    head_names: list[str],
    anim: str = "idle",
    frame: int = 0,
    dir_idx: int = 0,
) -> tuple[int, int, bytearray]:
    """Composite a single 80x80 character frame from independent body/armor/head layers."""
    rig = json.loads((root / "data/rig.json").read_text(encoding="utf-8"))
    spec = rig["chars"][body_id]
    while isinstance(spec, str):
        spec = rig["chars"][spec]
    cell = int(spec["cell"])
    col = int(spec["anims"][anim][0]) + frame
    canvas = png_io.make_canvas(cell, cell)

    for rel in layer_names:
        p = root / f"assets/characters/{rel}.png"
        if not p.exists():
            continue
        w, h, rgba = png_io.read_png(p)
        sub = png_io.crop(w, h, rgba, col * cell, dir_idx * cell, cell, cell)
        png_io.composite(cell, cell, canvas, cell, cell, sub)

    if head_names and "head" in spec:
        hx, hy, _rot, hframe = spec["head"][dir_idx][col]
        fx, fy = int(spec["fx"]), int(spec["fy"])
        for hname in head_names:
            hp = root / f"assets/characters/head/{hname}.png"
            if not hp.exists():
                continue
            hw, hh, hrgba = png_io.read_png(hp)
            hs = hh
            hsub = png_io.crop(hw, hh, hrgba, int(hframe) * hs, 0, hs, hs)
            dx = int(round(fx + hx - hs / 2.0))
            dy = int(round(fy + hy - hs / 2.0))
            png_io.composite(cell, cell, canvas, hs, hs, hsub, dx, dy)

    return cell, cell, canvas
