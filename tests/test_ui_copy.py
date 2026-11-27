"""The copy gate: user-visible text in the shipped JS, index.html, tr.js and web/data is Turkish, with no English
words or foreign data acronyms. CLEAN lists the shipped scripts that are scanned,
EXEMPT the few that are not."""

import json
import re
import unittest
from pathlib import Path

from copy_scan import english_hits, literals

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "web" / "js"
DATA = ROOT / "web" / "data"

CLEAN = ["i18n/tr.js", "ext/layers/seas.js", "ext/quakes/index.js",
         "app/search.js", "format.js", "ui/lenses.js", "ext/advisors/core/fmt.js",
         # the app shell
         "main.js", "app/help.js", "app/share.js", "app/urlstate.js", "app/api.js", "ui/topbar.js", "ui/tooltip.js",
         "ui/minimap.js", "ui/icon.js", "render/map.js", "render/banners.js", "render/overlays.js", "render/snapshot.js",
         "render/art/city.js", "render/art/sites.js", "render/art/improvements.js", "render/art/water.js",
         "render/art/terrain.js", "render/art/people.js", "terrain.js", "world.js",
         # panels
         "ui/cityPanel.js", "ui/statePanel.js", "ui/infoPanel.js", "ui/yieldReport.js",
         # the Almanak
         "ui/pedia.js",
         # the City View
         "ext/cityView/index.js", "ext/cityView/screen.js", "ext/cityView/model.js", "ext/cityView/figures.js",
         "ext/cityView/charts.js", "ext/cityView/districts.js", "ext/cityView/citizens.js", "ext/cityView/mapLayer.js",
         "ext/cityView/bannerFocus.js", "ext/cityView/fmt.js",
         # the advisors' frame, data model and Veri kâşifi
         "ext/advisors/index.js", "ext/advisors/core/data.js", "ext/advisors/core/view.js", "ext/advisors/core/table.js",
         "ext/advisors/core/charts.js", "ext/advisors/core/scatter.js", "ext/advisors/core/link.js",
         "ext/advisors/core/frame.js", "ext/advisors/core/emblems.js", "ext/advisors/core/util.js",
         "ext/advisors/core/lenses.js", "ext/advisors/views/explorer.js",
         # Ekonomi, Nüfus, Coğrafya
         "ext/advisors/views/economy.js", "ext/advisors/views/people.js", "ext/advisors/views/land.js",
         # Refah, Bilim ve eğitim
         "ext/advisors/views/prosperity.js", "ext/advisors/views/knowledge.js",
         # Ulaşım ve göç, Kültür, Enerji ve kaynaklar; the map-art tooltips
         "ext/advisors/views/commerce.js", "ext/advisors/views/culture.js", "ext/advisors/views/energy.js",
         "ext/layers/tips.js",
         # Deprem
         "ext/advisors/views/deprem.js",
         # the rest of the shipped scripts
         "ext/index.js", "ext/layers/index.js", "ext/layers/layers.js", "ext/layers/model.js", "render/art/lod.js",
         "render/art/sprites.js",
         # the games
         "ext/quiz/index.js", "ext/quiz/model.js",
         # the assistant
         "ext/assistant/index.js", "ext/assistant/tools.js", "ext/assistant/claude.js", "ext/assistant/markdown.js",
         "ext/assistant/schema.js", "ext/assistant/http.js", "ext/assistant/loop.js", "ext/assistant/openai.js",
         "ext/assistant/gemini.js", "ext/assistant/providers.js"]
EXEMPT = ["icons.js", "hex.js", "camera.js", "color.js"]

SKIP_KEYS = {"id", "icon", "color", "emoji", "geoid", "source", "sources", "abbr", "fips", "cbsa", "state", "type",
             "kind", "rule", "group", "format", "scale", "higher_is", "ramp", "unit_key"}


def file_hits(rel: str) -> list[str]:
    out = []
    for line, text in literals((JS / rel).read_text(encoding="utf-8")):
        for h in english_hits(text):
            out.append(f"{rel}:{line}: {h} in {text[:80]!r}")
    return out


def tr_table() -> dict[str, str]:
    """The T table of web/js/i18n/tr.js, read as data."""
    src = (JS / "i18n" / "tr.js").read_text(encoding="utf-8")
    start = src.index("export const T = {")
    body = src[start:start + re.search(r"^\};", src[start:], re.M).start()]  # "};" can occur inside a value
    return dict(re.findall(r'^\s*"([^"]+)":\s*"((?:[^"\\]|\\.)*)",?\s*$', body, re.M))


def t_calls() -> tuple[set[str], set[str]]:
    """(keys passed to t("…") directly, every string literal) in files that import t from i18n/tr.js — a local `t`
    elsewhere is another function; keys held in tables (help rows) count as used through the literals."""
    direct, lits = set(), set()
    for p in JS.rglob("*.js"):
        src = p.read_text(encoding="utf-8")
        if re.search(r"import\s*\{[^}]*\bt\b[^}]*\}\s*from\s*['\"][./]*(?:\.\./)*i18n/tr\.js['\"]", src):
            direct |= set(re.findall(r"\bt\(\s*[\"']([^\"']+)[\"']", src))
            lits |= {text for _, text in literals(src)}
    return direct, lits


class ScannerTest(unittest.TestCase):
    def test_scanner_reads_literals(self):
        src = 'a = "Ara"; // the comment\nb = `${n} kişi`; c = /the and/g;'
        self.assertEqual(literals(src), [(1, "Ara"), (2, "{} kişi")])

    def test_copy_ok_and_block_comments(self):
        src = '/* "the end" */ x = "Click here"; // copy-ok\ny = \'Ara\';'
        self.assertEqual(literals(src), [(2, "Ara")])

    def test_english_markers(self):
        for s in ["Search", "Click to open the city", "ACS 5-year", "{}'i", "<b>{}</b> jobs of the metro", "{} of {}", "1M+ people", "250K+", "e.g. 80K", "{n} selected", "STATE", "City", '<b class="us" style="left:{}%" title="U.S."></b>', '<b title="U.S. share"></b>', "{} {}%", "<span class=\"vl\">{}%</span>", "Orman 43%"]:
            self.assertTrue(english_hits(s), s)
        for s in ["Ara", "l-people", "click", "%{} kişi", "Nüfus yoğunluğu", "USGS kataloğu", "1900'den bugüne", ".lg-more", "is-open", "TÜİK'in ayırdığı illerde", "({all} katmandan {on} tanesi açık)", "button, a[href], [tabindex]:not([tabindex='-1'])", "{n} / {all}", "#1B2C3D", "≥ 1 mn kişi", "width:{}%;background:{}", "translateX(-{}%)", "Orman %43"]:
            self.assertEqual(english_hits(s), [], s)


class GateTest(unittest.TestCase):
    def test_all_files_clean(self):
        """Every shipped script (web/js outside the dev pages) is in CLEAN: nothing is left to translate."""
        shipped = sorted(p.relative_to(JS).as_posix() for p in JS.rglob("*.js") if not p.relative_to(JS).as_posix().startswith("dev/"))
        self.assertEqual([f for f in shipped if f not in CLEAN and f not in EXEMPT], [])

    def test_clean_files_have_no_english(self):
        hits = [h for rel in CLEAN for h in file_hits(rel)]
        self.assertEqual(hits, [], "\n" + "\n".join(hits[:40]))

    def test_tr_keys(self):
        table, (direct, lits) = tr_table(), t_calls()
        self.assertEqual(sorted(direct - set(table)), [], "t() keys missing from tr.js")
        self.assertEqual(sorted(set(table) - direct - lits), [], "tr.js keys nobody uses")
        bad = {k: v for k, v in table.items() if english_hits(v)}
        self.assertEqual(bad, {})

    def test_index_html(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="tr">', html)
        self.assertRegex(html, r'aria-label="[^"]*Türkiye[^"]*"')
        visible = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
        visible = re.sub(r"<!--.*?-->", " ", visible, flags=re.S)
        attrs = re.findall(r'(?:aria-label|title|placeholder|alt|content)="([^"]*)"', visible)
        texts = [x.strip() for x in re.split(r"<[^>]*>", visible) if x.strip()] + attrs
        bad = [f"{x!r}: {h}" for x in texts for h in english_hits(x)]
        self.assertEqual(bad, [], "\n" + "\n".join(bad[:60]))

    def test_locale_calls(self):
        """Text comparisons use Turkish rules: localeCompare(…, "tr") everywhere; no plain toLowerCase() in CLEAN
        files except on keyboard keys (e.key) or a `// copy-ok` line."""
        bad = []
        for p in JS.rglob("*.js"):
            rel = p.relative_to(JS).as_posix()
            for k, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
                if "copy-ok" in line:
                    continue
                for m in re.finditer(r"localeCompare\(", line):
                    if not re.search(r"[\"']tr[\"']", line[m.end():]):
                        bad.append(f"{rel}:{k}: localeCompare without 'tr'")
                if rel in CLEAN and ".toLowerCase()" in line and "e.key" not in line:
                    bad.append(f"{rel}:{k}: toLowerCase() (use toLocaleLowerCase('tr'))")
        self.assertEqual(bad, [], "\n" + "\n".join(bad))

    def test_no_shadowed_t(self):
        """A file that imports t() never binds a local named t: a shadowing `const t` makes an earlier t("…") call in
        the same scope throw (temporal dead zone), and a parameter t breaks any t("…") inside it."""
        pats = [
            r"\b(?:const|let|var)\s+t\b",            # const t = …
            r"(?<![\w.$])t\s*=>",                     # t => …
            r"\(\s*(?:[\w$]+\s*,\s*)*t\s*(?:,[^()]*)?\)\s*=>",  # (t) => …, (a, t) => …
            r"function\s*[\w$]*\s*\((?:[^)(]*[,(\s])?t\s*[,)=]",  # function f(a, t), not a default t("…")
        ]
        bad = []
        for p in JS.rglob("*.js"):
            src = p.read_text(encoding="utf-8")
            if not re.search(r"import\s*\{[^}]*\bt\b[^}]*\}\s*from", src):
                continue
            rel = p.relative_to(JS).as_posix()
            for k, line in enumerate(src.split("\n"), 1):
                if line.lstrip().startswith(("import", "//", "*")):
                    continue
                if any(re.search(x, line) for x in pats):
                    bad.append(f"{rel}:{k}: {line.strip()[:90]}")
        self.assertEqual(bad, [], "\n" + "\n".join(bad))

    def test_data_copy(self):
        bad = []

        def walk(v, where):
            if isinstance(v, dict):
                for k, x in v.items():
                    if k not in SKIP_KEYS:
                        walk(x, f"{where}.{k}")
            elif isinstance(v, list):
                for x in v:
                    walk(x, f"{where}[]")
            elif isinstance(v, str) and where.endswith(".license") and v.startswith("CC "):
                pass  # licence identifiers (CC BY 4.0, CC BY-IGO) are codes, not prose
            elif isinstance(v, str) and " " in v and english_hits(v):
                bad.append(f"{where}: {v[:80]!r}")

        for p in sorted(DATA.glob("*.json")):
            walk(json.loads(p.read_text(encoding="utf-8")), p.name)
        self.assertEqual(bad, [], "\n" + "\n".join(bad[:40]))


if __name__ == "__main__":
    unittest.main()
