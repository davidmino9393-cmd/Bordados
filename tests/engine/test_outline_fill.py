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


if __name__ == "__main__":
    unittest.main()
