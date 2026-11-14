"""A compact shape wider than the satin limit is ONE fill; strokes and corridors keep their columns."""
import json
import math
import unittest

from PIL import Image, ImageDraw

from test_vectorize import FIXTURES, png, result_for, settings


def units(value, colour=None):
    objects = [o for o in value.document.objects if colour is None or o.work_color == colour]
    return [r for o in objects for r in o.reference_rings if not r["omitted"]]


def draw(width_mm, height_mm, painter):
    """Image at 0.05 mm per pixel with one dark shape; `painter` receives the ImageDraw."""
    image = Image.new("RGBA", (round(width_mm / .05), round(height_mm / .05)))
    painter(ImageDraw.Draw(image))
    return result_for(png(image), configuration=settings(width_mm, height_mm, 1))


def star(draw_, cx, cy, outer, inner):
    draw_.polygon([(cx + (outer if i % 2 == 0 else inner) * math.sin(i * math.pi / 5),
                    cy - (outer if i % 2 == 0 else inner) * math.cos(i * math.pi / 5)) for i in range(10)],
                  fill=(20, 40, 90))


class CompactFillTests(unittest.TestCase):
    def test_escudo_fixture_star_is_one_fill_unit(self):
        # Measured before the change: the yellow star was 11 units (1 fill + 5 satin + 5 running tips).
        manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
        case = next(c for c in manifest["images"] if c["id"] == "logo-escudo-01")
        target = case["target_size_mm"]
        value = result_for((FIXTURES / case["file"]).read_bytes(), configuration=settings(
            target["width_mm"], target["height_mm"], case["expected_colors"]))
        star_units = units(value, "#fac828")
        self.assertEqual([(u["technique"], u["geometry_role"]) for u in star_units],
                         [("fill", "compact_single_fill")])

    def test_synthetic_five_point_star_is_one_fill_unit(self):
        value = draw(24, 24, lambda d: star(d, 240, 250, 215, 85))
        found = units(value)
        self.assertEqual([(u["technique"], u["geometry_role"]) for u in found], [("fill", "compact_single_fill")])
        self.assertIsNone(found[0]["satin_limitation"])

    def test_compact_wide_shapes_stay_a_single_fill(self):
        for name, painter in (
                ("rectangle", lambda d: d.rectangle((40, 40, 359, 319), fill=(20, 40, 90))),
                ("disc", lambda d: d.ellipse((20, 20, 379, 379), fill=(20, 40, 90)))):
            with self.subTest(shape=name):
                found = units(draw(20, 20, painter))
                self.assertEqual([u["technique"] for u in found], ["fill"])

    def test_compact_shape_keeps_its_hole(self):
        def ring(d):
            d.ellipse((20, 20, 379, 379), fill=(20, 40, 90))
            d.ellipse((120, 120, 279, 279), fill=(0, 0, 0, 0))
        found = units(draw(20, 20, ring))
        self.assertEqual([u["technique"] for u in found], ["fill"])
        self.assertGreaterEqual(found[0]["fill_path_mm"].count("M"), 2)  # outer + hole

    def test_a_narrow_constant_stroke_is_still_satin(self):
        # Complements test_reference_techniques.test_thresholds_distinguish_running_satin_and_wide_fill (<= 4 mm).
        for name, painter in (
                ("bar", lambda d: d.rectangle((20, 40, 379, 99), fill=(20, 40, 90))),  # 3 mm x 18 mm
                ("L letter", lambda d: (d.rectangle((20, 20, 79, 339), fill=(20, 40, 90)),
                                        d.rectangle((20, 280, 299, 339), fill=(20, 40, 90))))):
            with self.subTest(stroke=name):
                found = units(draw(20, 20, painter))
                self.assertTrue(found)
                self.assertEqual({u["technique"] for u in found}, {"satin"})
                self.assertNotIn("compact_single_fill", {u["geometry_role"] for u in found})

    def test_a_wide_body_with_a_long_stem_is_not_collapsed(self):
        # Leaf-with-stem: the 3 mm x 15 mm stem is a corridor, so local columns still apply.
        def leaf(d):
            d.ellipse((60, 20, 339, 240), fill=(20, 40, 90))
            d.rectangle((190, 230, 249, 529), fill=(20, 40, 90))  # 3 mm wide, 15 mm long
        found = units(draw(20, 28, leaf))
        self.assertIn("satin", {u["technique"] for u in found})
        self.assertNotIn("compact_single_fill", {u["geometry_role"] for u in found})


if __name__ == "__main__":
    unittest.main()
