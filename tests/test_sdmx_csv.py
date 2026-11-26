"""TÜİK SDMX CSV exports: BOM, ';', decimal comma, NUTS-3 codes with Turkish labels."""

import tempfile
import unittest
from pathlib import Path

from pipeline.core import sdmx_csv


class SdmxCsvTest(unittest.TestCase):
    def test_number(self):
        self.assertEqual(sdmx_csv.number("2595165873,08113"), 2595165873.08113)
        self.assertEqual(sdmx_csv.number("86092168"), 86092168.0)
        self.assertEqual(sdmx_csv.number("-6279"), -6279.0)
        self.assertIsNone(sdmx_csv.number(""))
        self.assertIsNone(sdmx_csv.number("  "))

    def test_read_strips_the_bom(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.csv"
            p.write_bytes("﻿REF_AREA;Coğrafi Kapsam;Gözlem Değeri\nTR100;İstanbul;15754053\n".encode("utf-8"))
            rows = sdmx_csv.read(p)
        self.assertEqual(rows, [{"REF_AREA": "TR100", "Coğrafi Kapsam": "İstanbul", "Gözlem Değeri": "15754053"}])

    def test_plate_of(self):
        self.assertEqual(sdmx_csv.plate_of("TR100", "İstanbul"), "34")
        self.assertEqual(sdmx_csv.plate_of("TR631", "Kahramanmaraş"), "46")
        self.assertIsNone(sdmx_csv.plate_of("TR", "Türkiye"))
        self.assertIsNone(sdmx_csv.plate_of("_T", "Toplam"))


if __name__ == "__main__":
    unittest.main()
