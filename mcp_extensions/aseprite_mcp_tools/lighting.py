"""Dynamic 2.5D pixel-art relighting, rim-highlight, cast-shadow, and battle diorama tools.

Pure-Pillow engine enforcing crisp pixel art: strict binary alpha (0/255) on sprites,
fixed screen-space Bayer 4x4 ordered dithering, and optional palette quantization.
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from .. import mcp
from ..core.storage import staged
from .anatomy import _create_layered_aseprite
from .reference import rgb

_BAYER_4X4 = (
    (0 / 16 - 0.47, 8 / 16 - 0.47, 2 / 16 - 0.47, 10 / 16 - 0.47),
    (12 / 16 - 0.47, 4 / 16 - 0.47, 14 / 16 - 0.47, 6 / 16 - 0.47),
    (3 / 16 - 0.47, 11 / 16 - 0.47, 1 / 16 - 0.47, 9 / 16 - 0.47),
    (15 / 16 - 0.47, 7 / 16 - 0.47, 13 / 16 - 0.47, 5 / 16 - 0.47),
)


def _clamp_u8(v: float) -> int:
    if v <= 0.0:
        return 0
    if v >= 255.0:
        return 255
    return int(v + 0.5)


def _bayer_quantize(img: Image.Image, colors: int, dither: str, strength: float = 10.0) -> Image.Image:
    rgba = img.convert("RGBA")
    alpha = rgba.getchannel("A")
    rgb_im = rgba.convert("RGB")
    if dither == "bayer" and strength > 0.0:
        w, h = rgb_im.size
        src = rgb_im.tobytes()
        out = bytearray(len(src))
        for y in range(h):
            brow = _BAYER_4X4[y & 3]
            row_off = y * w * 3
            for x in range(w):
                bias = brow[x & 3] * strength
                idx = row_off + x * 3
                out[idx] = _clamp_u8(src[idx] + bias)
                out[idx + 1] = _clamp_u8(src[idx + 1] + bias)
                out[idx + 2] = _clamp_u8(src[idx + 2] + bias)
        rgb_im = Image.frombytes("RGB", (w, h), bytes(out))
    q = rgb_im.quantize(colors=max(2, min(256, int(colors))), method=Image.Quantize.MEDIANCUT, kmeans=2, dither=Image.Dither.NONE)
    res = q.convert("RGBA")
    # Preserve strictly binary alpha from source mask.
    bin_a = alpha.point(lambda a: 255 if a >= 128 else 0)
    res.putalpha(bin_a)
    return res


def _build_cast_shadow(src: Image.Image, dx: int, dy: int, squash: float, color_hex: str) -> Image.Image:
    rgba = src.convert("RGBA")
    w, h = rgba.size
    a_chan = rgba.getchannel("A")
    bbox = a_chan.getbbox()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if bbox is None:
        return out
    cr, cg, cb = rgb(color_hex)
    crop = a_chan.crop(bbox)
    sh_h = max(2, int(round(crop.height * max(0.15, min(0.9, squash)))))
    sh_w = crop.width
    resized = crop.resize((sh_w, sh_h), Image.Resampling.NEAREST)
    sh_img = Image.new("RGBA", (sh_w, sh_h), (0, 0, 0, 0))
    rp = resized.load()
    sp = sh_img.load()
    for y in range(sh_h):
        for x in range(sh_w):
            if rp[x, y] >= 128:
                sp[x, y] = (cr, cg, cb, 255)
    # Anchor shadow to the sprite's foot baseline (bbox[3]).
    px0 = bbox[0] + dx
    py0 = bbox[3] - int(sh_h * 0.55) + dy
    out.alpha_composite(sh_img, (px0, py0))
    return out


def _relight_rgba(
    src: Image.Image,
    lights: list[dict],
    ambient_hex: str,
    rim_strength: float,
) -> tuple[Image.Image, Image.Image]:
    """Return (lit_rgba, rim_only_rgba) with strict binary alpha (0/255)."""
    rgba = src.convert("RGBA")
    w, h = rgba.size
    ar, ag, ab = [c / 255.0 for c in rgb(ambient_hex)]
    # Ambient floor ensures shadowed sides keep deep moody color instead of crushing to pure black.
    amb_r, amb_g, amb_b = max(0.14, ar), max(0.14, ag), max(0.18, ab)

    parsed = []
    for lt in lights or []:
        lr, lg, lb = [c / 255.0 for c in rgb(str(lt.get("color", "#ffb458")))]
        parsed.append((
            float(lt.get("x", w * 0.25)),
            float(lt.get("y", h * 0.25)),
            max(4.0, float(lt.get("radius", max(w, h) * 0.9))),
            float(lt.get("intensity", 1.25)),
            lr, lg, lb,
        ))

    px = rgba.load()
    lit = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lp = lit.load()
    rp = rim.load()

    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                continue
            # Outward silhouette check for directional rim lighting.
            is_edge = False
            nx = ny = 0.0
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + ox, y + oy
                if xx < 0 or yy < 0 or xx >= w or yy >= h or px[xx, yy][3] < 128:
                    is_edge = True
                    nx += ox
                    ny += oy
            nlen = math.hypot(nx, ny)
            if nlen > 0.0:
                nx /= nlen
                ny /= nlen

            acc_r, acc_g, acc_b = amb_r, amb_g, amb_b
            rim_r = rim_g = rim_b = 0.0
            for lx, ly, rad, inten, lr, lg, lb in parsed:
                dx = lx - x
                dy = ly - y
                dist = math.hypot(dx, dy)
                if dist >= rad:
                    continue
                att = (1.0 - dist / rad)
                fall = att * att * inten
                acc_r += lr * fall
                acc_g += lg * fall
                acc_b += lb * fall
                if is_edge and rim_strength > 0.0 and dist > 0.5:
                    dot = (dx / dist) * nx + (dy / dist) * ny
                    if dot > 0.15:
                        rk = dot * min(1.0, fall * 1.4) * rim_strength
                        rim_r += lr * rk * 255.0
                        rim_g += lg * rk * 255.0
                        rim_b += lb * rk * 255.0

            nr = _clamp_u8(r * min(1.65, acc_r) + rim_r * 0.45)
            ng = _clamp_u8(g * min(1.65, acc_g) + rim_g * 0.45)
            nb = _clamp_u8(b * min(1.65, acc_b) + rim_b * 0.45)
            lp[x, y] = (nr, ng, nb, 255)
            if rim_r + rim_g + rim_b > 28.0:
                rp[x, y] = (_clamp_u8(rim_r + 60), _clamp_u8(rim_g + 60), _clamp_u8(rim_b + 60), 255)

    return lit, rim


@mcp.tool()
async def apply_pixel_lighting(
    input_png: str,
    output_filename: str,
    lights: list[dict],
    ambient: str = "#262f4a",
    rim_strength: float = 0.55,
    cast_shadow: dict | None = None,
    dither: str = "bayer",
    colors: int = 40,
    overwrite: bool = False,
) -> str:
    """Relight a pixel-art sprite or scene with colored point lights, directional rim highlights, and cast shadow.

    Preserves strict binary alpha (0/255). Each light dict supports: x, y, color (#hex), radius, intensity.
    cast_shadow dict supports: dx, dy, squash (0.15..0.9), color (#hex).
    """
    src_p = Path(input_png)
    if not src_p.is_file():
        return json.dumps({"ok": False, "error": f"input_png not found: {input_png}"})
    src = Image.open(src_p).convert("RGBA")
    lit, rim = _relight_rgba(src, lights, ambient, float(rim_strength))
    shadow = Image.new("RGBA", src.size, (0, 0, 0, 0))
    if cast_shadow:
        shadow = _build_cast_shadow(
            src,
            int(cast_shadow.get("dx", 4)),
            int(cast_shadow.get("dy", 2)),
            float(cast_shadow.get("squash", 0.35)),
            str(cast_shadow.get("color", "#0c0e18")),
        )
    comp = Image.alpha_composite(shadow, lit)
    if dither and dither.lower() != "none" and colors > 0:
        comp = _bayer_quantize(comp, colors=colors, dither=dither.lower(), strength=9.0)

    out = Path(output_filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            ps, pl, pr = tdir / "shadow.png", tdir / "lit.png", tdir / "rim.png"
            shadow.save(ps)
            lit.save(pl)
            rim.save(pr)
            _create_layered_aseprite(
                str(out),
                [("shadow_pass", [ps], 255), ("lit_composite", [pl], 255), ("rim_pass", [pr], 255)],
                src.width,
                src.height,
                1,
                [("lit", 1, 1)],
                None,
                overwrite,
            )
    else:
        with staged(out, overwrite) as tmp_out:
            comp.save(tmp_out, "PNG")

    return json.dumps({
        "ok": True,
        "output": str(out),
        "size": [src.width, src.height],
        "lights": len(lights),
        "has_shadow": cast_shadow is not None,
    })


@mcp.tool()
async def compose_battle_diorama(
    output_filename: str,
    sprites: list[dict],
    width: int = 320,
    height: int = 180,
    lights: list[dict] | None = None,
    ambient: str = "#22293e",
    letterbox_px: int = 16,
    overwrite: bool = False,
) -> str:
    """Compose multiple pixel-art sprites into a lit battle diorama with stone floor, shadows, rim lighting, and letterbox.

    Each sprite dict supports: path, x, y (bottom-center anchor), flip_x (bool), scale (int).
    """
    bg = Image.new("RGBA", (width, height), (14, 18, 30, 255))
    bd = ImageDraw.Draw(bg)
    horizon = int(height * 0.56)
    bd.rectangle([0, horizon, width - 1, height - 1], fill=(34, 38, 52, 255))
    # Perspective cobblestone bands
    for row in range(horizon, height, 12):
        bd.line([(0, row), (width - 1, row)], fill=(24, 28, 40, 255))
        off = ((row // 12) % 2) * 14
        for col in range(-off, width, 28):
            bd.line([(col, row), (col, min(height - 1, row + 12))], fill=(26, 30, 44, 255))

    # Relight background with colored point lights and Bayer 4x4 dither.
    bg_lit, _ = _relight_rgba(bg, lights or [], ambient, rim_strength=0.0)
    bg_lit = _bayer_quantize(bg_lit, colors=28, dither="bayer", strength=8.0)

    shadows_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    actors_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    rim_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadows_layer)

    for sp in sprites:
        p = Path(str(sp["path"]))
        if not p.is_file():
            continue
        im = Image.open(p).convert("RGBA")
        sc = max(1, int(sp.get("scale", 1)))
        if sc != 1:
            im = im.resize((im.width * sc, im.height * sc), Image.Resampling.NEAREST)
        if sp.get("flip_x"):
            im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        ax = int(sp.get("x", width // 2))
        ay = int(sp.get("y", height - letterbox_px - 18))
        # Grounded crisp shadow ellipse
        sd.ellipse([ax - max(8, im.width // 3), ay - 3, ax + max(8, im.width // 3), ay + 4], fill=(10, 12, 20, 255))
        # Localize lights relative to the sprite crop for accurate silhouette rim highlights.
        ox, oy = ax - im.width // 2, ay - im.height
        local_lights = [
            {**lt, "x": float(lt.get("x", 0)) - ox, "y": float(lt.get("y", 0)) - oy}
            for lt in (lights or [])
        ]
        lit_sp, rim_sp = _relight_rgba(im, local_lights, ambient_hex="#485068", rim_strength=0.70)
        actors_layer.alpha_composite(lit_sp, (ox, oy))
        rim_layer.alpha_composite(rim_sp, (ox, oy))

    comp = Image.alpha_composite(bg_lit, shadows_layer)
    comp = Image.alpha_composite(comp, actors_layer)
    if letterbox_px > 0:
        cd = ImageDraw.Draw(comp)
        cd.rectangle([0, 0, width - 1, letterbox_px - 1], fill=(0, 0, 0, 255))
        cd.rectangle([0, height - letterbox_px, width - 1, height - 1], fill=(0, 0, 0, 255))

    out = Path(output_filename)
    if out.suffix.lower() in (".ase", ".aseprite"):
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            pb, ps, pa, pr = tdir / "bg.png", tdir / "sh.png", tdir / "ac.png", tdir / "rm.png"
            bg_lit.save(pb)
            shadows_layer.save(ps)
            actors_layer.save(pa)
            rim_layer.save(pr)
            _create_layered_aseprite(
                str(out),
                [("arena_bg", [pb], 255), ("cast_shadows", [ps], 255), ("actors", [pa], 255), ("light_rim", [pr], 255)],
                width,
                height,
                1,
                [("diorama", 1, 1)],
                None,
                overwrite,
            )
    else:
        with staged(out, overwrite) as tmp_out:
            comp.save(tmp_out, "PNG")

    return json.dumps({
        "ok": True,
        "output": str(out),
        "size": [width, height],
        "sprites_placed": len(sprites),
        "lights": len(lights or []),
    })
