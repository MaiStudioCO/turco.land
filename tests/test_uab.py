"""UAB port cargo by harbour-master area."""

import unittest
from pathlib import Path

from pipeline.core import xls
from pipeline.sources.uab_limanlar import find_full_year_link, parse_ports

FIXTURE = Path(__file__).parent / "fixtures" / "uab_2025.xls"


class UabTest(unittest.TestCase):
    def test_real_file(self):
        out = parse_ports(xls.rows(FIXTURE, "Liman Bşk."))
        self.assertEqual(len(out), 42)
        by = {p["name"]: p for p in out}
        self.assertEqual(by["Aliağa"]["tons"], 88_699_276)
        self.assertEqual(sum(p["tons"] for p in out), 553_265_898)

    def test_sum_mismatch_raises(self):
        rows = xls.rows(FIXTURE, "Liman Bşk.")
        aliaga = next(r for r in rows if isinstance(r.get(1), str) and r[1].strip() == "Aliağa")
        aliaga[19] += 1000
        with self.assertRaisesRegex(ValueError, "Toplam"):
            parse_ports(rows)

    def test_link_by_title(self):
        page = ('<a href="/media/x/a.xls" title="Liman Başkanlıkları Bazında Yük Elleçleme — Ocak-Kasım / 2025">x</a>'
                '<a href="/media/x/b.xls" title="Liman Başkanlıkları Bazında Yük Elleçleme — Ocak-Aralık / 2025">y</a>')
        self.assertEqual(find_full_year_link(page, 2025), "https://denizcilikistatistikleri.uab.gov.tr/media/x/b.xls")


if __name__ == "__main__":
    unittest.main()
