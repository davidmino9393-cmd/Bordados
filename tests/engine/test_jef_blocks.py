import re
import tempfile
import unittest
from pathlib import Path

import pyembroidery as pe

from jef_audit import audit


class TestJefBlocks(unittest.TestCase):
    def auditar(self, directorio, cambio=0, desplazamiento=0):
        patron = pe.EmbPattern()
        patron.add_thread("red")
        patron.add_thread("blue")
        d = desplazamiento
        patron.stitches = [[d, d, pe.JUMP], [10 + d, d, pe.STITCH],
                           [20 + d, d, pe.STITCH], [20 + d, d, pe.COLOR_CHANGE],
                           [30 + d, d, pe.STITCH], [40 + d, 10 + d + cambio, pe.STITCH],
                           [40 + d, 10 + d + cambio, pe.END]]
        pe.write_jef(patron, str(Path(directorio) / "output.jef"))
        return audit(directorio)

    def test_huellas_por_bloque(self):
        with tempfile.TemporaryDirectory() as directorio:
            original = self.auditar(directorio)
            bloques = original["color_blocks"]
            self.assertEqual(len(bloques), 2)
            for bloque in bloques:
                self.assertGreater(bloque["stitches"], 0)
                self.assertRegex(bloque["sha256"], re.compile(r"^[0-9a-f]{64}$"))
            repetido = audit(directorio)
            self.assertEqual(bloques, repetido["color_blocks"])
            self.assertEqual(original["normalized_commands_sha256"], repetido["normalized_commands_sha256"])
            modificado = self.auditar(directorio, cambio=5)["color_blocks"]
            self.assertEqual(bloques[0]["sha256"], modificado[0]["sha256"])
            self.assertNotEqual(bloques[1]["sha256"], modificado[1]["sha256"])
            corrido = self.auditar(directorio, desplazamiento=20)["color_blocks"]
            self.assertNotEqual(bloques[1]["sha256"], corrido[1]["sha256"])


if __name__ == "__main__":
    unittest.main()
