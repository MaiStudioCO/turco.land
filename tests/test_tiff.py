"""core.tiff: a tiled, deflate-compressed GeoTIFF with an overview, written by hand and read back."""

import struct
import unittest
import zlib

from pipeline.core.tiff import Cog

SHORT, LONG = 3, 4


def make_tiff(levels, *, compression=8, predictor=2, bigtiff=False):
    """levels: list of (pixels as list of rows, tile size). Returns the file bytes.

    Each level becomes one IFD (the first full resolution, the rest subfile type 1), tiles stored after the IFDs.
    With predictor 2 each tile row is stored as differences from the previous pixel (mod 256).
    """
    if bigtiff:
        return b"II+\x00" + b"\x00" * 12
    ifds, blobs = [], []
    for k, (px, ts) in enumerate(levels):
        h, w = len(px), len(px[0])
        tiles = []
        for ty in range(0, h, ts):
            for tx in range(0, w, ts):
                raw = bytearray()
                for y in range(ty, ty + ts):
                    row = [px[y][x] if y < h and x < w else 0 for x in range(tx, tx + ts)]
                    if predictor == 2:
                        row = [row[0]] + [(row[i] - row[i - 1]) % 256 for i in range(1, ts)]
                    raw += bytes(row)
                tiles.append(zlib.compress(bytes(raw)) if compression == 8 else bytes(raw))
        ifds.append({"w": w, "h": h, "ts": ts, "sub": 1 if k else 0, "tiles": tiles})
    # layout: header, then IFDs (each with its two arrays), then tile data
    out = bytearray(b"II*\x00\x00\x00\x00\x00")
    entries_per_ifd = 11
    ifd_size = 2 + 12 * entries_per_ifd + 4
    pos = 8
    ifd_pos = []
    for d in ifds:
        ifd_pos.append(pos)
        pos += ifd_size + 8 * len(d["tiles"])  # + offsets and counts arrays
    data_pos = pos
    struct.pack_into("<I", out, 4, ifd_pos[0])
    tile_offsets = []
    p = data_pos
    for d in ifds:
        offs = []
        for t in d["tiles"]:
            offs.append(p)
            p += len(t)
        tile_offsets.append(offs)
    for k, d in enumerate(ifds):
        n = len(d["tiles"])
        arr_pos = ifd_pos[k] + ifd_size
        entries = [
            (254, LONG, 1, d["sub"]), (256, LONG, 1, d["w"]), (257, LONG, 1, d["h"]), (258, SHORT, 1, 8),
            (259, SHORT, 1, compression), (277, SHORT, 1, 1), (317, SHORT, 1, predictor),
            (322, SHORT, 1, d["ts"]), (323, SHORT, 1, d["ts"]),
            (324, LONG, n, tile_offsets[k][0] if n == 1 else arr_pos),
            (325, LONG, n, len(d["tiles"][0]) if n == 1 else arr_pos + 4 * n),
        ]
        block = struct.pack("<H", len(entries))
        for tag, typ, cnt, val in entries:
            if typ == SHORT and cnt == 1:
                block += struct.pack("<HHIHH", tag, typ, cnt, val, 0)
            else:
                block += struct.pack("<HHII", tag, typ, cnt, val)
        block += struct.pack("<I", ifd_pos[k + 1] if k + 1 < len(ifds) else 0)
        block += struct.pack(f"<{n}I", *tile_offsets[k]) + struct.pack(f"<{n}I", *(len(t) for t in d["tiles"]))
        out += block
    for d in ifds:
        for t in d["tiles"]:
            out += t
    return bytes(out)


FULL = [[(x * 16 + y * 3) % 256 for x in range(8)] for y in range(8)]
OVERVIEW = [[FULL[2 * y][2 * x] for x in range(4)] for y in range(4)]


def reader(blob):
    calls = []

    def read(start, length):
        calls.append((start, length))
        return blob[start : start + length]

    return read, calls


class CogTest(unittest.TestCase):
    def test_levels(self):
        read, _ = reader(make_tiff([(FULL, 4), (OVERVIEW, 4)]))
        cog = Cog(read)
        self.assertEqual([(l.width, l.height, l.tile_w, l.tile_h, len(l.offsets)) for l in cog.levels],
                         [(8, 8, 4, 4, 4), (4, 4, 4, 4, 1)])

    def test_tiles_decode_exactly(self):
        read, _ = reader(make_tiff([(FULL, 4), (OVERVIEW, 4)]))
        cog = Cog(read)
        t = cog.tile(0, 1, 1)  # bottom-right 4×4 of the full image
        self.assertEqual(len(t), 16)
        self.assertEqual([t[r * 4 : r * 4 + 4] for r in range(4)], [bytes(FULL[4 + r][4:8]) for r in range(4)])
        self.assertEqual(cog.tile(1, 0, 0), bytes(v for row in OVERVIEW for v in row))

    def test_uncompressed_without_predictor(self):
        read, _ = reader(make_tiff([(FULL, 4)], compression=1, predictor=1))
        self.assertEqual(Cog(read).tile(0, 0, 0)[:4], bytes(FULL[0][:4]))

    def test_only_tile_bytes_are_read_after_the_header(self):
        blob = make_tiff([(FULL, 4), (OVERVIEW, 4)])
        read, calls = reader(blob)
        cog = Cog(read)
        calls.clear()
        cog.tile(1, 0, 0)
        lvl = cog.levels[1]
        self.assertEqual(calls, [(lvl.offsets[0], lvl.counts[0])])

    def test_unsupported_compression_raises(self):
        read, _ = reader(make_tiff([(FULL, 4)], compression=5, predictor=1))
        with self.assertRaisesRegex(ValueError, "TIFF compression 5 not supported"):
            Cog(read).tile(0, 0, 0)

    def test_bigtiff_raises(self):
        read, _ = reader(make_tiff([], bigtiff=True))
        with self.assertRaisesRegex(ValueError, "BigTIFF"):
            Cog(read)


if __name__ == "__main__":
    unittest.main()
