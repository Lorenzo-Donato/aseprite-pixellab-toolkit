import json
import tempfile
import unittest
from pathlib import Path

from tools.art_toolkit import (
    anatomy_engine,
    animation_engine,
    aseprite_cli,
    equipment_engine,
    palette_engine,
    pixellab_analyzer,
    png_io,
    qa_engine,
)

ROOT = Path(__file__).resolve().parent.parent.parent
PROFILE = json.loads((Path(__file__).parent / "profiles/alikhann.json").read_text(encoding="utf-8"))


class ArtToolkitTests(unittest.TestCase):
    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_combat_frames(self) -> None:
        sheets = [(f"held/{name}_tensao", 48) for name in ("bow", "bow_short", "bow_long")]
        for stem, size in sheets + [("fx/impactos", 96)]:
            width, height, pixels = png_io.read_png(ROOT / f"assets/{stem}.png")
            self.assertEqual((width, height), (384, 192))
            self.assertTrue((ROOT / "art_src/aseprite" / (Path(stem).name + ".aseprite")).is_file())
            for top in range(0, height, size):
                for left in range(0, width, size):
                    points = {(x, y) for y in range(size) for x in range(size)
                              if pixels[4 * ((top + y) * width + left + x) + 3]}
                    self.assertTrue(points, (stem, left, top))
                    self.assertTrue(all(0 < x < size - 1 and 0 < y < size - 1 for x, y in points))
                    if size == 48:
                        self.assertIn((24, 24), points, "grip moved")
                        self.assertTrue(all(any((x + dx, y + dy) in points
                                                for dx, dy in ((0,1),(1,0),(-1,0),(0,-1)))
                                            for x, y in points), "isolated bow pixels")

    def test_png_roundtrip_and_ops(self) -> None:
        buf = png_io.make_canvas(8, 8, (0, 0, 0, 0))
        png_io.set_pixel(8, 8, buf, 2, 3, (120, 60, 40, 255))
        png_io.set_pixel(8, 8, buf, 5, 6, (200, 180, 160, 255))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test.png"
            png_io.write_png(p, 8, 8, buf)
            w, h, out = png_io.read_png(p)
            self.assertEqual((w, h), (8, 8))
            self.assertEqual(png_io.bbox_opaque(w, h, out), (2, 3, 5, 6))
            sw, sh, scaled = png_io.scale_nn(w, h, out, 2)
            self.assertEqual((sw, sh), (16, 16))
            self.assertEqual(png_io.bbox_opaque(sw, sh, scaled), (4, 6, 11, 13))

    def test_palette_findings_non_destructive(self) -> None:
        buf = png_io.make_canvas(10, 10, (0, 0, 0, 0))
        png_io.set_pixel(10, 10, buf, 1, 1, (50, 220, 220, 255))  # orphan + cyan
        png_io.set_pixel(10, 10, buf, 5, 5, (100, 100, 100, 128))  # orphan + half-alpha
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_prop.png"
            png_io.write_png(p, 10, 10, buf)
            res = palette_engine.inspect_sprite(p, PROFILE, is_object=True)
            self.assertEqual(res["orphan_pixels"], 2)
            self.assertEqual(res["half_alpha"], 1)
            self.assertEqual(res["cyan_px"], 1)
            self.assertTrue(any("half_alpha" in f for f in res["findings"]))
            self.assertTrue(any("orphan_pixels" in f for f in res["findings"]))
            self.assertTrue(any("cyan_outside_mana" in f for f in res["findings"]))

    def test_diff_sprites(self) -> None:
        a = png_io.make_canvas(4, 4, (10, 10, 10, 255))
        b = bytearray(a)
        png_io.set_pixel(4, 4, b, 0, 0, (255, 0, 0, 255))
        with tempfile.TemporaryDirectory() as td:
            pa, pb = Path(td) / "a.png", Path(td) / "b.png"
            png_io.write_png(pa, 4, 4, a)
            png_io.write_png(pb, 4, 4, b)
            d = qa_engine.diff_sprites(pa, pb)
            self.assertTrue(d["same_size"])
            self.assertEqual(d["changed_px"], 1)

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_live_project_audits(self) -> None:
        an = anatomy_engine.audit_anatomy(ROOT, PROFILE)
        self.assertGreaterEqual(an["bodies_audited"], 8)
        species = json.loads((ROOT / "data/actors.json").read_text(encoding="utf-8"))["species"]
        self.assertEqual(set(an["ancestries"]), set(species))

        eq = equipment_engine.audit_equipment(ROOT, PROFILE)
        self.assertEqual(eq["missing"], [])
        self.assertGreater(eq["weapons_total"], 30)

        am = animation_engine.audit_animations(ROOT)
        self.assertGreaterEqual(am["bodies_checked"], 8)

        pl = pixellab_analyzer.analyze_manifest(ROOT)
        self.assertGreaterEqual(pl["total_entries"], 1000)

        inv = aseprite_cli.inventory_sources(ROOT)
        self.assertGreater(inv["total_aseprite_files"], 50)
        self.assertIn("weapon", inv["templates"])

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_archery_qa(self) -> None:
        from tools.art_toolkit.cli import archery_qa
        qa = archery_qa(ROOT)
        self.assertEqual(qa["species_covered"], qa["species_total"])
        self.assertGreaterEqual(qa["species_total"], 8)
        self.assertEqual(qa["missing"], [])
        self.assertEqual(qa["warnings"], [])
        self.assertEqual((qa["socket_dirs"], qa["socket_frames"]), (8, 12))

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_isok_helm(self) -> None:
        from tools.art_toolkit.isok_helm import build_isok_helm
        rep = build_isok_helm(ROOT)
        self.assertEqual(rep["size"], [448, 56])
        self.assertEqual(rep["lone_pixels"], 0)
        for name in ("isok_helm_iron.png", "isok_f_helm_iron.png"):
            p = ROOT / "assets/characters/head" / name
            w, h, rgba = png_io.read_png(p)
            self.assertEqual((w, h), (448, 56))
            half = sum(1 for i in range(3, len(rgba), 4) if 0 < rgba[i] < 255)
            self.assertEqual(half, 0)
        self.assertTrue((ROOT / "art_src/aseprite/isok_helm_iron.aseprite").is_file())

    def test_aseprite_template_roundtrip(self) -> None:
        exe = aseprite_cli.find_aseprite()
        if not exe:
            self.skipTest("Aseprite CLI not installed")
        with tempfile.TemporaryDirectory() as td:
            ase = Path(td) / "test_weapon.aseprite"
            png = Path(td) / "test_weapon.png"
            c = aseprite_cli.create_template(ase, kind="weapon", exe=exe)
            self.assertTrue(c["ok"], c)
            self.assertTrue(ase.exists())
            ins = aseprite_cli.inspect_file(ase, exe=exe)
            self.assertTrue(ins["ok"], ins)
            self.assertEqual((ins["data"]["width"], ins["data"]["height"]), (48, 24))
            self.assertEqual([l["name"] for l in ins["data"]["layers"]], ["handle", "blade", "highlight"])
            exp = aseprite_cli.export_spritesheet(ase, png, exe=exe)
            self.assertTrue(exp["ok"], exp)
            self.assertTrue(png.exists())

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_companion_outfits(self) -> None:
        for name in ("skarg_coat", "juboganja_tunic"):
            p = ROOT / f"assets/characters/human/{name}.png"
            self.assertTrue(p.is_file(), f"missing {p}")
            w, h, rgba = png_io.read_png(p)
            self.assertEqual((w, h), (8800, 640))
            half_alpha = sum(1 for i in range(3, len(rgba), 4) if 0 < rgba[i] < 255)
            self.assertEqual(half_alpha, 0, f"{name} has semi-transparent pixels")
            self.assertTrue((ROOT / f"assets/characters/human/{name}_2m.png").is_file(), f"missing {name}_2m.png")
            self.assertTrue((ROOT / f"art_src/aseprite/{name}.aseprite").is_file(), f"missing {name}.aseprite")


if __name__ == "__main__":
    unittest.main()
