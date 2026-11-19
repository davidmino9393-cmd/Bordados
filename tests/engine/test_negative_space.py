from array import array
from types import SimpleNamespace
import unittest

from PIL import Image, ImageDraw

from vectorize.segmentation import BACKGROUND
from vectorize.thin_features import measure_negative_space


def medir(image, escala=.05, offset=(0, 0)):
    labels = array('H', (0 if pixel else BACKGROUND for pixel in image.tobytes()))
    segmented = SimpleNamespace(labels=labels, width=image.width, height=image.height, palette={0: '#14285a'})
    objects = [SimpleNamespace(object_id='objeto', work_color='#14285a')]
    return measure_negative_space(segmented, objects, escala, offset_mm=offset)


class NegativeSpaceTests(unittest.TestCase):
    def test_franjas_encerradas_y_umbral_provisional(self):
        image = Image.new('L', (110, 75), 255)
        draw = ImageDraw.Draw(image)
        for x, width in ((8, 6), (28, 14), (60, 24)):
            draw.rectangle((x, 5, x + width - 1, 69), fill=0)
        result = medir(image)['objects']['objeto']
        # 0,7 mm equivale a 14 px: cabe el elemento de 14 px y no se elimina.
        self.assertEqual(result['gap_count'], 1)
        self.assertEqual(result['gaps'][0]['bounds_mm'], [0.4, 0.25, 0.7, 3.5])
        self.assertEqual(result['gaps'][0]['pixels'], 390)

    def test_ventana_encerrada_y_exterior(self):
        image = Image.new('L', (60, 60), 0)
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 10, 49, 49), fill=255)
        draw.rectangle((20, 20, 25, 39), fill=0)
        result = medir(image, offset=(1, 2))['objects']['objeto']
        self.assertEqual(result['gap_count'], 1)
        self.assertEqual(result['gaps'][0]['bounds_mm'], [2.0, 3.0, 2.3, 4.0])
        self.assertEqual(result['narrow_area_mm2'], .3)

    def test_macizo_y_no_medible(self):
        image = Image.new('L', (30, 30), 255)
        result = medir(image)['objects']['objeto']
        self.assertEqual((result['gap_count'], result['narrow_count'], result['gaps']), (0, 0, []))
        self.assertFalse(medir(image, 1)['measurable'])

    def test_evidencia_en_pipeline_y_centrado(self):
        from test_vectorize import asset, png, result_for, settings
        image = Image.new('RGB', (60, 40), 'white')
        draw = ImageDraw.Draw(image)
        draw.rectangle((5, 5, 54, 34), fill=(20, 40, 90))
        draw.rectangle((20, 10, 25, 29), fill='white')
        data = png(image)
        result = result_for(data, source=asset(data), configuration=settings(3, 3, 1))
        evidence = result.evidence['negative_space']
        gap = next(iter(evidence['objects'].values()))['gaps'][0]
        self.assertEqual(gap['bounds_mm'], [1.0, 1.0, 1.3, 2.0])
        self.assertFalse(evidence['min_gap_mm_is_calibrated'])

    def test_limite_cincuenta(self):
        image = Image.new('L', (120, 120), 255)
        draw = ImageDraw.Draw(image)
        for y in range(5, 105, 10):
            for x in range(5, 105, 10):
                draw.rectangle((x, y, x + 2, y + 2), fill=0)
        result = medir(image)['objects']['objeto']
        self.assertEqual((result['gap_count'], result['narrow_count'], len(result['gaps'])), (100, 100, 50))
        self.assertTrue(result['gaps_truncated'])
        self.assertEqual(result['narrow_area_mm2'], 2.25)


if __name__ == '__main__':
    unittest.main()
