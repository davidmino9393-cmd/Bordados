"""Una mezcla entre dos tintas (el antialias entre un amarillo y su contorno negro) no ocupa un lugar de hilo."""
from io import BytesIO
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
for part in ("services/api", "packages/contracts", "workers/embroidery"):
    sys.path.insert(0, str(ROOT / part))

from PIL import Image, ImageDraw

from embroidery_api.palette import clean_palette

BLACK, YELLOW, MIX, PINK = (0, 0, 0), (245, 223, 0), (122, 111, 0), (240, 100, 150)


def sticker():
    image = Image.new("RGB", (300, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((20, 20, 180, 180), fill=BLACK)
    draw.ellipse((27, 27, 173, 173), fill=MIX)       # franja de 1 px entre el negro y el amarillo
    draw.ellipse((28, 28, 172, 172), fill=YELLOW)
    draw.rectangle((220, 90, 234, 104), fill=PINK)   # 225 px: menos que la franja de mezcla
    output = BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


class InkBlendTests(unittest.TestCase):
    def test_the_blend_between_two_inks_does_not_take_the_thread_of_a_real_colour(self):
        result = clean_palette(sticker(), "image/png", 3)
        self.assertTrue(result.applied, result.report)
        self.assertEqual(set(result.inks), {"#000000", "#f5df00", "#f06496"})
        self.assertGreater(result.report["colours_merged_by_rule"]["ink_blend"], 0)


if __name__ == "__main__":
    unittest.main()
