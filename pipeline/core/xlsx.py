"""A minimal reader for .xlsx worksheets (standard library: zipfile + ElementTree).

rows(path, sheet) returns one dict per spreadsheet row, {1-based column index: value}, with shared and inline
strings resolved and numeric cells as float; empty cells are absent. Row positions are kept (an empty row is {}), so
callers can find headers by content. Sheet names match case- and space-insensitively ('TABLO-1.17 ' ↔ 'tablo-1.17').
"""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group():
        n = n * 26 + ord(ch) - 64
    return n


def _book(z: zipfile.ZipFile) -> list[tuple[str, str]]:
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = []
    for s in wb.iter(f"{M}sheet"):
        target = rels[s.get(f"{R}id")].lstrip("/")
        out.append((s.get("name"), target if target.startswith("xl/") else "xl/" + target))
    return out


def sheets(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        return [n for n, _ in _book(z)]


def rows(path: Path, sheet: str) -> list[dict[int, str | float]]:
    with zipfile.ZipFile(path) as z:
        want = sheet.strip().casefold()
        target = next((t for n, t in _book(z) if n.strip().casefold() == want), None)
        if target is None:
            raise KeyError(f"no sheet {sheet!r} in {path.name}")
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{M}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{M}t")))
        root = ET.fromstring(z.read(target))
    out: list[dict] = []
    for r in root.iter(f"{M}row"):
        n = int(r.get("r", len(out) + 1))
        while len(out) < n - 1:
            out.append({})
        cells: dict[int, str | float] = {}
        for c in r.iter(f"{M}c"):
            t, v = c.get("t"), c.find(f"{M}v")
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(e.text or "" for e in c.iter(f"{M}t"))
            elif t == "str":
                val = v.text if v is not None else None
            elif v is not None and v.text is not None:
                val = float(v.text)
            else:
                val = None
            if val is not None and val != "":
                cells[_col(c.get("r"))] = val
        out.append(cells)
    return out
