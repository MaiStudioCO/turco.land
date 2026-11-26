"""Find user-visible English in JS sources: a small tokenizer for string/template literals, and the English markers.

literals(src) skips comments and regex literals; template ${…} parts become {} (literals inside them are listed too);
a literal on a line containing `// copy-ok` is skipped. english_hits(text) returns the markers found."""

from __future__ import annotations

import re

STOPWORDS = {"the", "and", "of", "to", "in", "for", "by", "with", "from", "per", "is", "are", "this", "that", "not",
             "no", "all", "each", "every", "more", "than", "or", "people", "selected"}  # on/an/at/as are Turkish words too (on gün, bir an)
ACRONYMS = ["U.S.", "US", "ACS", "BLS", "Census", "FIPS", "CBSA", "NAICS", "QCEW", "FEMA", "NPS", "USACE", "FAA",
            "IPEDS", "EIA", "MSHA", "NLCD"]
PROSE_TERMS = ["county", "counties", "metro", "metros", "state's"]
EN_LABELS = {"Search", "Resources", "Map", "Terrain", "Lenses", "Districts", "Economy", "Workforce", "Citizens",
             "Yields", "Advisors", "Share", "Unemployment", "Education", "Origins", "Commute", "Generations",
             "Sources", "Help", "Close", "Back", "Loading", "State", "City", "STATE", "CITY", "County", "Metro"}

_ACR = re.compile(r"(?<![\w-])(" + "|".join(re.escape(a) for a in ACRONYMS) + r")(?![\w-])")
_PROSE = re.compile(r"\b(" + "|".join(re.escape(w) for w in PROSE_TERMS) + r")\b", re.I)
_SUFFIX = re.compile(r"(\})'(i|ı|u|ü|si|sı|su|sü|de|da|te|ta|den|dan|ten|tan|e|a|ye|ya)\b")
_WORD = re.compile(r"[^\W\d_]+")
_REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^")
_REGEX_WORDS = {"return", "typeof", "case", "do", "else", "in", "of", "void", "yield", "await"}


_PCT_AFTER = re.compile(r"(?:^|[\s>(])(?:\{\}|\d+(?:[.,]\d+)?)%(?![\d{])")  # "43%", " {}%": Turkish writes %43
_SHORTHAND = re.compile(r"(?<![\w#])\d+(?:[.,]\d+)?[KMB]\b")


def english_hits(text: str) -> list[str]:
    hits = []
    if ":not(" in text:  # a CSS selector list, not prose
        return hits
    if _PCT_AFTER.search(text):
        hits.append("percent sign after the number: " + _PCT_AFTER.search(text).group(0).strip())
    if _SUFFIX.search(text):
        hits.append("suffix after a number or placeholder: " + _SUFFIX.search(text).group(0))
    # Tags are dropped, but the text a reader meets inside them (tooltips, screen-reader labels) is kept.
    attrs = " ".join(re.findall(r'\b(?:title|aria-label|alt|placeholder)="([^"]*)"', text))
    plain = re.sub(r"\{\w*\}", " ", re.sub(r"<[^>]*>", " ", text) + " " + attrs)  # {} and named {placeholders}
    plain = re.sub(r"['’][^\W\d_]+", "", plain)  # Turkish case suffixes (TÜİK'in, 2025'te) are not English words
    words = _WORD.findall(plain)
    if words and re.search(r"\s", text.strip()):  # ".lg-more", "is-open": identifiers, not prose
        stop = sorted({w.lower() for w in words} & STOPWORDS)
        if stop:
            hits.append("English words: " + ", ".join(stop))
    hits += [f"US term: {m}" for m in sorted(set(_ACR.findall(plain)))]
    hits += [f"US number shorthand: {m}" for m in sorted(set(_SHORTHAND.findall(plain)))]  # Turkish writes "1 mn", "250 bin"
    if " " in plain.strip():
        hits += [f"US term: {m}" for m in sorted({m.lower() for m in _PROSE.findall(plain)})]
    if plain.strip() in EN_LABELS:
        hits.append(f"English label: {plain.strip()}")
    return hits


def literals(src: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    n = len(src)

    def line_of(i: int) -> int:
        return src.count("\n", 0, i) + 1

    def read_quoted(i: int) -> int:
        q, j, buf = src[i], i + 1, []
        while j < n and src[j] != q and src[j] != "\n":
            if src[j] == "\\" and j + 1 < n:
                buf.append(src[j:j + 2])
                j += 2
                continue
            buf.append(src[j])
            j += 1
        out.append((line_of(i), "".join(buf)))
        return j + 1

    def read_template(i: int) -> int:
        j, buf, start = i + 1, [], len(out)
        while j < n and src[j] != "`":
            if src[j] == "\\" and j + 1 < n:
                buf.append(src[j:j + 2])
                j += 2
            elif src.startswith("${", j):
                buf.append("{}")
                j = scan(j + 2, until_brace=True)
            else:
                buf.append(src[j])
                j += 1
        out.insert(start, (line_of(i), "".join(buf)))
        return j + 1

    def skip_regex(i: int) -> int:
        j, in_class = i + 1, False
        while j < n and src[j] != "\n":
            c = src[j]
            if c == "\\":
                j += 2
                continue
            if c == "[":
                in_class = True
            elif c == "]":
                in_class = False
            elif c == "/" and not in_class:
                j += 1
                while j < n and src[j].isalpha():
                    j += 1
                return j
            j += 1
        return j

    def scan(i: int, until_brace: bool = False) -> int:
        depth, prev, word = 0, "", ""
        while i < n:
            c = src[i]
            if src.startswith("//", i):
                i = src.find("\n", i)
                i = n if i < 0 else i
                continue
            if src.startswith("/*", i):
                e = src.find("*/", i + 2)
                i = n if e < 0 else e + 2
                continue
            if c in "'\"":
                i, prev, word = read_quoted(i), "x", ""
                continue
            if c == "`":
                i, prev, word = read_template(i), "x", ""
                continue
            if c == "/":
                if prev == "" or prev in _REGEX_PREV or word in _REGEX_WORDS:
                    i, prev, word = skip_regex(i), "x", ""
                    continue
            if until_brace:
                if c == "{":
                    depth += 1
                elif c == "}":
                    if depth == 0:
                        return i + 1
                    depth -= 1
            if c.isalnum() or c in "_$":
                word = word + c if (prev == "w") else c
                prev = "w"
            elif not c.isspace():
                prev, word = c, ""
            i += 1
        return i

    scan(0)
    ok_lines = {k + 1 for k, line in enumerate(src.split("\n")) if "// copy-ok" in line}
    return [(ln, t) for ln, t in out if ln not in ok_lines]
