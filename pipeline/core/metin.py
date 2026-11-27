"""Turkish text helpers for numbers in generated copy.

`ek(n, kind)` writes a number with its apostrophe case suffix. The suffix follows the vowel harmony of how the number
is *read*: 17 is "on yedi" (17'si), 2025 "iki bin yirmi beş" (2025'te), 1990 "bin dokuz yüz doksan" (1990'dan), so the
last spoken word decides. web/js/i18n/tr.js has the same function with the same table (tests/test_metin.py).
"""

from __future__ import annotations

UNITS = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
VOWELS = "aıoueiöü"
BACK = "aıou"
VOICELESS = "fstkçşhp"
FOUR = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}
KINDS = ("i", "de", "den")  # 3rd-person possessive / belirtme (17'si), bulunma (2025'te), ayrılma (2023'ten)


def last_word(n: int) -> str:
    """The last word of a non-negative integer read aloud in Turkish."""
    n = abs(int(n))
    if n == 0:
        return "sıfır"
    if n % 10:
        return UNITS[n % 10]
    if n % 100:
        return TENS[(n // 10) % 10]
    if n % 1000:
        return "yüz"
    if n % 1_000_000:
        return "bin"
    if n % 1_000_000_000:
        return "milyon"
    return "milyar"


def _spoken(n: int | float | str) -> tuple[str, int]:
    """(the number as written, the integer whose reading ends the spoken form)."""
    if isinstance(n, str):
        s = n
        digits = s.strip().lstrip("%").replace(".", "")  # %17 → 17; 1.234 → 1234 (dots group thousands)
        whole, _, frac = digits.partition(",")
        return s, int(frac) if frac else int(whole or 0)  # 2,5 is read "iki virgül beş"
    if isinstance(n, float) and not n.is_integer():
        s = repr(n).replace(".", ",")
        return s, int(s.split(",")[1])
    return str(int(n)), int(n)


def ek(n: int | float | str, kind: str) -> str:
    """n with its suffix: kind "i" (17'si, 6'sı, 10'u), "de" (2025'te, 1999'da), "den" (2023'ten, 1990'dan)."""
    if kind not in KINDS:
        raise ValueError(f"ek: unknown kind {kind!r} (one of {KINDS})")
    text, value = _spoken(n)
    word = last_word(value)
    vowel = next(c for c in reversed(word) if c in VOWELS)
    if kind == "i":
        suffix = ("s" if word[-1] in VOWELS else "") + FOUR[vowel]
    else:
        suffix = ("t" if word[-1] in VOICELESS else "d") + ("a" if vowel in BACK else "e") + ("n" if kind == "den" else "")
    return f"{text}'{suffix}"


# --- the copy export (docs/METIN.md) ---------------------------------------------------------------------------------
# Every string a reader sees, grouped by screen, each with where it lives, for a copy pass by a Turkish editor:
# tr.js keys (by prefix), the display text inside web/data/*.json and the Turkish still written inline in web/js.

import json as _json
import re as _re
from pathlib import Path as _Path

# tr.js key prefix → section, in page order.
TR_SECTIONS = [
    ("Kabuk", ("main", "topbar", "tip", "help", "share", "search", "api", "map")),
    ("Paneller", ("panel", "report")),
    ("Almanak", ("almanac",)),
    ("Şehir görünümü", ("cv", "cz")),
    ("Danışmanlar (ortak)", ("adv",)),
    ("Danışman: Enerji ve kaynaklar", ("en",)),
    ("Danışman: Ekonomi", ("eco",)),
    ("Danışman: Nüfus", ("pop",)),
    ("Danışman: Refah", ("ref",)),
    ("Danışman: Bilim ve eğitim", ("kn",)),
    ("Danışman: Coğrafya", ("land",)),
    ("Danışman: Ulaşım ve göç", ("com",)),
    ("Danışman: Kültür", ("cul",)),
    ("Danışman: Deprem", ("dep",)),
    ("Danışman: Veri kâşifi", ("ex",)),
    ("Oyunlar", ("quiz",)),
    ("Asistan", ("ai",)),
    ("Mercekler", ("lens",)),
]
# web/data file → (section, the top-level keys whose text is shown to readers).
DATA_SECTIONS = [
    ("Mercekler", "lenses.json", ["groups", "lenses"]),
    ("Verimler ve sektörler", "nation.json", ["yields", "industries", "gdp_industries", "rules"]),
    ("Harita katmanları", "world.json", ["tables"]),
    ("Harita katmanları", "infrastructure.json", ["rules", "road_classes", "rail_tiers", "hubs", "vintage"]),
    ("Harita katmanları", "trade.json", ["rule", "path_note", "vintage"]),
    ("Harita katmanları", "wonders.json", ["rules"]),
    ("Harita katmanları", "earthquakes.json", ["rules", "vintage"]),
    ("Harita katmanları", "resources.json", ["types", "summary"]),
    ("Semtler ve rozetler", "districts.json", ["rule", "catalog", "cities"]),
    ("Semtler ve rozetler", "citizens.json", ["rows", "groups", "rule"]),
    ("Kaynaklar", "sources.json", None),
]
TEXT_KEYS = {"name", "label", "labels", "title", "description", "note", "text", "rule", "rules", "lines", "unit",
             "path_note", "county_note", "publisher", "license", "used_for", "sub", "badge", "vintage", "short"}
SKIP_KEYS = {"values", "icon", "emoji", "color", "id", "key", "source", "sources", "files", "url", "homepage", "sha256"}
TURKISH = _re.compile(r"[çğıöşüÇĞİÖŞÜâ]")
_TR_LINE = _re.compile(r'^\s*"([^"]+)":\s*"((?:[^"\\]|\\.)*)",?\s*$')
_LITERAL = _re.compile(r'"((?:[^"\\\n]|\\.){3,})"|`([^`\n]{3,})`')


def tr_strings(tr_js: _Path) -> dict[str, str]:
    """The T table of web/js/i18n/tr.js: {key: value}."""
    out = {}
    body = tr_js.read_text(encoding="utf-8").split("export const T = {", 1)[1].split("\n};", 1)[0]
    for line in body.splitlines():
        m = _TR_LINE.match(line)
        if m:
            out[m.group(1)] = _json.loads(f'"{m.group(2)}"')
    return out


def _texts(v, path: str, inside: bool = False):
    """(path, text) for the readable strings under v: string leaves under a TEXT_KEYS key."""
    if isinstance(v, dict):
        for k, x in v.items():
            if k not in SKIP_KEYS:
                yield from _texts(x, f"{path}.{k}", inside or k in TEXT_KEYS)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from _texts(x, f"{path}[{i}]", inside)
    elif isinstance(v, str) and inside and any(ch.isalpha() for ch in v):
        yield path, v


def inline_strings(js_dir: _Path) -> list[tuple[str, str]]:
    """Turkish text still written inline in web/js (outside tr.js and the dev pages): (file:line, text)."""
    out = []
    for p in sorted(js_dir.rglob("*.js")):
        rel = p.relative_to(js_dir).as_posix()
        if rel == "i18n/tr.js" or rel.startswith("dev/"):
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if s.startswith(("//", "*", "/*", "import ")) or "copy-ok" in line:
                continue
            for m in _LITERAL.finditer(line):
                text = m.group(1) or m.group(2)
                if TURKISH.search(text):
                    out.append((f"{rel}:{n}", text))
    return out


def html_strings(index_html: _Path) -> list[tuple[str, str]]:
    """Reader-facing text in web/index.html: the title, meta descriptions and social cards, element text and the
    title / aria-label / placeholder / alt attributes, each with where it sits."""
    from html.parser import HTMLParser

    out: list[tuple[str, str]] = []

    class P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack: list[str] = []

        def where(self):
            return self.stack[-1] if self.stack else "body"

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            name = f"{tag}#{a['id']}" if a.get("id") else tag
            if tag == "meta" and a.get("content") and (a.get("name") or a.get("property")) in (
                    "description", "og:title", "og:description", "og:image:alt", "twitter:title", "twitter:description"):
                out.append((f"index.html:meta[{a.get('name') or a.get('property')}]", a["content"]))
            for k in ("title", "aria-label", "placeholder", "alt"):
                if a.get(k) and any(ch.isalpha() for ch in a[k]):
                    out.append((f"index.html:{name}[{k}]", a[k]))
            if tag not in ("meta", "link", "input", "img", "br"):
                self.stack.append(name)

        def handle_endtag(self, tag):
            if self.stack:
                self.stack.pop()

        def handle_data(self, data):
            text = " ".join(data.split())
            if text and any(ch.isalpha() for ch in text) and self.where() not in ("script", "style"):
                out.append((f"index.html:{self.where()}", text))

    P().feed(index_html.read_text(encoding="utf-8"))
    return out


def export(web_dir: _Path, out: _Path) -> int:
    """Write the copy export (Markdown) to `out`; returns the number of strings listed."""
    web_dir, out = _Path(web_dir), _Path(out)
    sections: dict[str, list[tuple[str, str]]] = {}
    tr = tr_strings(web_dir / "js" / "i18n" / "tr.js")
    for title, prefixes in TR_SECTIONS:
        sections.setdefault(title, []).extend((f"tr.js:{k}", v) for k, v in tr.items() if k.split(".")[0] in prefixes)
    for title, name, roots in DATA_SECTIONS:
        p = web_dir / "data" / name
        if not p.exists():
            continue
        doc = _json.loads(p.read_text(encoding="utf-8"))
        items = sections.setdefault(title, [])
        if roots is None:  # sources.json: a list of sources, every text field
            items.extend(_texts(doc, f"{name}:", True))
        else:
            for r in roots:
                if isinstance(doc, dict) and r in doc:
                    items.extend(_texts(doc[r], f"{name}:{r}", r in TEXT_KEYS or name in ("lenses.json", "world.json", "nation.json", "resources.json", "citizens.json", "districts.json", "infrastructure.json")))
    sections["Sayfa (index.html)"] = html_strings(web_dir / "index.html")
    sections["Satır içi metinler (JavaScript)"] = inline_strings(web_dir / "js")
    order = ["Sayfa (index.html)"] + [t for t, _ in TR_SECTIONS[:4]] + [t for t, _ in TR_SECTIONS[4:-1]] + [
        "Mercekler", "Verimler ve sektörler", "Harita katmanları", "Semtler ve rozetler", "Kaynaklar", "Satır içi metinler (JavaScript)"]
    total = sum(len(sections.get(t, [])) for t in order)
    lines = ["# Arayüz metinleri", "",
             "Bu dosya `uv run python -m pipeline metin` ile üretilir; elle düzenlemeyin. Bir metni değiştirmek için "
             "yanındaki kaynağa gidin: `tr.js:anahtar` → `web/js/i18n/tr.js`; `dosya.json:yol` → o dosyayı üreten "
             "`pipeline/build/` ya da `pipeline/sources/` modülü; `dosya.js:satır` → o satır; `index.html:…` → `web/index.html`. Terimler "
             "`docs/SOZLUK.md`'dedir.", "", f"Toplam {total} metin.", ""]
    for t in order:
        items = sections.get(t, [])
        if not items:
            continue
        lines += [f"## {t}", ""]
        for src, text in items:
            lines.append(f"- `{src}`: {' '.join(text.split())}")
        lines.append("")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    return total
