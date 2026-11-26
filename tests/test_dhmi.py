"""DHMİ airport statistics: the full-year 'Tümünü İndir' workbook."""

import unittest

from pipeline.sources.dhmi import find_full_year, parse_dhmi


def sheet(title, rows):
    head = [{1: title}, {1: "Havalimanları ", 2: "2024 ARALIK SONU\n", 5: "2025 ARALIK SONU\n\n", 8: " 2025/2024 (%)"},
            {2: "İç Hat", 3: "Dış Hat", 4: "Toplam", 5: "İç Hat", 6: "Dış Hat", 7: "Toplam"}]
    body = [{1: n, **{k + 2: v for k, v in enumerate(vals) if v is not None}} for n, vals in rows]
    return head + body


ROWS = [("İstanbul (*)", [17393810, 63036930, 80430740, 17876581, 66637356, 84513937]),
        ("İstanbul Atatürk", [0, 0, 0, 0, 0, 0]),
        ("Ordu-Giresun", [900000, 1000, 901000, 950000, None, 950000]),
        ("DHMİ TOPLAMI", [1, 1, 1, 1, 1, 1]), ("TÜRKİYE GENELİ", [1, 1, 1, 1, 1, 246776560])]


class DhmiTest(unittest.TestCase):
    def sheets(self, title2025="2025 ARALIK SONU\n\n"):
        s = {"YOLCU": sheet("YOLCU TRAFİĞİ (Gelen-Giden)", ROWS),
             "KARGO": sheet("KARGO TRAFİĞİ (TON)", [("İstanbul", [1, 1, 1, 10, 20, 30.5])]),
             "YÜK": sheet("YÜK", [("İstanbul (*)", [1, 1, 1, 1, 1, 40])]),
             "TÜM UÇAK": sheet("TÜM UÇAK", [("İstanbul (*)", [1, 1, 1, 1, 1, 500000])])}
        s["YOLCU"][1][5] = title2025
        return s

    def test_airports_names_and_values(self):
        out = parse_dhmi(self.sheets(), 2025)
        by = {a["name"]: a for a in out["airports"]}
        self.assertEqual(set(by), {"İstanbul", "İstanbul Atatürk", "Ordu-Giresun"})
        ist = by["İstanbul"]
        self.assertTrue(ist["private"])
        self.assertEqual((ist["passengers"], ist["passengers_prev"], ist["international"]), (84513937, 80430740, 66637356))
        self.assertEqual((ist["cargo_t"], ist["freight_t"], ist["movements"]), (30.5, 40, 500000))
        self.assertIsNone(by["Ordu-Giresun"]["international"])
        self.assertEqual(out["national_passengers"], 246776560)

    def test_sheets_match_names_whatever_the_case(self):
        s = self.sheets()
        s["YOLCU"].insert(3, {1: "Şanlıurfa Gap", 7: 500000})
        s["KARGO"].append({1: "Şanlıurfa GAP", 7: 103.9})
        by = {a["name"]: a for a in parse_dhmi(s, 2025)["airports"]}
        self.assertEqual(by["Şanlıurfa Gap"]["cargo_t"], 103.9)

    def test_a_name_only_in_another_sheet_raises(self):
        s = self.sheets()
        s["KARGO"].append({1: "Şanlıurfa GAPP", 7: 103.9})
        with self.assertRaisesRegex(ValueError, "GAPP"):
            parse_dhmi(s, 2025)

    def test_not_a_full_year_raises(self):
        with self.assertRaisesRegex(ValueError, "ARALIK"):
            parse_dhmi(self.sheets("2025 EKİM SONU"), 2025)

    def test_find_full_year_takes_the_last_cumulative_file(self):
        page = ('<a href="https://www.dhmi.gov.tr/Lists/Istatislikler/Attachments/418/T%C3%9CM%C3%9C.xlsx">Tümünü İndir</a>'
                '<a href="https://www.dhmi.gov.tr/Lists/Istatislikler/Attachments/429/TÜMÜ.xlsx">Tümünü İndir</a>'
                '<a href="https://www.dhmi.gov.tr/Lists/Istatislikler/Attachments/429/YOLCU.pdf"></a>')
        url = find_full_year(page)
        self.assertTrue(url.startswith("https://www.dhmi.gov.tr/Lists/Istatislikler/Attachments/429/"))
        self.assertTrue(url.isascii(), url)  # 'TÜMÜ.xlsx' percent-encoded for urllib
        self.assertTrue(url.endswith("T%C3%9CM%C3%9C.xlsx"))


if __name__ == "__main__":
    unittest.main()
