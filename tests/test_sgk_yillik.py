"""SGK yearbook, Bölüm 1: TABLO-1.11 (4/a insured by province × NACE division) and TABLO-1.7 (scheme totals)."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from pipeline.sources.sgk_yillik import ZIP, SgkYillik, find_zip_link
from test_xlsx import make_xlsx


def t111(provinces, rows, total):
    """provinces: header names; rows: (code, label, [insured per province]); total: [insured per province]."""
    head = ["Faaliyet kodu\nActivity code", "Faaliyet Grupları (*)"]
    for p in provinces:
        head += [p, None]
    out = [[], [], [], ["TABLO 1.11- …"], [], head, [None, None] + ["İş yeri", "Sigortalı"] * len(provinces), []]
    for code, label, vals in rows:
        r = [code, label]
        for v in vals:
            r += [1, v]
        out.append(r)
    out.append([" Ek-9 Ev Hizmetlerinde 10 Günden Fazla Çalışanlar   ", None] +
               [x for v in [1] * len(provinces) for x in (1, v)])
    out.append(["Toplam -Total", None] + [x for v in total for x in (9, v)])
    return out


def t17(rows):
    head = ["İl kodu\nProvince code", "İl\nProvince", "4/1-a aktif sigortalı\n Active insured (4/1-a)"] + [None] * 8 + \
        ["4/1-b aktif sigortalı\nActive insured (4/1-b)"] + [None] * 5 + ["4/1-c aktif sigortalı\nActive insured (4/1-c)"]
    sub = [None] * 14 + ["Tarım zorunlu (4/1-b)\n(XII)"]
    out = [[], [], [], ["TABLO 1.7- …"], [], head, [], sub, []]
    for plate, name, a, b, btarim, c in rows:
        r = [plate, name, a] + [0] * 8 + [b, 0, 0, btarim, 0, 0, c]
        out.append(r)
    return out


class SgkTest(unittest.TestCase):
    def run_process(self, sheets):
        with tempfile.TemporaryDirectory() as d, mock.patch("pipeline.core.source.RAW", Path(d)), \
                mock.patch("builtins.print"):
            raw = Path(d) / "sgk_yillik"
            raw.mkdir()
            book = Path(d) / "b1.xlsx"
            make_xlsx(book, sheets)
            with zipfile.ZipFile(raw / ZIP, "w") as z:
                z.write(book, "YILLIK BÖLÜM 1 Sigortalı ve İş Yeri İstatistikleri_2025.xlsx")
            return SgkYillik().process()

    def sheets(self, total=(10, 21)):
        return {"TABLO-1.11": t111(["  Adana", "Adıyaman"],
                                   [("01", "Bitkisel üretim", [5, 7]), ("10", "Gıda ürünleri", [4, 13])], list(total)),
                "TABLO-1.7": t17([("01", "Adana", 12, 30, 9, 40), ("02", "Adıyaman", 22, 31, 8, 41)])}

    def test_divisions_ek9_and_totals_by_plate(self):
        out = self.run_process(self.sheets())
        self.assertEqual(out["provinces"]["01"], {"01": 5, "10": 4, "EK9": 1})
        self.assertEqual(out["totals"]["02"], 21)
        self.assertEqual(out["national"]["10"], 17)
        self.assertEqual(out["divisions"]["10"], "Gıda ürünleri")

    def test_other_schemes(self):
        out = self.run_process(self.sheets())
        self.assertEqual(out["other_schemes"]["02"], {"4a": 22, "4b": 31, "4b_tarim": 8, "4c": 41})

    def test_numeric_province_codes_in_table_1_7(self):
        s = self.sheets()
        s["TABLO-1.7"][-1][0] = 2  # from plate 10 on, the real file stores the code as a number
        out = self.run_process(s)
        self.assertEqual(sorted(out["other_schemes"]), ["01", "02"])

    def test_division_sum_must_equal_the_total(self):
        with self.assertRaisesRegex(ValueError, "Adana"):
            self.run_process(self.sheets(total=(11, 21)))

    def test_unknown_province_header_raises(self):
        s = self.sheets()
        s["TABLO-1.11"][5][2] = "Atlantis"
        with self.assertRaises(KeyError):
            self.run_process(s)

    def test_find_zip_link(self):
        html = ('<a href="/download/downloadfile?f=a.zip&amp;d=b">2025 yılı istatistik bilgisi için tıklayınız.</a>'
                '<a href="/download/downloadfile?f=c.zip&amp;d=b">2024 yılı istatistik bilgisi için tıklayınız.</a>')
        self.assertEqual(find_zip_link(html, 2025), "https://www.sgk.gov.tr/download/downloadfile?f=a.zip&d=b")
        with self.assertRaisesRegex(ValueError, "2026"):
            find_zip_link(html, 2026)


if __name__ == "__main__":
    unittest.main()
