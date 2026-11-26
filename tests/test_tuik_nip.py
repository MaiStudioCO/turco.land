"""TÜİK NIP: median age and in-country migration by province, from the portal's HTML tables."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.sources.tuik_nip import TuikNip, nip_number

MED = ("<table><thead><tr><th>Yıl</th><th>Düzey</th><th>Toplam</th><th>Erkek</th><th>Kadın</th></tr></thead><tbody>"
       "<tr><td>2025</td><td>ADANA</td><td>34,5</td><td>33,6</td><td>35,4</td></tr>"
       "<tr><td>1990</td><td>ŞANLIURFA (URFA)</td><td>17,1</td><td>16,9</td><td>17,3</td></tr>"
       "<tr><td>1935</td><td>ŞEBİNKARAHİSAR</td><td>20</td><td>20</td><td>20</td></tr></tbody></table>")
MIG = ("<table><thead><tr><th>Yıl</th><th>Düzey</th><th>Aldığı Göç</th><th>Verdiği Göç</th><th>Net Göç</th>"
       "<th>Net Göç Hızı</th></tr></thead><tbody>"
       "<tr><td>2025</td><td>ADANA</td><td>49.680</td><td>55.959</td><td>-6.279</td><td>-2,7</td></tr></tbody></table>")
HH = ("<table><thead><tr><th>Yıl</th><th>Düzey</th><th>Ortalama Hanehalkı Büyüklüğü(Kişi Sayısı)</th></tr></thead>"
      "<tbody><tr><td>2025</td><td>ADANA</td><td>3,3</td></tr><tr><td>2024</td><td>ADANA</td><td>3,35</td></tr>"
      "</tbody></table>")


class NipTest(unittest.TestCase):
    def run_process(self, med=MED, mig=MIG, hh=HH):
        with tempfile.TemporaryDirectory() as d, mock.patch("pipeline.core.source.RAW", Path(d)), \
                mock.patch("builtins.print"):
            raw = Path(d) / "tuik_nip"
            raw.mkdir()
            (raw / "OrtancaYas.html").write_text(med, encoding="utf-8")
            (raw / "UlkeIciGoc.html").write_text(mig, encoding="utf-8")
            (raw / "OrtalamaHanehalkiBuyuklugu.html").write_text(hh, encoding="utf-8")
            return TuikNip().process()

    def test_numbers(self):
        self.assertEqual(nip_number("34,5"), 34.5)
        self.assertEqual(nip_number("-6.279"), -6279)
        self.assertEqual(nip_number("2.283.609"), 2283609)
        self.assertIsNone(nip_number(""))

    def test_median_age_and_historic_names(self):
        out = self.run_process()
        self.assertEqual(out["median_age"]["01"]["2025"], {"T": 34.5, "M": 33.6, "F": 35.4})
        self.assertEqual(out["median_age"]["63"]["1990"]["T"], 17.1)
        self.assertEqual(sorted(out["median_age"]), ["01", "63"])  # Şebinkarahisar is no province today

    def test_migration(self):
        out = self.run_process()
        self.assertEqual(out["migration"]["01"]["2025"], {"in": 49680, "out": 55959, "net": -6279, "rate": -2.7})

    def test_household_size(self):
        out = self.run_process()
        self.assertEqual(out["household"]["01"], {"2025": 3.3, "2024": 3.35})

    def test_unexpected_header_raises(self):
        with self.assertRaisesRegex(ValueError, "Yıl"):
            self.run_process(med=MED.replace("<th>Toplam</th>", "<th>Bütün</th>"))


if __name__ == "__main__":
    unittest.main()
