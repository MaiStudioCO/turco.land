"""Turkish number suffixes (pipeline/core/metin.py and its tr.js twin): 17'si, 2025'te, 2023'ten."""

import json
import shutil
import unittest

from node_harness import js_url, run_node
import tempfile
from pathlib import Path

from pipeline.core.metin import ek, export
from pipeline.core.paths import WEB

TABLE = [
    (17, "i", "17'si"), (6, "i", "6'sı"), (10, "i", "10'u"), (40, "i", "40'ı"), (81, "i", "81'i"), (2025, "i", "2025'i"),
    (3, "i", "3'ü"), (100, "i", "100'ü"), (2025, "de", "2025'te"), (1999, "de", "1999'da"), (81, "de", "81'de"),
    (100, "de", "100'de"), (6, "de", "6'da"), (2023, "den", "2023'ten"), (1990, "den", "1990'dan"),
    (1000, "den", "1000'den"), (1900, "den", "1900'den"), (1903, "den", "1903'ten"), (40, "den", "40'tan"),
    (2_000_000, "de", "2000000'da"), ("%17", "i", "%17'si"), ("%40", "i", "%40'ı"), ("2,5", "i", "2,5'i"),
    ("1.234", "de", "1.234'te"), (0, "i", "0'ı"),
]


class EkTest(unittest.TestCase):
    def test_table(self):
        for n, kind, want in TABLE:
            self.assertEqual(ek(n, kind), want, (n, kind))

    def test_unknown_kind_raises(self):
        with self.assertRaises(ValueError):
            ek(5, "e")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_js_twin_matches(self):
        cases = json.dumps([[n, k] for n, k, _ in TABLE])
        r = run_node(f'import {{ ek }} from "{js_url("i18n/tr.js")}";'
                     f"console.log(JSON.stringify({cases}.map(([n, k]) => ek(n, k))));")
        self.assertEqual(json.loads(r.strip().splitlines()[-1]), [w for _, _, w in TABLE])




@unittest.skipUnless((WEB / "data" / "lenses.json").exists(), "web/data not built")
class ExportTest(unittest.TestCase):
    def test_metin_export(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "METIN.md"
            n = export(WEB, out)
            text = out.read_text(encoding="utf-8")
        self.assertGreaterEqual(n, 500)
        for want in ("Nüfus yoğunluğu", "Başkent", "## Kabuk", "## Paneller", "## Almanak", "## Şehir görünümü",
                     "## Mercekler", "## Harita katmanları", "## Semtler ve rozetler", "## Kaynaklar",
                     "`tr.js:panel.", "`lenses.json:", "`sources.json:"):
            self.assertIn(want, text)
        for name in ("Enerji ve kaynaklar", "Ekonomi", "Nüfus", "Refah", "Bilim ve eğitim", "Coğrafya", "Ulaşım ve göç",
                     "Kültür", "Deprem", "Veri kâşifi"):
            self.assertIn(f"## Danışman: {name}", text)
        self.assertIn("ext/layers/tips.js:", text)  # inline Turkish in JS is listed too
        self.assertIn("## Sayfa (index.html)", text)  # the page shell: title, social cards, button labels
        self.assertIn("turco.land — Türkiye'yi bir strateji haritasında keşfedin", text)
        self.assertIn("`index.html:meta[og:description]`", text)

class ExportCoverageTest(unittest.TestCase):
    def test_every_tr_key_lands_in_a_section(self):
        """A tr.js key whose prefix no section lists would be left out of docs/METIN.md without a word."""
        from pipeline.core import metin
        root = Path(__file__).resolve().parents[1]
        listed = {p for _, prefixes in metin.TR_SECTIONS for p in prefixes}
        keys = metin.tr_strings(root / "web" / "js" / "i18n" / "tr.js")
        self.assertEqual(sorted({k.split(".")[0] for k in keys} - listed), [])
        text = (root / "docs" / "METIN.md").read_text(encoding="utf-8")
        self.assertEqual([k for k in keys if f"`tr.js:{k}`" not in text], [], "run: uv run python -m pipeline metin")


if __name__ == "__main__":
    unittest.main()
