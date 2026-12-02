"""Relleno con borde (estilo calcomanía, Floricienta): el color va en tatami por debajo y el contorno en un zigzag parejo."""
import unittest
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

from test_vectorize import png, result_for, settings
from test_vectorize_inkstitch import INKSTITCH, SVG
from vectorize import outline_fill
from vectorize.inkstitch import to_reference_inkstitch_svg

YELLOW, BLACK = (245, 223, 0), (0, 0, 0)


def sticker(outline_px=18, enclosed=True):
    """300 x 200 px a 0,05 mm/px: un círculo amarillo; con contorno negro alrededor o con una mancha negra al costado."""
    image = Image.new("RGB", (300, 200), "white")
    draw = ImageDraw.Draw(image)
    if enclosed:
        draw.ellipse((60, 20, 220, 180), fill=BLACK)  # círculos concéntricos: el anillo mide lo mismo en todo el contorno
        draw.ellipse((60 + outline_px, 20 + outline_px, 220 - outline_px, 180 - outline_px), fill=YELLOW)
    else:
        draw.ellipse((40, 40, 200, 160), fill=YELLOW)
        draw.rectangle((215, 60, 280, 140), fill=BLACK)
    return result_for(png(image), configuration=settings(15, 10, 3))


def roles(result, color):
    obj = next(o for o in result.document.objects if o.work_color.lower() == color)
    return [r.get("geometry_role") for r in obj.reference_rings if not r["omitted"]], obj


class OutlineFillTests(unittest.TestCase):
    def test_an_outlined_piece_is_a_fill_under_a_constant_zigzag_border(self):
        result = sticker()
        colours = {o.work_color.lower() for o in result.document.objects}
        dark = min(colours, key=outline_fill.luminance)
        light = max(colours - {dark}, key=outline_fill.luminance)
        fills, _ = roles(result, light)
        self.assertEqual(fills, [outline_fill.FILL_ROLE])
        borders, black = roles(result, dark)
        self.assertTrue(borders and set(borders) == {outline_fill.BORDER_ROLE})
        self.assertTrue(any(r["omitted"] == outline_fill.COVERED for r in black.reference_rings))
        self.assertEqual(result.document.objects[-1].work_color.lower(), dark)  # el borde se cose después del relleno
        root = ET.fromstring(to_reference_inkstitch_svg(result))
        zigzag = [p for p in root.iter(f"{SVG}path") if p.get(INKSTITCH + "stroke_method") == "zigzag_stitch"]
        self.assertTrue(zigzag)
        width = float(zigzag[0].get("style").split("stroke-width:")[1].split(";")[0])
        scale = abs(result.document.coordinates.source_px_to_mm[0])
        self.assertAlmostEqual(width, 18 * scale, delta=3 * scale)  # el trazo mide 18 px de la imagen

    def test_a_dark_shape_beside_a_colour_is_not_taken_for_its_outline(self):
        result = sticker(enclosed=False)
        for obj in result.document.objects:
            self.assertFalse({outline_fill.FILL_ROLE, outline_fill.BORDER_ROLE} &
                             {r.get("geometry_role") for r in obj.reference_rings if not r["omitted"]}, obj.work_color)



class UnderlapTests(unittest.TestCase):
    """El Fortín: donde la mitad de color de una letra toca la mitad gris quedaba una línea de puntos sin hilo."""

    def test_a_fill_goes_under_the_colour_sewn_after_it_and_never_onto_the_fabric(self):
        from vectorize import reference_geometry as rg
        image = Image.new("RGB", (400, 200), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((40, 40, 199, 159), fill=(220, 30, 30))
        draw.rectangle((200, 40, 359, 159), fill=(40, 60, 200))
        result = result_for(png(image), configuration=settings(20, 10, 2))
        first, second = result.document.objects
        grown = [r for r in first.reference_rings if not r["omitted"] and r.get("underlap_mm")]
        self.assertTrue(grown, [r.get("technique") for r in first.reference_rings])
        xs_of = lambda path: [x for _, outer, _ in rg._components(path) for x, _ in outer]
        ys_of = lambda path: [y for _, outer, _ in rg._components(path) for _, y in outer]
        xs, ys = xs_of(grown[0]["fill_path_mm"]), ys_of(grown[0]["fill_path_mm"])
        own_x, own_y = xs_of(first.path_data_mm), ys_of(first.path_data_mm)
        tolerance = 2 * abs(result.document.coordinates.source_px_to_mm[0])
        if min(own_x) < min(xs_of(second.path_data_mm)):   # el primero es el de la izquierda: crece hacia la derecha
            inward, outward = max(xs) - max(own_x), min(own_x) - min(xs)
        else:                                               # el primero es el de la derecha: crece hacia la izquierda
            inward, outward = min(own_x) - min(xs), max(xs) - max(own_x)
        self.assertGreater(inward, rg.UNDERLAP_MM / 2)      # entra debajo del vecino
        self.assertLess(outward, tolerance)                 # no crece hacia la tela
        self.assertAlmostEqual(min(ys), min(own_y), delta=tolerance)
        self.assertAlmostEqual(max(ys), max(own_y), delta=tolerance)


class TinyThreadTests(unittest.TestCase):
    """Floricienta: un halo azul quedó con 10 puntadas (0,85 mm² cosidos) y ocupaba un cambio de hilo entero.

    El objeto mide más de 2 mm² (la regla vieja no lo toma): lo que queda chico es lo que se cose después de que el
    relleno con borde lo cubre. La regla mira lo cosido, no el área del objeto.
    """

    class Obj:
        def __init__(self, object_id, units):
            self.object_id, self.reference_rings = object_id, tuple(units)

        def model_copy(self, update):
            copy = TinyThreadTests.Obj(self.object_id, update.get("reference_rings", self.reference_rings))
            return copy

    def test_a_colour_that_barely_stitches_does_not_take_a_thread_change(self):
        from vectorize import reference_geometry as rg
        halo = self.Obj("halo", [{"technique": "running", "omitted": None, "length_mm": 2.0, "local_width_mm": .4},
                                 {"technique": "fill", "omitted": "covered_by_outline_border", "area_mm2": 40.0}])
        red = self.Obj("red", [{"technique": "fill", "omitted": None, "area_mm2": 60.0}])
        out = {o.object_id: o for o in rg._drop_tiny_threads([halo, red])}
        self.assertEqual([u["omitted"] for u in out["halo"].reference_rings], [rg.TINY_THREAD, "covered_by_outline_border"])
        self.assertEqual([u["omitted"] for u in out["red"].reference_rings], [None])

    def test_a_single_colour_design_is_never_dropped(self):
        from vectorize import reference_geometry as rg
        only = self.Obj("only", [{"technique": "running", "omitted": None, "length_mm": 1.0, "local_width_mm": .4}])
        self.assertEqual(rg._drop_tiny_threads([only])[0].reference_rings[0]["omitted"], None)


class SmoothingTests(unittest.TestCase):
    def test_a_pixel_staircase_is_smoothed_without_growing_or_crossing(self):
        """Floricienta (0,28 mm/px): el contorno calcado sale escalonado y la puntada copiaba el escalón."""
        import math
        stairs = [(0., 0.)] + [(i * .28 + d, i * .28 + e) for i in range(1, 10) for d, e in ((0, -.28), (0, 0))] + [(2.8, 2.8), (0., 2.8)]
        smooth = outline_fill.smooth(stairs)
        self.assertTrue(len(smooth) > len(stairs))
        area = lambda r: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))) / 2
        self.assertAlmostEqual(area(smooth), area(stairs), delta=.1 * area(stairs))
        turns = lambda r: sum(1 for a, b, c in zip(r, r[1:] + r[:1], r[2:] + r[:2])
                              if abs(math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0])) > math.radians(60))
        self.assertLess(turns(smooth), turns(stairs))  # menos quiebres bruscos


if __name__ == "__main__":
    unittest.main()
