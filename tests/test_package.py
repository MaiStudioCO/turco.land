"""The deploy package (pipeline/package.py), the README and the share image."""

import hashlib
import re
import struct
import unittest
from pathlib import Path

from copy_scan import english_hits
from pipeline.package import site_files, source_files
from pipeline.core.paths import ROOT, WEB


class PackageTest(unittest.TestCase):
    def test_source_zip_contents(self):
        names = {f.relative_to(ROOT).as_posix() for f in source_files()}
        for want in ("README.md", "LICENSE", "docs/MANUAL_DATA.md", "docs/SOZLUK.md", "pipeline/package.py"):
            self.assertIn(want, names)
        self.assertFalse([n for n in names if n.endswith(("military.json", "views/military.js"))])
        self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".pyc")])

    def test_site_has_no_dev_pages(self):
        rel = [f.relative_to(WEB).as_posix() for f in site_files()]
        self.assertIn("index.html", rel)
        self.assertFalse([r for r in rel if r.startswith("dev/")])

    def test_license_keeps_both_copyright_lines(self):
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2026 Andrej Karpathy", text)
        self.assertIn("Copyright (c) 2026 turco.land contributors", text)

    def test_readme_is_turkish(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        heading = next(l for l in text.splitlines() if l.startswith("# "))
        self.assertEqual(english_hits(heading[2:]), [], heading)
        for word in ("Çalıştırma", "uv run python -m pipeline all", "docs/MANUAL_DATA.md", "MIT", "usaciv"):
            self.assertIn(word, text)
        links = re.findall(r"https?://[^\s)\]]+", text)
        # karpathy.ai only as the credit: the author's homepage and the usaciv project
        self.assertFalse([u for u in links if "karpathy.ai" in u and "usaciv" not in u and u.rstrip("/") != "https://karpathy.ai"], links)


class CreditTest(unittest.TestCase):
    """The original project and its author are credited, with a link, wherever the site or the repo introduces itself."""
    URL = "https://karpathy.ai/usaciv"

    def test_readme_credits_usaciv_and_its_author(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Andrej Karpathy", text.split("## ")[0])  # in the introduction, not only under Lisans
        self.assertIn(self.URL, text)
        self.assertIn("usaciv-source.zip", text)

    def test_site_links_the_original(self):
        tr = (WEB / "js" / "i18n" / "tr.js").read_text(encoding="utf-8")
        for key in ("help.foot", "almanac.aboutCredit"):
            line = next(l for l in tr.splitlines() if l.strip().startswith(f'"{key}"'))
            self.assertIn("Andrej Karpathy", line, key)
            self.assertIn(self.URL, line, key)


class ContractsTest(unittest.TestCase):
    def test_contracts_describe_turkiye(self):
        text = (ROOT / "docs" / "DATA_CONTRACTS.md").read_text(encoding="utf-8")
        for want in ("TUR", "plate", '"migration"', "household_size", "universities", "gdp_per_capita", "earthquakes.json",
                     "national", "univ-selcuk-universitesi", "kişi"):
            self.assertIn(want, text)
        low = text.lower()
        for gone in ("military", "garrison", "acs 1-year", "bea ", "cbsa delineation", "lower 48", "naics"):
            self.assertNotIn(gone, low)


class ShareImageTest(unittest.TestCase):
    def test_og_image_is_1200_by_630_and_our_own(self):
        png = (WEB / "og-image.png").read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", png[16:24]), (1200, 630))
        theirs = ROOT.parent / "usaciv" / "web" / "og-image.png"
        if theirs.exists():
            self.assertNotEqual(hashlib.sha256(png).hexdigest(), hashlib.sha256(theirs.read_bytes()).hexdigest())



class FaviconTest(unittest.TestCase):
    PNGS = {"favicon-32.png": 32, "apple-touch-icon.png": 180, "icon-512.png": 512}

    def test_icon_files_exist_at_their_sizes(self):
        svg = (WEB / "favicon.svg").read_text(encoding="utf-8")
        self.assertIn('viewBox="0 0 64 64"', svg)
        for name, n in self.PNGS.items():
            png = (WEB / name).read_bytes()
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n", name)
            self.assertEqual(struct.unpack(">II", png[16:24]), (n, n), name)
        ico = (WEB / "favicon.ico").read_bytes()
        self.assertEqual(ico[:4], b"\x00\x00\x01\x00")  # ICO header
        self.assertGreaterEqual(struct.unpack("<H", ico[4:6])[0], 2)  # at least 16 and 32 px

    def test_page_links_the_icons(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        for want in ('rel="icon" href="favicon.ico" sizes="32x32"', 'rel="icon" href="favicon.svg" type="image/svg+xml"',
                     'rel="apple-touch-icon" href="apple-touch-icon.png"', 'name="theme-color"'):
            self.assertIn(want, html)

    def test_icons_ship_with_the_site(self):
        names = {f.name for f in site_files()}
        for name in ["favicon.svg", "favicon.ico", *self.PNGS]:
            self.assertIn(name, names)


class GamesTest(unittest.TestCase):
    def test_games_ship_and_are_registered(self):
        rels = {f.relative_to(WEB).as_posix() for f in site_files()}
        for rel in ("js/ext/quiz/index.js", "js/ext/quiz/model.js", "css/quiz.css"):
            self.assertIn(rel, rels)
        self.assertIn('"./quiz/index.js"', (WEB / "js" / "ext" / "index.js").read_text(encoding="utf-8"))

    def test_assistant_ships_and_is_registered(self):
        rels = {f.relative_to(WEB).as_posix() for f in site_files()}
        for name in ("index", "tools", "claude", "openai", "gemini", "providers", "http", "loop", "markdown", "schema"):
            self.assertIn(f"js/ext/assistant/{name}.js", rels)
        self.assertIn("css/assistant.css", rels)
        self.assertIn('"./assistant/index.js"', (WEB / "js" / "ext" / "index.js").read_text(encoding="utf-8"))

    def test_assistant_talks_to_the_providers_only(self):
        """A visitor's API key may leave the browser for its own provider's API and nowhere else."""
        js = WEB / "js" / "ext" / "assistant"
        urls = sorted({u for f in js.glob("*.js") for u in re.findall(r"https?://[^\s\"'`)]+", f.read_text(encoding="utf-8"))})
        self.assertEqual(urls, ["https://aistudio.google.com/apikey", "https://api.anthropic.com/v1/messages",
                                "https://api.openai.com/v1/responses", "https://generativelanguage.googleapis.com/v1beta/models/",
                                "https://platform.claude.com/settings/keys", "https://platform.openai.com/api-keys"])
        # one place in each client sends the key, to that client's own API; no key ever goes into an address
        for name, header in (("claude", '"x-api-key": key'), ("openai", "authorization: `Bearer ${key}`"), ("gemini", '"x-goog-api-key": key')):
            client = (js / f"{name}.js").read_text(encoding="utf-8")
            self.assertEqual(client.count("fetchImpl("), 1, name)
            self.assertIn(header, client, name)
            self.assertNotIn("key=", client, name)  # never as a query parameter
            self.assertEqual(client.count("${key}"), 1 if name == "openai" else 0, name)  # only inside the Bearer header
        for name in ("index", "tools", "providers", "http", "loop", "markdown", "schema"):
            self.assertNotIn("fetch(", (js / f"{name}.js").read_text(encoding="utf-8"), name)
        for f in js.glob("*.js"):
            self.assertNotIn("console.log", f.read_text(encoding="utf-8"), f.name)

if __name__ == "__main__":
    unittest.main()
