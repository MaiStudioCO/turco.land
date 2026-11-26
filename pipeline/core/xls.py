"""A minimal reader for legacy Excel .xls files (OLE2 compound file + BIFF8 workbook), standard library only.

rows(path, sheet) returns one dict per spreadsheet row, {1-based column: value}, like core/xlsx.rows: shared, inline
and 8-bit strings resolved (8-bit strings in the workbook's code page, usually 1254 for Turkish), numbers as float
(NUMBER, RK, MULRK, FORMULA cached results, string results from the STRING record that follows); error and
empty cells are absent. Enough for TÜİK/UAB/YÖK exports.
"""

from __future__ import annotations

import struct
from pathlib import Path

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
END, FREE = 0xFFFFFFFE, 0xFFFFFFFF

BOF, EOF, BOUNDSHEET, SST, CONTINUE, LABELSST, NUMBER, RK, MULRK, FORMULA, LABEL, CODEPAGE, STRING = (
    0x0809, 0x000A, 0x0085, 0x00FC, 0x003C, 0x00FD, 0x0203, 0x027E, 0x00BD, 0x0006, 0x0204, 0x0042, 0x0207)


# --- OLE2 compound file ---------------------------------------------------------------------------------------------

SHRFMLA, ARRAY, TABLE = 0x04BC, 0x0221, 0x0236


def _sector_offset(header: bytes):
    """Byte offset of sector s. The header fills the first sector: 512 bytes in v3 files, a whole 4096-byte sector in
    v4 files (sector shift 12), so sector s starts at (s + 1) × sector size."""
    ssz = 1 << struct.unpack_from("<H", header, 30)[0]
    return lambda s: (s + 1) * ssz


def _workbook_stream(data: bytes) -> bytes:
    if data[:8] != OLE_MAGIC:
        raise ValueError("not an OLE2 (.xls) file")
    ssz = 1 << struct.unpack_from("<H", data, 30)[0]
    mssz = 1 << struct.unpack_from("<H", data, 32)[0]
    nfat, dirstart, _, cutoff, minifat_start, nminifat, dif_start, ndif = struct.unpack_from("<8I", data, 44)
    sector = _sector_offset(data)
    difat = list(struct.unpack_from("<109I", data, 76))
    s = dif_start
    for _ in range(ndif):
        difat += struct.unpack_from(f"<{ssz // 4 - 1}I", data, sector(s))
        s = struct.unpack_from("<I", data, sector(s) + ssz - 4)[0]
    fat: list[int] = []
    for sec in difat[:nfat]:
        fat += struct.unpack_from(f"<{ssz // 4}I", data, sector(sec))

    def chain(start: int, table: list[int]) -> list[int]:
        out, s = [], start
        while s not in (END, FREE) and s < len(table) and len(out) <= len(table):
            out.append(s)
            s = table[s]
        return out

    def read(start: int, size: int) -> bytes:
        return b"".join(data[sector(s):sector(s) + ssz] for s in chain(start, fat))[:size]

    directory = read(dirstart, len(chain(dirstart, fat)) * ssz)
    entries = {}
    for i in range(0, len(directory), 128):
        n = struct.unpack_from("<H", directory, i + 64)[0]
        name = directory[i:i + max(0, n - 2)].decode("utf-16le", "replace")
        entries[name] = (directory[i + 66], struct.unpack_from("<I", directory, i + 116)[0],
                         struct.unpack_from("<I", directory, i + 120)[0])
    entry = entries.get("Workbook") or entries.get("Book")
    if entry is None:
        raise ValueError("no Workbook stream in the .xls file")
    _, start, size = entry
    if size >= cutoff:
        return read(start, size)
    root = next(v for v in entries.values() if v[0] == 5)
    ministream = read(root[1], root[2])
    minifat: list[int] = []
    for s in chain(minifat_start, fat):
        minifat += struct.unpack_from(f"<{ssz // 4}I", data, sector(s))
    return b"".join(ministream[m * mssz:(m + 1) * mssz] for m in chain(start, minifat))[:size]


# --- BIFF8 records ---------------------------------------------------------------------------------------------------

def _records(wb: bytes):
    p = 0
    while p + 4 <= len(wb):
        rt, ln = struct.unpack_from("<HH", wb, p)
        yield p, rt, wb[p + 4:p + 4 + ln]
        p += 4 + ln


def _rk(v: int) -> float:
    x = float(v >> 2) if v & 2 else struct.unpack("<d", struct.pack("<Q", (v & 0xFFFFFFFC) << 32))[0]
    if v & 2 and v & 0x80000000:  # signed 30-bit integer
        x = float((v >> 2) - (1 << 30))
    return x / 100 if v & 1 else x


def _sst(parts: list[bytes]) -> list[str]:
    """Shared strings, read across CONTINUE records (a string's characters may split there; the continuation starts
    with a fresh option byte saying whether the rest is compressed)."""
    out: list[str] = []
    idx, buf, q = 0, parts[0], 8
    total = struct.unpack_from("<I", buf, 4)[0]

    def ensure(n):
        nonlocal idx, buf, q
        while q + n > len(buf) and idx + 1 < len(parts) and q >= len(buf):
            idx += 1
            buf, q = parts[idx], 0

    for _ in range(total):
        ensure(3)
        if q >= len(buf):
            break
        cch = struct.unpack_from("<H", buf, q)[0]
        flags = buf[q + 2]
        q += 3
        rich, ext = flags & 8, flags & 4
        nrich = next_ext = 0
        if rich:
            nrich = struct.unpack_from("<H", buf, q)[0]
            q += 2
        if ext:
            next_ext = struct.unpack_from("<I", buf, q)[0]
            q += 4
        wide = flags & 1
        chars: list[str] = []
        left = cch
        while left:
            if q >= len(buf):
                idx += 1
                buf, q = parts[idx], 1
                wide = buf[0] & 1
            avail = (len(buf) - q) // (2 if wide else 1)
            take = min(left, avail)
            raw = buf[q:q + take * (2 if wide else 1)]
            chars.append(raw.decode("utf-16le") if wide else raw.decode("latin-1"))
            q += len(raw)
            left -= take
        out.append("".join(chars))
        skip = nrich * 4 + next_ext
        while skip:
            if q >= len(buf):
                idx += 1
                buf, q = parts[idx], 0
            step = min(skip, len(buf) - q)
            q += step
            skip -= step
    return out


def _workbook(path: Path):
    wb = _workbook_stream(Path(path).read_bytes())
    recs = list(_records(wb))
    codepage = "cp1252"
    sheets: list[tuple[str, int]] = []
    sst: list[str] = []
    for k, (_, rt, b) in enumerate(recs):
        if rt == CODEPAGE:
            cp = struct.unpack_from("<H", b)[0]
            codepage = "utf-16le" if cp == 1200 else f"cp{cp}"
        elif rt == BOUNDSHEET:
            pos, _vis, kind, cch, flags = struct.unpack_from("<IBBBB", b)
            name = b[8:8 + cch * 2].decode("utf-16le") if flags & 1 else b[8:8 + cch].decode("latin-1")
            if kind == 0:
                sheets.append((name, pos))
        elif rt == SST:
            parts = [b]
            j = k + 1
            while j < len(recs) and recs[j][1] == CONTINUE:
                parts.append(recs[j][2])
                j += 1
            sst = _sst(parts)
    return wb, recs, sheets, sst, codepage


def sheets(path: Path) -> list[str]:
    return [n for n, _ in _workbook(path)[2]]


def _sheet_cells(records, sst: list[str], codepage: str) -> dict[tuple[int, int], str | float]:
    """{(row, col): value} from one sheet's (record type, body) pairs, up to its EOF."""
    cells: dict[tuple[int, int], str | float] = {}
    pending = None  # a FORMULA with a string result: its text comes in the STRING record that follows
    for rt, b in records:
        if rt == EOF:
            break
        if rt == STRING and pending is not None:
            ln, opt = struct.unpack_from("<HB", b)
            cells[pending] = b[3:3 + ln * 2].decode("utf-16le") if opt & 1 else b[3:3 + ln].decode(codepage, "replace")
            pending = None
            continue
        if rt in (SHRFMLA, ARRAY, TABLE):  # a formula's shared/array definition: its STRING still follows
            continue
        pending = None
        if rt == LABELSST:
            r, c, _, si = struct.unpack_from("<HHHI", b)
            cells[(r, c)] = sst[si]
        elif rt == NUMBER:
            r, c, _, v = struct.unpack_from("<HHHd", b)
            cells[(r, c)] = v
        elif rt == RK:
            r, c, _, v = struct.unpack_from("<HHHI", b)
            cells[(r, c)] = _rk(v)
        elif rt == MULRK:
            r, c = struct.unpack_from("<HH", b)
            for k in range((len(b) - 6) // 6):
                cells[(r, c + k)] = _rk(struct.unpack_from("<I", b, 4 + 6 * k + 2)[0])
        elif rt == FORMULA:
            r, c = struct.unpack_from("<HH", b)
            raw = b[6:14]
            if raw[6:8] != b"\xff\xff":  # a number result (0xFFFF marks string/bool/error results)
                cells[(r, c)] = struct.unpack("<d", raw)[0]
            elif raw[0] == 0:  # a string result: the next STRING record holds it
                pending = (r, c)
        elif rt == LABEL:
            r, c, _, ln = struct.unpack_from("<HHHH", b)
            body = b[8:]
            if body and body[0] in (0, 1) and len(body) >= 1 + ln:  # BIFF8: option byte then chars
                cells[(r, c)] = body[1:1 + ln * 2].decode("utf-16le") if body[0] & 1 else body[1:1 + ln].decode(codepage, "replace")
            else:
                cells[(r, c)] = body[:ln].decode(codepage, "replace")
    return cells


def rows(path: Path, sheet: str) -> list[dict[int, str | float]]:
    wb, recs, books, sst, codepage = _workbook(path)
    want = sheet.strip().casefold()
    pos = next((p for n, p in books if n.strip().casefold() == want), None)
    if pos is None:
        raise KeyError(f"no sheet {sheet!r} in {Path(path).name}")
    start = next(i for i, (p, _, _) in enumerate(recs) if p == pos)
    cells = _sheet_cells(((rt, b) for _, rt, b in recs[start + 1:]), sst, codepage)
    out: list[dict] = []
    if not cells:
        return out
    for (r, c), v in sorted(cells.items()):
        while len(out) <= r:
            out.append({})
        if v != "":
            out[r][c + 1] = v
    return out
