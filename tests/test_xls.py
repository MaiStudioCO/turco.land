"""core.xls: a BIFF8 (.xls) reader, on the real UAB 2025 port-cargo file (public data, 51 KB)."""

import tempfile
import unittest
from pathlib import Path

from pipeline.core import xls

FIXTURE = Path(__file__).parent / "fixtures" / "uab_2025.xls"


class XlsTest(unittest.TestCase):
    def test_sheets(self):
        self.assertEqual(xls.sheets(FIXTURE), ["Liman Bşk."])

    def test_cells(self):
        rows = xls.rows(FIXTURE, "Liman Bşk.")
        first = next(r for r in rows if isinstance(r.get(1), str) and r[1].strip() == "Aliağa")
        self.assertEqual(round(first[19]), 88_699_276)
        names = {r[1].strip() for r in rows if isinstance(r.get(1), str)}
        self.assertTrue({"İskenderun", "Bandıma", "Karadeniz Ereğli", "Marmara Adası"} <= names)
        total = next(r for r in rows if isinstance(r.get(1), str) and r[1].startswith("Toplam"))
        self.assertEqual(round(total[19]), 553_265_898)

    def test_empty_cells_are_absent(self):
        rows = xls.rows(FIXTURE, "liman bşk.")
        self.assertTrue(any(r == {} for r in rows) or all(None not in r.values() for r in rows))
        self.assertTrue(all(None not in r.values() for r in rows))

    def test_not_an_ole_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.xls"
            p.write_text("a,b\n1,2\n")
            with self.assertRaises(ValueError):
                xls.sheets(p)




class RecordTest(unittest.TestCase):
    def test_formula_with_a_string_result_reads_the_following_string_record(self):
        import struct
        formula = struct.pack("<HHH", 2, 1, 0) + b"\x00\x00\x00\x00\x00\x00\xff\xff" + b"\x00" * 8
        text = "İstanbul"
        string = struct.pack("<HB", len(text), 1) + text.encode("utf-16le")
        number = struct.pack("<HHHd", 2, 2, 0, 4.5)
        cells = xls._sheet_cells([(xls.FORMULA, formula), (xls.STRING, string), (xls.NUMBER, number), (xls.EOF, b"")], [], "cp1254")
        self.assertEqual(cells, {(2, 1): "İstanbul", (2, 2): 4.5})

    def test_shared_formula_record_between_formula_and_string(self):
        import struct
        formula = struct.pack("<HHH", 3, 0, 0) + b"\x00\x00\x00\x00\x00\x00\xff\xff" + b"\x00" * 8
        string = struct.pack("<HB", 3, 0) + b"Van"
        cells = xls._sheet_cells([(xls.FORMULA, formula), (0x04BC, b"\x00" * 10), (xls.STRING, string), (xls.EOF, b"")], [], "cp1254")
        self.assertEqual(cells, {(3, 0): "Van"})  # SHRFMLA (0x04BC) may sit between a FORMULA and its STRING

    def test_sector_offsets_for_512_and_4096_byte_sectors(self):
        import struct
        for shift, want in ((9, [512, 1024, 1536]), (12, [4096, 8192, 12288])):
            header = bytearray(512)
            struct.pack_into("<H", header, 30, shift)
            offset = xls._sector_offset(bytes(header))
            self.assertEqual([offset(s) for s in range(3)], want, shift)

if __name__ == "__main__":
    unittest.main()
