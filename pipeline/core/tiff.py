"""A minimal reader for tiled, single-band, 8-bit Cloud-Optimised GeoTIFFs (standard library only).

Enough for ESA WorldCover: little-endian classic TIFF, one IFD per resolution level (the full image, then
overviews with NewSubfileType 1), square tiles, deflate (8) or no (1) compression, predictor 1 or 2. Bytes are read
through a callable `read(start, length) -> bytes`, so only the header and the tiles asked for are ever fetched.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Callable

HEADER_BYTES = 1 << 16
_TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 16: 8}
_TYPE_FMT = {1: "B", 2: "B", 3: "H", 4: "I", 16: "Q"}
TAGS = {254: "subfile", 256: "width", 257: "height", 258: "bits", 259: "compression", 277: "spp",
        317: "predictor", 322: "tile_w", 323: "tile_h", 324: "offsets", 325: "counts"}


@dataclass(frozen=True)
class Level:
    width: int
    height: int
    tile_w: int
    tile_h: int
    offsets: tuple
    counts: tuple
    compression: int
    predictor: int

    @property
    def tiles_across(self) -> int:
        return -(-self.width // self.tile_w)


class Cog:
    def __init__(self, read: Callable[[int, int], bytes]):
        self._read = read
        self._buf = read(0, HEADER_BYTES)
        if self._buf[:4] == b"II+\x00":
            raise ValueError("BigTIFF is not supported")
        if self._buf[:4] != b"II*\x00":
            raise ValueError(f"not a little-endian classic TIFF (magic {self._buf[:4]!r})")
        self.levels: list[Level] = []
        off = self._u32(4)
        while off:
            tags, off = self._ifd(off)
            if tags.get("bits", 8) != 8 or tags.get("spp", 1) != 1:
                raise ValueError(f"only 8-bit single-band images are supported, got {tags.get('bits')}-bit × {tags.get('spp')}")
            if "tile_w" not in tags:
                raise ValueError("only tiled TIFFs are supported")
            offsets, counts = tags["offsets"], tags["counts"]
            self.levels.append(Level(
                tags["width"], tags["height"], tags["tile_w"], tags["tile_h"],
                tuple(offsets if isinstance(offsets, list) else [offsets]),
                tuple(counts if isinstance(counts, list) else [counts]),
                tags.get("compression", 1), tags.get("predictor", 1),
            ))

    # --- header parsing (reads more of the file only if an IFD lies beyond the first block) ---------------------

    def _bytes(self, start: int, length: int) -> bytes:
        if start + length > len(self._buf):
            self._buf += self._read(len(self._buf), max(start + length - len(self._buf), HEADER_BYTES))
        return self._buf[start : start + length]

    def _u32(self, at: int) -> int:
        return struct.unpack("<I", self._bytes(at, 4))[0]

    def _ifd(self, off: int) -> tuple[dict, int]:
        n = struct.unpack("<H", self._bytes(off, 2))[0]
        tags: dict = {}
        for k in range(n):
            tag, typ, cnt = struct.unpack("<HHI", self._bytes(off + 2 + 12 * k, 8))
            if tag not in TAGS or typ not in _TYPE_SIZE:
                continue
            size = _TYPE_SIZE[typ] * cnt
            at = off + 2 + 12 * k + 8
            data = self._bytes(at, size) if size <= 4 else self._bytes(self._u32(at), size)
            vals = list(struct.unpack(f"<{cnt}{_TYPE_FMT[typ]}", data))
            tags[TAGS[tag]] = vals[0] if cnt == 1 and tag not in (324, 325) else vals
        return tags, self._u32(off + 2 + 12 * n)

    # --- tiles -----------------------------------------------------------------------------------------------

    def tile(self, level: int, tx: int, ty: int) -> bytes:
        """The tile at column tx, row ty of `level` as tile_w × tile_h bytes (row-major, edge tiles padded)."""
        lvl = self.levels[level]
        if lvl.compression not in (1, 8):
            raise ValueError(f"TIFF compression {lvl.compression} not supported")
        k = ty * lvl.tiles_across + tx
        data = self._read(lvl.offsets[k], lvl.counts[k]) if lvl.counts[k] else b""
        if not data:  # sparse tile: no data stored
            return bytes(lvl.tile_w * lvl.tile_h)
        raw = zlib.decompress(data) if lvl.compression == 8 else data
        if lvl.predictor == 2:
            out = bytearray(raw)
            w = lvl.tile_w
            for r in range(lvl.tile_h):
                base = r * w
                for i in range(base + 1, base + w):
                    out[i] = (out[i] + out[i - 1]) & 0xFF
            raw = bytes(out)
        elif lvl.predictor != 1:
            raise ValueError(f"TIFF predictor {lvl.predictor} not supported")
        return raw
