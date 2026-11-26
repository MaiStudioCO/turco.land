"""Land cover: ESA WorldCover 2021 (10 m), read as Cloud-Optimised GeoTIFF overviews.

WorldCover comes in 3°×3° squares (36,000 px across), each with overviews at 1/2 … 1/64 resolution. Only the
coarsest overview whose pixels are at most MAX_PIXEL_M is read (≈ 150 m at level 4), and only the COG tiles that
overlap region.WINDOW, through HTTP byte ranges: tens of MB instead of the ~2 GB of full squares. The result is
resampled (nearest pixel) onto a lon/lat lattice of STEP degrees and stored as one character per point.

Not a government source: no Turkish land-cover map (CORINE via Tarım ve Orman Bakanlığı) can be downloaded.
"""

from __future__ import annotations

import json
import math
from collections import Counter

from ..core import region
from ..core.tiff import Cog
from ..core.source import Source, SourceInfo

BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021"
GRID_URL = f"{BASE}/esa_worldcover_grid.geojson"
SQUARE_DEG = 3
STEP = 1 / 240  # 15″ ≈ 0.46 km north–south
MAX_PIXEL_M = 200
M_PER_DEG = 111_320

# WorldCover classes → one character each. 0 / NO_DATA: no square, no data, or a value outside the legend.
CLASSES = {10: "Ağaç örtüsü", 20: "Çalılık", 30: "Otlak", 40: "Tarım alanı", 50: "Yapılaşmış alan",
           60: "Çıplak / seyrek bitki örtüsü", 70: "Kar ve buz", 80: "Kalıcı su", 90: "Otsu sulak alan",
           95: "Mangrov", 100: "Yosun ve liken"}
CHAR = {code: chr(ord("a") + k) for k, code in enumerate(CLASSES)}
NO_DATA = "."


def square_origin(name: str) -> tuple[int, int]:
    """'N39E030' → (lon 30, lat 39): the square's south-west corner."""
    lat = int(name[1:3]) * (1 if name[0] == "N" else -1)
    lon = int(name[4:7]) * (1 if name[3] == "E" else -1)
    return lon, lat


def squares_for(grid: list[tuple[str, tuple[int, int]]], window) -> list[str]:
    """Names of the squares (name, (lon, lat) south-west corner) that overlap the window."""
    x0, y0, x1, y1 = window
    return sorted(n for n, (lon, lat) in grid if lon < x1 and lon + SQUARE_DEG > x0 and lat < y1 and lat + SQUARE_DEG > y0)


def choose_level(cog: Cog, max_pixel_m: float = MAX_PIXEL_M) -> int:
    """Index of the coarsest level whose pixel (north–south) is at most max_pixel_m."""
    ok = [k for k, lvl in enumerate(cog.levels) if SQUARE_DEG / lvl.height * M_PER_DEG <= max_pixel_m]
    if not ok:
        raise ValueError(f"no level with pixels ≤ {max_pixel_m} m")
    return max(ok, key=lambda k: SQUARE_DEG / cog.levels[k].height)


def tiles_needed(cog: Cog, level: int, origin: tuple[int, int], window) -> list[tuple[int, int]]:
    """(tx, ty) of the tiles of `level` that overlap the window."""
    lvl = cog.levels[level]
    lon0, lat0 = origin
    px = lvl.width / SQUARE_DEG
    x0, y0, x1, y1 = window
    c0, c1 = max(0, int((x0 - lon0) * px)), min(lvl.width - 1, int((x1 - lon0) * px))
    r0, r1 = max(0, int((lat0 + SQUARE_DEG - y1) * px)), min(lvl.height - 1, int((lat0 + SQUARE_DEG - y0) * px))
    if c0 > c1 or r0 > r1:
        return []
    return [(tx, ty) for ty in range(r0 // lvl.tile_h, r1 // lvl.tile_h + 1) for tx in range(c0 // lvl.tile_w, c1 // lvl.tile_w + 1)]


def sample_window(window, step: float, squares: dict, max_pixel_m: float = MAX_PIXEL_M):
    """Resample squares {name: Cog | None} onto the lattice. Returns (rows north→south, legend, counts).

    counts: lattice points per class code, plus "unknown" for values outside the legend (stored as no-data).
    """
    x0, y0, x1, y1 = window
    cols, nrows = round((x1 - x0) / step), round((y1 - y0) / step)
    by_origin = {square_origin(n): c for n, c in squares.items()}
    levels = {o: choose_level(c, max_pixel_m) for o, c in by_origin.items() if c is not None}
    tile_cache: dict = {}
    counts: Counter = Counter()
    rows = []
    for j in range(nrows):
        lat = y1 - (j + 0.5) * step
        out = []
        for i in range(cols):
            lon = x0 + (i + 0.5) * step
            origin = (math.floor(lon / SQUARE_DEG) * SQUARE_DEG, math.floor(lat / SQUARE_DEG) * SQUARE_DEG)
            c = by_origin.get(origin)
            if c is None:
                out.append(NO_DATA)
                counts[0] += 1
                continue
            k = levels[origin]
            lvl = c.levels[k]
            px = lvl.width / SQUARE_DEG
            col = min(lvl.width - 1, int((lon - origin[0]) * px))
            row = min(lvl.height - 1, int((origin[1] + SQUARE_DEG - lat) * px))
            key = (origin, col // lvl.tile_w, row // lvl.tile_h)
            if key not in tile_cache:
                tile_cache[key] = c.tile(k, key[1], key[2])
            v = tile_cache[key][(row % lvl.tile_h) * lvl.tile_w + col % lvl.tile_w]
            ch = CHAR.get(v)
            if ch is None:
                counts[0 if v == 0 else "unknown"] += 1
                out.append(NO_DATA)
            else:
                counts[v] += 1
                out.append(ch)
        rows.append("".join(out))
    legend = {NO_DATA: 0, **{ch: code for code, ch in CHAR.items()}}
    return rows, legend, counts


class WorldCover(Source):
    info = SourceInfo(
        id="worldcover",
        title="ESA WorldCover 2021 (10 m arazi örtüsü)",
        publisher="ESA (Avrupa Uzay Ajansı)",
        homepage="https://esa-worldcover.org/",
        license="CC BY 4.0",
        description="Uydu görüntülerinden arazi örtüsü: orman, tarım, otlak, çalılık, yapılaşma, çıplak alan. Kamu "
        "kurumu verisi değildir (Türkiye'nin CORINE haritası indirilemiyor). Kare başına ≈150 m'lik genel görünüm "
        "okunur ve ~0,4 km aralıklı bir ızgaraya örneklenir.",
        used_for=["Arazi örtüsü (orman, tarım, yapılaşma)", "Orman, tarım ve yapılaşma mercekleri"],
    )

    def _square_files(self, name: str) -> tuple[str, str]:
        return f"{BASE}/map/ESA_WorldCover_10m_2021_v200_{name}_Map.tif", f"{name}"

    def _reader(self, name: str, fetch: bool):
        url, folder = self._square_files(name)

        def read(start: int, length: int) -> bytes:
            rel = f"{folder}/r{start}_{length}.bin"
            path = self.raw_dir / rel
            if fetch and not path.exists():
                self.download_range(url, rel, start, length)
            return path.read_bytes()

        return read

    def _squares(self) -> list[str]:
        path = self.download(GRID_URL, "esa_worldcover_grid.geojson")
        feats = json.loads(path.read_text(encoding="utf-8"))["features"]
        grid = [(f["properties"]["ll_tile"], square_origin(f["properties"]["ll_tile"])) for f in feats]
        return squares_for(grid, region.WINDOW)

    def fetch(self, force=False):
        for name in self._squares():
            cog = Cog(self._reader(name, fetch=True))
            level = choose_level(cog)
            for tx, ty in tiles_needed(cog, level, square_origin(name), region.WINDOW):
                cog.tile(level, tx, ty)  # reading through the fetching reader caches the byte range

    def process(self):
        names = self._squares()
        squares = {n: Cog(self._reader(n, fetch=False)) for n in names}
        rows, legend, counts = sample_window(region.WINDOW, STEP, squares)
        files = ["esa_worldcover_grid.geojson"] + sorted(
            str(p.relative_to(self.raw_dir)) for n in names for p in (self.raw_dir / n).glob("r*.bin")
        )
        print(f"    {len(names)} squares, {len(files) - 1} byte ranges; points by class: "
              f"{dict(sorted(counts.items(), key=lambda kv: str(kv[0])))}")
        x0, y0, x1, y1 = region.WINDOW
        return {
            "vintage": "ESA WorldCover 2021 v200",
            "_files": files,
            "lon0": x0, "lat0": y1, "step": STEP, "cols": len(rows[0]) if rows else 0,
            "rows": rows,
            "legend": legend,
            "classes": {str(k): v for k, v in CLASSES.items()},
        }
