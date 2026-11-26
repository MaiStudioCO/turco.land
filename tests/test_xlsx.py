"""core.xlsx: a minimal reader for .xlsx sheets (zipfile + ElementTree), on a workbook written in the test."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from pipeline.core import xlsx

M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def col_letter(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def make_xlsx(path: Path, sheets: dict[str, list[list]]) -> None:
    """Write a workbook: each sheet is rows of cells (str → shared string, number → numeric, None → no cell)."""
    strings: list[str] = []

    def sid(s):
        if s not in strings:
            strings.append(s)
        return strings.index(s)

    sheet_xml = []
    for rows in sheets.values():
        out = []
        for r, row in enumerate(rows, 1):
            cells = []
            for c, v in enumerate(row, 1):
                ref = f"{col_letter(c)}{r}"
                if v is None:
                    continue
                if isinstance(v, str):
                    cells.append(f'<c r="{ref}" t="s"><v>{sid(v)}</v></c>')
                else:
                    cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            out.append(f'<row r="{r}">{"".join(cells)}</row>')
        sheet_xml.append(f'<worksheet xmlns="{M}"><sheetData>{"".join(out)}</sheetData></worksheet>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{M}" xmlns:r="{R}"><sheets>' + "".join(
            f'<sheet name="{escape(n)}" sheetId="{k + 1}" r:id="rId{k + 1}"/>' for k, n in enumerate(sheets)) +
            "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(
                       f'<Relationship Id="rId{k + 1}" Target="worksheets/sheet{k + 1}.xml" Type="x"/>'
                       for k in range(len(sheets))) + "</Relationships>")
        for k, xml in enumerate(sheet_xml):
            z.writestr(f"xl/worksheets/sheet{k + 1}.xml", xml)
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{M}">' + "".join(
            f"<si><t>{escape(s)}</t></si>" for s in strings) + "</sst>")


class XlsxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "b.xlsx"
        make_xlsx(self.path, {"İÇİNDEKİLER": [["x"]],
                              "TABLO-1.17 ": [["İl", None, "Toplam"], ["  Adana", 1325, 5876.5]]})

    def tearDown(self):
        self.tmp.cleanup()

    def test_sheet_names(self):
        self.assertEqual(xlsx.sheets(self.path), ["İÇİNDEKİLER", "TABLO-1.17 "])

    def test_rows_resolve_strings_numbers_and_skip_blanks(self):
        rows = xlsx.rows(self.path, "tablo-1.17")
        self.assertEqual(rows[0], {1: "İl", 3: "Toplam"})
        self.assertEqual(rows[1], {1: "  Adana", 2: 1325.0, 3: 5876.5})

    def test_unknown_sheet_raises(self):
        with self.assertRaises(KeyError):
            xlsx.rows(self.path, "TABLO-9.9")


if __name__ == "__main__":
    unittest.main()
