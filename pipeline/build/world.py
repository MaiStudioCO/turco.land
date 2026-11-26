"""The map itself: hex grid, land/water, relief, land cover, provinces (states), districts (counties), rivers.

Also saves interim "_world" (grid + projection + per-cell province/district/water/cover) so the other builders can
drop their data onto the same hexes. The JSON keeps generic key names: `states` are the 81 provinces (fips = abbr =
plate code), `counties` the 973 districts (geoid = HDX pcode). See docs/DATA_CONTRACTS.md.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path

from ..core import region
from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import SQRT3, HexGrid
from ..core.provinces import tr_key
from ..core.store import load_interim, save_interim, write_web

REQUIRES = ["hdx_cod_ab", "tkgm_idari", "natural_earth", "etopo", "worldcover"]
PRODUCES = ["_world", "world.json"]

HEX_RADIUS_KM = region.HEX_RADIUS_KM
MARGIN_KM = region.MARGIN_KM

# Cell owner codes (besides province index >= 0)
WATER, FOREIGN = -1, -2

# --- tables (written to world.json so the frontend and Almanak read one definition) ---------

LAND, OCEAN, COAST, LAKE = range(4)
TIDAL_SEA_SHARE = 0.5  # share of ETOPO samples below 0 m that keeps a sea-centred hex as water
COAST_DEPTH_M = -200
WATER_TABLE = [
    {"id": LAND, "name": "Kara", "rule": "Altıgenin 7 örnek noktasından (merkez + 6) en az 4'ü HGM il sınırlarına ya da Natural Earth ülke sınırlarına düşer; merkez denizdeyse ve ETOPO1 ortalaması deniz seviyesinde ya da altındaysa (veya örneklerinin en az yarısı öyleyse) su kalır."},
    {"id": OCEAN, "name": "Açık deniz", "color": "#1b4266", "rule": "200 m'den derin ve karaya komşu olmayan deniz."},
    {"id": COAST, "name": "Kıyı suları", "color": "#2d6d97", "rule": "Kara altıgenine komşu ya da 200 m'den sığ deniz (ETOPO1 ortalaması)."},
    {"id": LAKE, "name": "Göl", "color": "#3a80b0", "rule": "7 örnek noktasının çoğu kara dışında kalan ve Natural Earth 1:10m göl noktaları deniz noktalarından fazla olan (ya da deniz seviyesinin üstündeki) su altıgeni."},
]

WATER_NOTE = (
    "HGM il sınırları ile Natural Earth 1:10m ülke ve göl sınırları birebir örtüşmez. ETOPO1 ortalaması deniz "
    "seviyesinin üstünde olan (ve örneklerinin yarısından azı altında kalan) bir deniz altıgeni, 6 komşusundan en "
    "az 4'ü kara olduğunda ya da hem Türkiye'ye hem komşu ülke karasına dokunduğunda kara olur ve komşularının "
    "çoğunluğunun sahibini alır. Altıgenin yarısından dar boğazlar (İstanbul ve Çanakkale boğazları) kara görünür. "
    "Bir deniz altıgeninin yükseltisi, deniz seviyesi altındaki ETOPO1 örneklerinin ortalamasıdır (su derinliği)."
)

FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
LAND_MIN_ALT_M = -100  # ETOPO samples below this inside a land hex are treated as sea floor
HILLS_STD_M = 60
MOUNTAINS_STD_M = 180
MOUNTAINS_MEAN_M = 2300
PEAKS_MEAN_M = 2700
RELIEF_TABLE = [
    {"id": FLAT, "name": "Düzlük", "rule": f"Altıgen içindeki yükselti standart sapması {HILLS_STD_M} m'nin altında."},
    {"id": HILLS, "name": "Tepelik arazi", "rule": f"Yükselti standart sapması ≥ {HILLS_STD_M} m."},
    {"id": MOUNTAINS, "name": "Dağlık arazi", "rule": f"Yükselti standart sapması ≥ {MOUNTAINS_STD_M} m ya da ortalama yükselti ≥ {MOUNTAINS_MEAN_M:,} m.".replace(",", ".")},
    {"id": PEAKS, "name": "Yüksek dağlar", "rule": f"Ortalama yükselti ≥ {PEAKS_MEAN_M:,} m (alpin).".replace(",", ".")},
]
RELIEF_NOTE = (
    "ETOPO1 örneklerinden (~2 km aralıklı, altıgen başına yaklaşık 60) yükseltisi ≥ -100 m olanlar kullanılır; "
    "böylece koylar ve deniz tabanı hesaba katılmaz. Uygun örnek yoksa hepsi kullanılır. Su altıgenleri hep düzdür. "
    "Kara örneklerinin alttaki %60'ı düz ova olan (yayılımı 60 m'den az, 400 m'nin altında) bir altıgen bir sınıf "
    "düz sayılır (vadi tabanları)."
)

URBAN_MIN_PCT = 30
# id, key, name, colour, WorldCover classes, rule. Ids are fixed by docs/DATA_CONTRACTS.md.
COVER = [
    (3, "forest_mixed", "Orman", "#43703f", [10], "Ağaç örtüsü (10) en büyük grup. WorldCover orman türü ayırmaz."),
    (4, "scrub", "Çalılık ve maki", "#c9b07a", [20], "Çalılık (20) en büyük grup: maki, garig, kurak çalılık."),
    (5, "grassland", "Bozkır ve otlak", "#a9b35a", [30, 100], "Otlak (30) ile yosun ve liken (100) en büyük grup: İç Anadolu bozkırı, yaylalar."),
    (7, "cropland", "Tarım alanı", "#c2b84e", [40], "Tarım alanı (40) en büyük grup."),
    (8, "wetland", "Sulak alan", "#4f8a6e", [90, 95], "Otsu sulak alan (90) ve mangrov (95) en büyük grup."),
    (9, "urban", "Yerleşim", "#8a8378", [50], f"Yapılaşmış alan (50), altıgenin karasının ≥ %{URBAN_MIN_PCT}'u; geri kalanı ne olursa olsun."),
    (10, "barren", "Çıplak arazi", "#bfae95", [60], "Çıplak ya da seyrek bitki örtüsü (60) en büyük grup: kayalık, kumul, tuzla."),
    (11, "ice", "Kar ve buz", "#e8eef2", [70], "Kalıcı kar ve buz (70) en büyük grup."),
]
COVER_NOTE = (
    "ESA WorldCover 2021'den (~150 m'lik genel görünüm, ~0,46 km aralıklı ızgara), her Türkiye altıgeninin içinde "
    "0,5 km aralıklı noktalarda örneklenir (yaklaşık 650 nokta). Kalıcı su (80) ve veri olmayan noktalar sayılmaz; "
    "paylar kalan kara noktalarının yüzdesidir ve tam sayıya yuvarlanır, yerleşim eşiği yuvarlanmış paya uygulanır. "
    "WorldCover'da mera sınıfı yoktur (meralar otlak sayılır) ve orman türü ayrılmaz. Komşu ülkelerin altıgenleri "
    "örtüsüzdür (0)."
)
# Groups competing for the dominant cover (urban is decided by its threshold first). Dict order breaks ties.
GROUPS = {
    "forest": (10,), "scrub": (20,), "grassland": (30, 100), "cropland": (40,), "wetland": (90, 95),
    "barren": (60,), "ice": (70,),
}
GROUP_ID = {"forest": 3, "scrub": 4, "grassland": 5, "cropland": 7, "wetland": 8, "barren": 10, "ice": 11}
URBAN_ID = 9
PCT = {"forest": (10,), "crop": (40,), "grass": (30, 100), "shrub": (20,), "wetland": (90, 95), "developed": (50,)}
COVER_STEP_KM = 0.5
NOT_LAND = (0, 80)  # no data, permanent water

# Natural Earth's names → Turkish; rivers not listed (outside Türkiye) stay unnamed.
RIVER_NAMES = {
    "kizlirmak": "Kızılırmak", "kizilirmak": "Kızılırmak", "firat": "Fırat", "euphrates": "Fırat", "alfurat": "Fırat",
    "dicle": "Dicle", "tigris": "Dicle", "aras": "Aras", "bykmenderes": "Büyük Menderes", "buyukmenderes": "Büyük Menderes",
    "ceyhan": "Ceyhan", "evros": "Meriç", "meric": "Meriç", "kelkit": "Kelkit", "murat": "Murat", "sakarya": "Sakarya",
    "simav": "Simav", "kura": "Kura", "seyhan": "Seyhan", "yesilirmak": "Yeşilırmak", "gediz": "Gediz",
}
RIVER_MAX_RANK = 9


def river_name(name: str | None) -> str | None:
    return RIVER_NAMES.get(tr_key(name)) if name else None


def district_names(hdx: list[dict], tkgm: list[dict]) -> tuple[list[str], list[tuple[str, str]]]:
    """TKGM's spelling for each HDX district (same order), matched within the province by tr_key.

    TKGM adds "(Province)" to some names and calls a central district "Merkez" where HDX names it after the
    province. A district without a match keeps HDX's (cleaned) name and is listed in `unmatched` as (plate, name).
    """
    from ..core.provinces import NAME

    by_plate: dict[str, dict[str, str]] = {}
    for d in tkgm:
        key = tr_key(re.sub(r"\s*\(.*?\)\s*$", "", d["name"]))
        by_plate.setdefault(d["plate"], {})[key] = re.sub(r"\s*\(.*?\)\s*$", "", d["name"])
    names, unmatched = [], []
    for d in hdx:
        table = by_plate.get(d["plate"], {})
        key = tr_key(d["name"])
        if key not in table and key == tr_key(NAME.get(d["plate"], "")):
            key = "merkez"
        if key in table:
            names.append(table[key])
        else:
            names.append(d["name"])
            unmatched.append((d["plate"], d["name"]))
    return names, unmatched


def classify_relief(mean: float, std: float) -> int:
    if mean >= PEAKS_MEAN_M:
        return PEAKS
    if std >= MOUNTAINS_STD_M or mean >= MOUNTAINS_MEAN_M:
        return MOUNTAINS
    if std >= HILLS_STD_M:
        return HILLS
    return FLAT


def is_valley_floor(samples: list) -> bool:
    """True when the lower 60% of a hex's land samples is flat lowland (within 60 m, under 400 m): the hex is mostly
    valley floor even if a range at its edge makes the whole hex's spread look hilly or mountainous."""
    if len(samples) < 6:
        return False
    v = sorted(samples)
    lo = v[: max(3, int(len(v) * 0.6))]
    return lo[-1] < 400 and lo[-1] - lo[0] < 60


def dominant_cover(counts: Counter, land: int) -> int:
    """Cover id for a hex from its WorldCover class counts (land = points that are not water or no-data)."""
    if not land:
        return 0
    if round(100 * counts[50] / land) >= URBAN_MIN_PCT:  # same rounding as pct.developed
        return URBAN_ID
    best, best_n = None, 0
    for g, codes in GROUPS.items():
        n = sum(counts[c] for c in codes)
        if n > best_n:
            best, best_n = g, n
    return 0 if best is None else GROUP_ID[best]


def simplify(points: list[tuple[float, float]], min_km: float) -> list[tuple[float, float]]:
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= min_km:
            out.append(p)
    out.append(points[-1])
    return out


def clip_segment(p, q, w, h):
    """Liang–Barsky: the part of segment p→q inside [0,w]×[0,h], or None."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0), (dx, w - x0), (-dy, y0), (dy, h - y0)):
        if pk == 0:
            if qk < 0:
                return None
            continue
        t = qk / pk
        if pk < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def clip_polyline(pts, w, h) -> list[list[tuple[float, float]]]:
    """Split a polyline into the pieces that lie inside the map rectangle."""
    pieces, cur = [], []
    for p, q in zip(pts, pts[1:]):
        seg = clip_segment(p, q, w, h)
        if seg is None:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = []
            continue
        a, b = seg
        if cur and math.dist(cur[-1], a) < 1e-9:
            cur.append(b)
        else:
            if len(cur) >= 2:
                pieces.append(cur)
            cur = [a, b]
        if b != q:  # left the map inside this segment
            pieces.append(cur)
            cur = []
    if len(cur) >= 2:
        pieces.append(cur)
    return pieces


def land_runs(pts, is_land, step: float = 2.0) -> list[list[tuple[float, float]]]:
    """Split a projected polyline (densified every `step` km) into the runs whose points satisfy is_land."""
    runs, cur = [], []
    for k, (p, q) in enumerate(zip(pts, pts[1:])):
        n = max(1, math.ceil(math.dist(p, q) / step))
        for j in range(0 if k == 0 else 1, n + 1):
            t = j / n
            pt = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
            if is_land(pt):
                cur.append(pt)
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


def join_lines(lines: list[list[tuple[float, float]]], tol: float = 0.5) -> list[list[tuple[float, float]]]:
    """Greedily join polylines whose ends meet (within `tol` km), reversing pieces as needed."""
    lines = [list(l) for l in lines]
    joined = True
    while joined:
        joined = False
        for a in range(len(lines)):
            for b in range(len(lines)):
                if a == b or not lines[a] or not lines[b]:
                    continue
                la, lb = lines[a], lines[b]
                for la2, lb2 in ((la, lb), (la, lb[::-1]), (la[::-1], lb), (la[::-1], lb[::-1])):
                    if math.dist(la2[-1], lb2[0]) <= tol:
                        lines[a] = la2 + lb2[1:]
                        lines[b] = []
                        joined = True
                        break
        lines = [l for l in lines if l]
    return lines


def hex_lattice(radius: float, step: float) -> list[tuple[float, float]]:
    """Offsets of a square lattice (spacing `step`) that fall inside a pointy-top hex."""
    half_w = SQRT3 / 2 * radius
    n = int(radius // step) + 1
    out = []
    for iy in range(-n, n + 1):
        for ix in range(-n, n + 1):
            x, y = (ix + 0.5) * step, (iy + 0.5) * step
            if abs(x) <= half_w and abs(y) <= radius - abs(x) / SQRT3:
                out.append((x, y))
    return out


def majority(values: list, centre) -> object:
    """Most common value; ties go to `centre` if it is among the tied, else to the first seen."""
    counts = Counter(values)
    top = max(counts.values())
    tied = [v for v in counts if counts[v] == top]
    return centre if centre in tied else tied[0]




def fit_extent(ring_sets: list, bbox: tuple, probe: MapProjection) -> tuple[float, float, float, float]:
    """(min_x, min_y, max_x, max_y) in Albers km of the rings and the lon/lat box together (box edges sampled, since
    parallels are curves in Albers)."""
    lon0, lat0, lon1, lat1 = bbox
    pts = [(lon0 + (lon1 - lon0) * k / 64, lat) for k in range(65) for lat in (lat0, lat1)]
    pts += [(lon, lat0 + (lat1 - lat0) * k / 64) for k in range(65) for lon in (lon0, lon1)]
    pts += [p for rings in ring_sets for ring in rings for p in ring]
    xs, ys = zip(*(probe._albers(lon, lat) for lon, lat in pts))
    return min(xs), min(ys), max(xs), max(ys)


def rep_point(rings: list) -> tuple[float, float]:
    """A district's representative point: the area centroid of its largest ring (in the rings' own coordinates)."""
    def area_centroid(r):
        a = cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
            c = x0 * y1 - x1 * y0
            a += c
            cx += (x0 + x1) * c
            cy += (y0 + y1) * c
        return a / 2, (cx / (3 * a), cy / (3 * a)) if a else r[0]

    best = max((area_centroid(list(r)) for r in rings), key=lambda t: abs(t[0]))
    return best[1]


def district_cells(points: list, plates: list[str], grid: HexGrid, owner: list[int], state_plates: list[str],
                   county: list[int] | None = None, county_samples: list[list[int]] | None = None) -> list[int]:
    """One land cell per district (same order as `points`), reaching districts smaller than a hex:

    1. the district's own hex (county == k) nearest to its representative point (map km);
    2. else the nearest hex whose 7 samples include the district;
    3. else the cell under the point if its province owns it, else that province's nearest land cell;
    -1 if the province owns no land cell.
    """
    def nearest(pool, x, y):
        return min(pool, key=lambda c: math.dist(grid.center(*grid.col_row(c)), (x, y)))

    own: dict[int, list[int]] = {}
    sampled: dict[int, list[int]] = {}
    for i, c in enumerate(county or []):
        if c >= 0:
            own.setdefault(c, []).append(i)
    for i, smp in enumerate(county_samples or []):
        for k in set(smp):
            if k >= 0:
                sampled.setdefault(k, []).append(i)
    cells_of: dict[str, list[int]] = {}
    for i, o in enumerate(owner):
        if o >= 0:
            cells_of.setdefault(state_plates[o], []).append(i)
    out = []
    for k, ((x, y), plate) in enumerate(zip(points, plates)):
        if k in own:
            out.append(nearest(own[k], x, y))
            continue
        if k in sampled:
            out.append(nearest(sampled[k], x, y))
            continue
        i = grid.cell_at(x, y)
        if i >= 0 and owner[i] >= 0 and state_plates[owner[i]] == plate:
            out.append(i)
            continue
        pool = cells_of.get(plate)
        out.append(nearest(pool, x, y) if pool else -1)
    return out

def build() -> None:
    bounds = load_interim("hdx_cod_ab")
    tkgm = load_interim("tkgm_idari")
    ne = load_interim("natural_earth")
    etopo = load_interim("etopo")
    wc = load_interim("worldcover")

    states = sorted(bounds["provinces"], key=lambda s: s["plate"])
    counties = sorted(bounds["districts"], key=lambda c: c["pcode"])
    county_names, unmatched = district_names(counties, tkgm["districts"])
    print(f"    {len(counties) - len(unmatched)} of {len(counties)} district names from TKGM; unmatched: {unmatched[:10]}")

    # Projection: fit the provinces and the region's box (all of Cyprus, the Aegean islands) with a margin.
    probe = MapProjection(0, 0, 0)
    min_x, min_y, max_x, max_y = fit_extent([s["rings"] for s in states], region.BBOX, probe)
    proj = MapProjection(min_x, max_y, MARGIN_KM)
    width = max_x - min_x + 2 * MARGIN_KM
    height = max_y - min_y + 2 * MARGIN_KM
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"    grid {grid.cols}×{grid.rows} = {grid.size} hexes of {HEX_RADIUS_KM:g} km")

    def shape(rings):
        return Shape([[proj(lon, lat) for lon, lat in r] for r in rings])

    state_idx = ShapeIndex([shape(s["rings"]) for s in states], cell_km=40)
    county_idx = ShapeIndex([shape(c["rings"]) for c in counties], cell_km=20)
    foreign_idx = ShapeIndex([shape(c["rings"]) for c in ne["countries"]], cell_km=60)
    lake_idx = ShapeIndex([shape(l["rings"]) for l in ne["lakes"]], cell_km=40)

    # --- elevation statistics per hex (land samples and all samples) -----------------------------
    stats_all = [[0, 0.0, 0.0] for _ in range(grid.size)]
    stats_land = [[0, 0.0, 0.0] for _ in range(grid.size)]
    samples_land = [[] for _ in range(grid.size)]  # land altitudes, for the peak height and the valley-floor test
    below_sea = [0] * grid.size  # ETOPO samples below 0 m ...
    below_sum = [0.0] * grid.size  # ... and their altitude sum
    for lat, lon, alt in zip(etopo["lat"], etopo["lon"], etopo["alt"]):
        i = grid.cell_at(*proj(lon, lat))
        if i < 0:
            continue
        if alt < 0:
            below_sea[i] += 1
            below_sum[i] += alt
        for st in (stats_all[i], stats_land[i]) if alt >= LAND_MIN_ALT_M else (stats_all[i],):
            st[0] += 1
            st[1] += alt
            st[2] += alt * alt
        if alt >= LAND_MIN_ALT_M:
            samples_land[i].append(alt)

    def sea_share(i):
        return below_sea[i] / stats_all[i][0] if stats_all[i][0] else 0.0

    def mean_std(st):
        n, s1, s2 = st
        if not n:
            return None, None
        m = s1 / n
        return m, math.sqrt(max(0.0, s2 / n - m * m))

    # --- ownership: majority of 7 sample points --------------------------------------------------
    # The centre plus six points 60% of the way to each corner. Each point is lake, a province, foreign
    # land or other water; the majority decides (the centre breaks ties). All seven also give an
    # area-weighted district mix for lenses.
    offsets = [(0.0, 0.0)] + [
        (0.6 * HEX_RADIUS_KM * math.cos(math.radians(60 * k - 30)), 0.6 * HEX_RADIUS_KM * math.sin(math.radians(60 * k - 30)))
        for k in range(6)
    ]
    owner = [WATER] * grid.size
    water = [OCEAN] * grid.size
    for i in range(grid.size):
        cx, cy = grid.center(*grid.col_row(i))
        kinds = []
        for dx, dy in offsets:
            x, y = cx + dx, cy + dy
            if lake_idx.locate(x, y) >= 0:
                kinds.append("lake")
            elif (s := state_idx.locate(x, y)) >= 0:
                kinds.append(s)
            elif foreign_idx.locate(x, y) >= 0:
                kinds.append(FOREIGN)
            else:
                kinds.append("sea")
        land = [k for k in kinds if not isinstance(k, str)]
        m_all, _ = mean_std(stats_all[i])
        tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 or sea_share(i) >= TIDAL_SEA_SHARE)
        if len(land) * 2 > len(kinds) and not tidal:
            ours = [k for k in land if k >= 0]
            n_foreign = len(land) - len(ours)
            if len(ours) > n_foreign or (len(ours) == n_foreign and kinds[0] != FOREIGN):
                owner[i] = majority(ours, kinds[0])
            else:
                owner[i] = FOREIGN
            water[i] = LAND
        else:
            wet = [k for k in kinds if isinstance(k, str)]
            above_sea = m_all is not None and m_all > 0
            lakeish = "lake" in wet and (above_sea or majority(wet, kinds[0] if kinds[0] in wet else "lake") == "lake")
            water[i] = LAKE if lakeish else OCEAN

    # Sliver fix: HGM and Natural Earth outlines don't meet exactly, leaving water hexes on land along the borders.
    # A non-lake water hex whose ETOPO mean is above sea level becomes land if at least 4 of its neighbours are land,
    # or if it touches both Turkish and foreign land. It takes its land neighbours' majority owner.
    slivers = []
    for i in range(grid.size):
        if water[i] != OCEAN:
            continue
        m, _ = mean_std(stats_all[i])
        land_nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
        border = FOREIGN in land_nb and any(o >= 0 for o in land_nb)
        if m is not None and m > 0 and sea_share(i) < TIDAL_SEA_SHARE and (len(land_nb) >= 4 or border):
            slivers.append((i, Counter(land_nb).most_common(1)[0][0]))
    for i, o in slivers:
        owner[i], water[i] = o, LAND
    print(f"    {len(slivers)} sliver water hexes turned into land")

    # --- districts for Turkish cells -------------------------------------------------------------
    county = [-1] * grid.size
    county_samples: list[list[int]] = [[] for _ in range(grid.size)]
    for i in range(grid.size):
        if owner[i] >= 0:
            cx, cy = grid.center(*grid.col_row(i))
            county_samples[i] = [county_idx.locate(cx + dx, cy + dy) for dx, dy in offsets]
    borrowed = 0
    for i in range(grid.size):
        smp = county_samples[i]
        if smp and max(smp) < 0:
            nb = [k for j in grid.neighbours(i) if owner[j] == owner[i] for k in county_samples[j] if k >= 0]
            if nb:
                smp[0] = Counter(nb).most_common(1)[0][0]
                borrowed += 1
    county_state = [c["plate"] for c in counties]
    off_state = 0
    for i, smp in enumerate(county_samples):
        valid = [k for k in smp if k >= 0]
        if not valid:
            continue
        same = [k for k in valid if county_state[k] == states[owner[i]]["plate"]]
        pool = same or valid
        county[i] = smp[0] if smp[0] in pool else Counter(pool).most_common(1)[0][0]
        off_state += not same
    print(f"    {borrowed} hexes borrowed a neighbour's district; {off_state} have no district in their own province")
    district_cell = district_cells([proj(*rep_point(c["rings"])) for c in counties], county_state, grid, owner,
                                   [s["plate"] for s in states], county, county_samples)

    # --- elevation, water depth classes and relief -------------------------------------------------
    elev = [0] * grid.size
    relief = [FLAT] * grid.size
    elev_max = [0] * grid.size
    valley_floor = 0
    no_elev = 0
    for i in range(grid.size):
        if water[i] == LAND:
            m, sd = mean_std(stats_land[i])
            if m is None:
                m, sd = mean_std(stats_all[i])
                m = None if m is None else max(m, 0.0)
            if m is None:
                no_elev += 1
                continue
            elev[i] = round(m)
            relief[i] = classify_relief(max(m, 0.0), sd)
            if relief[i] in (HILLS, MOUNTAINS) and is_valley_floor(samples_land[i]):
                relief[i] -= 1
                valley_floor += 1
            if samples_land[i]:
                elev_max[i] = max(0, round(max(samples_land[i])))
        else:
            m, _ = mean_std(stats_all[i])
            if m is None:
                no_elev += 1
                elev[i] = -4000
            elif water[i] != LAKE and below_sea[i]:
                elev[i] = round(below_sum[i] / below_sea[i])
            else:
                elev[i] = min(round(m), 0)
            if water[i] == OCEAN:
                near_land = any(water[j] == LAND for j in grid.neighbours(i))
                water[i] = COAST if near_land or elev[i] > COAST_DEPTH_M else OCEAN
    print(f"    {no_elev} hexes without elevation samples; {valley_floor} valley-floor hexes eased one relief class")

    # --- land cover from WorldCover ----------------------------------------------------------------
    rows, legend = wc["rows"], wc["legend"]
    lon0, lat0, step, ncols, nrows = wc["lon0"], wc["lat0"], wc["step"], wc["cols"], len(wc["rows"])
    lattice = hex_lattice(HEX_RADIUS_KM, COVER_STEP_KM)
    cover = [0] * grid.size
    pct = {k: [0] * grid.size for k in PCT}
    no_cover = 0
    for i in range(grid.size):
        if owner[i] < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        counts: Counter = Counter()
        for ox, oy in lattice:
            lon, lat = proj.inverse(cx + ox, cy + oy)
            c, r = int((lon - lon0) / step), int((lat0 - lat) / step)
            if 0 <= c < ncols and 0 <= r < nrows:
                counts[rows[r][c]] += 1
        counts = Counter({legend[ch]: n for ch, n in counts.items()})
        land = sum(n for code, n in counts.items() if code not in NOT_LAND)
        cover[i] = dominant_cover(counts, land)
        if not land:
            no_cover += 1
            continue
        for k, codes in PCT.items():
            pct[k][i] = round(100 * sum(counts[c] for c in codes) / land)
    print(f"    {len(lattice)} WorldCover points per hex; {no_cover} Turkish hexes without land-cover samples")

    # --- rivers ----------------------------------------------------------------------------------
    def on_land(pt):
        c = grid.cell_at(*pt)
        return c >= 0 and water[c] == LAND

    by_river: dict[tuple, list] = {}
    for r in ne["rivers"]:
        if r["rank"] > RIVER_MAX_RANK:
            continue
        line = [proj(lon, lat) for lon, lat in r["line"]]
        if (r.get("featurecla") or "").startswith("Lake Centerline"):
            parts = [run for p in clip_polyline(line, width, height) for run in land_runs(p, on_land)]
        else:
            parts = clip_polyline(line, width, height)
        by_river.setdefault((river_name(r["name"]), int(r["rank"])), []).extend(parts)
    rivers = []
    for (name, rank), parts in by_river.items():
        for piece in join_lines(parts):
            if sum(math.dist(a, b) for a, b in zip(piece, piece[1:])) < 1.0:
                continue
            pts = simplify(piece, 2.0)
            if len(pts) >= 2:
                rivers.append({"name": name, "rank": rank, "pts": [round(v, 1) for p in pts for v in p]})

    cover_table = [{"id": 0, "key": "none", "name": "Yok", "rule": "Su, komşu ülke karası ya da WorldCover kara noktası olmayan altıgen."}] + [
        {"id": cid, "key": key, "name": name, "color": color, "worldcover": codes, "rule": rule}
        for cid, key, name, color, codes, rule in COVER
    ]
    tables = {
        "water": WATER_TABLE,
        "relief": RELIEF_TABLE,
        "cover": cover_table,
        "notes": {"water": WATER_NOTE, "relief": RELIEF_NOTE, "cover": COVER_NOTE},
    }
    states_out = [{"fips": s["plate"], "abbr": s["plate"], "name": s["name"]} for s in states]
    write_web(
        "world.json",
        {
            "version": 2,
            "grid": grid.to_dict(),
            "width": round(width, 1),
            "height": round(height, 1),
            "margin": MARGIN_KM,
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "elev": elev,
            "elev_max": elev_max,
            "water": water,
            "relief": relief,
            "cover": cover,
            "pct": pct,
            "tables": tables,
            "states": states_out,
            "counties": [{"geoid": c["pcode"], "name": n} for c, n in zip(counties, county_names)],
            "rivers": rivers,
        },
    )
    save_interim(
        "_world",
        {
            "grid": grid.to_dict(),
            "projection": proj.to_dict(),
            "owner": owner,
            "county": county,
            "county_samples": county_samples,
            "district_cell": district_cell,
            "names_unmatched": [{"plate": pl, "name": n} for pl, n in unmatched],
            "states": [s["plate"] for s in states],
            "counties": [c["pcode"] for c in counties],
            "water": water,
            "cover": cover,
            "pct": pct,
        },
    )


def check(web_dir: Path) -> list[tuple[str, str]]:
    """Provinces own land, districts are sampled, and the relief/cover mix (see docs/DATA_CONTRACTS.md)."""
    import json

    from ..core.paths import INTERIM

    path = web_dir / "world.json"
    if not path.exists():
        return [("NOTE", "world.json missing")]
    w = json.loads(path.read_text())
    if not isinstance(w.get("states"), list) or not isinstance(w.get("owner"), list):
        return [("NOTE", "world.json without states/owner: not a Türkiye world")]
    out = []
    n_states = len(w["states"])
    owned = Counter(o for o in w["owner"] if isinstance(o, int) and o >= 0)
    empty = [w["states"][k]["name"] for k in range(n_states) if not owned.get(k)]
    out.append(("FAIL", f"provinces without a land hex: {empty}") if empty else ("PASS", f"all {n_states} provinces own land hexes"))
    counties = w.get("counties") or []
    held = set(c for c in (w.get("county") or []) if isinstance(c, int) and c >= 0)
    out.append(("NOTE", f"{len(counties) - len(held)} of {len(counties)} districts own no hex (smaller than a hex)"))
    wi = INTERIM / "_world.json"
    if wi.exists() and web_dir.resolve() == (INTERIM.parent.parent / "web" / "data").resolve():
        data = json.loads(wi.read_text())["data"]
        sampled = {k for smp in data.get("county_samples") or [] for k in smp if k >= 0}
        cells = data.get("district_cell") or []
        lost = [counties[k]["name"] for k in range(len(counties)) if k >= len(cells) or cells[k] < 0]
        out.append(("FAIL", f"districts without a cell: {lost[:20]}") if lost
                   else ("PASS", f"every district has a cell (district_cell)"))
        um = data.get("names_unmatched") or []
        out.append(("WARN", f"{len(um)} district names not found in TKGM, HDX spelling used: {um[:10]}") if um
                   else ("PASS", "all district names from TKGM"))
        county_of = w.get("county") or []
        astray = [counties[k]["name"] for k in held if k < len(cells) and cells[k] >= 0 and county_of[cells[k]] != k]
        out.append(("FAIL", f"districts owning hexes whose district_cell is another district's: {astray[:20]}") if astray
                   else ("PASS", "every district that owns hexes has its district_cell on one of them"))
        unsampled = [counties[k]["name"] for k in range(len(counties)) if k not in sampled]
        out.append(("NOTE", f"{len(unsampled)} districts in no hex sample, reached through district_cell only: {unsampled[:20]}"))
    land = [k for k, o in enumerate(w["owner"]) if isinstance(o, int) and o >= 0]
    rel = Counter(w["relief"][k] for k in land) if isinstance(w.get("relief"), list) else {}
    cov = Counter(w["cover"][k] for k in land) if isinstance(w.get("cover"), list) else {}
    names_r = {t["id"]: t["name"] for t in w.get("tables", {}).get("relief", [])}
    names_c = {t["id"]: t["name"] for t in w.get("tables", {}).get("cover", [])}
    out.append(("NOTE", f"{len(land)} land hexes; relief {{{', '.join(f'{names_r.get(k, k)}: {v}' for k, v in sorted(rel.items()))}}}"))
    out.append(("NOTE", f"cover {{{', '.join(f'{names_c.get(k, k)}: {v}' for k, v in sorted(cov.items()))}}}"))
    return out
