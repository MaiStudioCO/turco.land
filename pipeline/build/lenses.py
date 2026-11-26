"""Lenses (mercekler, lenses.json): one value per hex for each map colouring.

* District lenses — density (TÜİK 2025 population ÷ the district's area from its HDX rings, measured in the
  equal-area map projection) and growth (2024→2025). A hex takes the mean over its sample points' districts
  (area-weighted for density; population-weighted for growth); a district too small to hold a sample point adds its
  people to the hex at its district_cell.
* Province lenses (the same value on every hex of a province; their note says "il düzeyinde") — median age,
  65+ share, household size, people registered in another province, net migration rate, GDP per person, university
  graduates.
* Land lenses — forest, farmland (crop) and built-up shares of the hex (ESA WorldCover).
* Earthquakes — epicentres of M ≥ 5 since 1900 within 50 km of the hex centre (USGS): a count, not a hazard map.
"""

from __future__ import annotations

import json
import math
from collections import Counter

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web

REQUIRES = ["_world", "world.json", "hdx_cod_ab", "tuik_adnks_ilce", "tuik_adnks_yas", "tuik_il_gsyh", "tuik_nip",
            "citizens.json", "earthquakes.json"]
PRODUCES = ["lenses.json"]

GROUPS = [
    {"id": "nufus", "name": "Nüfus"},
    {"id": "refah", "name": "Refah"},
    {"id": "bilgi", "name": "Bilim ve eğitim"},
    {"id": "cografya", "name": "Coğrafya"},
    {"id": "deprem", "name": "Deprem"},
]
QUAKE_KM, QUAKE_MAG = 50.0, 5.0
PROVINCE_NOTE = "İl düzeyinde: ilin her altıgeni aynı değeri gösterir."
GDP_PC_NOTE = (" Nüfus, ADNKS'nin yıl sonu (31 Aralık) nüfusudur; TÜİK'in yayımladığı kişi başına GSYH yıllık ortalama"
               " nüfusu kullandığı için rakamlar biraz farklıdır.")
DOMAIN_NOTE = " Renkler altıgenlerin %2–%98 aralığını kapsar; dışındaki değerler uç renklerle çizilir."
DIVERGING = ["#2b5c8a", "#6f9fc8", "#c9dbe8", "#f3d9c4", "#d9805a", "#9a3324"]


# --- helpers -----------------------------------------------------------------------------------------------------

def nice(v: float, up: bool) -> float:
    """v rounded outward (up or down) to 2 significant digits."""
    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float] | None:
    """[2nd, 98th] percentile of the non-null hex values, rounded outward; positive values only on a log scale."""
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return None
    lo, hi = vals[int(0.02 * (len(vals) - 1))], vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    return [lo, hi] if hi > lo else [lo, nice(vals[-1], True)]


def symmetric_domain(values: list) -> list[float] | None:
    d = percentile_domain(values, False)
    if d is None:
        return None
    m = max(abs(d[0]), abs(d[1]))
    return [-m, m]


def district_area_km2(rings: list, proj: MapProjection) -> float:
    """Area of a district's rings (lon/lat) in the equal-area map projection; inner rings (holes) subtract under the
    even-odd rule HDX polygons follow, so each ring adds |area| if it lies inside an even number of others."""
    pts = [[proj(lon, lat) for lon, lat in r] for r in rings if len(r) >= 3]
    areas = [abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]))) / 2 for r in pts]
    total = 0.0
    for k, r in enumerate(pts):
        x, y = r[0]
        depth = sum(1 for j, o in enumerate(pts) if j != k and _inside(o, x, y))
        total += -areas[k] if depth % 2 else areas[k]
    return total


def _inside(ring, x, y) -> bool:
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def province_values(owner: list[int], plates: list[str], by_plate: dict[str, float | None]) -> list:
    """The province's value on each of its hexes; water and provinces without a value stay null."""
    return [by_plate.get(plates[o]) if o >= 0 else None for o in owner]


def latest(series: dict | None):
    """(year, value) of the latest year in a {year: value} series, or (None, None)."""
    if not series:
        return None, None
    y = max(series, key=int)
    return int(y), series[y]


def gdp_per_capita(gsyh: dict, population: dict) -> tuple[dict[str, float], int | None]:
    """plate → GDP ÷ population for the latest year both tables have."""
    years = {int(y) for p in gsyh.values() for y in p} & {int(y) for p in population.values() for y in p}
    if not years:
        return {}, None
    y = str(max(years))
    out = {}
    for plate, rows in gsyh.items():
        g = (rows.get(y) or {}).get("B1GQ")
        n = (population.get(plate) or {}).get(y)
        if g and n:
            out[plate] = round(g / n)
    return out, int(y)


def quake_counts(events: list[tuple[float, float, float]], grid: HexGrid, owner: list[int],
                 radius_km: float = QUAKE_KM, min_mag: float = QUAKE_MAG) -> list:
    """Per land hex: epicentres of magnitude ≥ min_mag within radius_km of its centre (x, y, mag in map km)."""
    big = [(x, y) for x, y, m in events if m >= min_mag]
    cell = radius_km * 2
    buckets: dict[tuple[int, int], list] = {}
    for x, y in big:
        buckets.setdefault((int(x // cell), int(y // cell)), []).append((x, y))
    out: list = [None] * grid.size
    r2 = radius_km * radius_km
    for i, o in enumerate(owner):
        if o < 0:
            continue
        cx, cy = grid.center(*grid.col_row(i))
        bx, by = int(cx // cell), int(cy // cell)
        out[i] = sum(1 for gx in (bx - 1, bx, bx + 1) for gy in (by - 1, by, by + 1)
                     for x, y in buckets.get((gx, gy), ()) if (x - cx) ** 2 + (y - cy) ** 2 <= r2)
    return out


# --- district statistics (shared with counties.py) ---------------------------------------------------------------

def district_stats(world_i: dict, wj: dict) -> list[dict]:
    """Per world.json district, in order: {pop, pop_prev, area_km2}."""
    from .places import match_tuik_districts

    proj = MapProjection(**world_i["projection"])
    hdx = {d["pcode"]: d for d in load_interim("hdx_cod_ab")["districts"]}
    plate_of = [hdx[c["geoid"]]["plate"] for c in wj["counties"]]
    tuik = load_interim("tuik_adnks_ilce")
    matched, _ = match_tuik_districts(tuik["districts"], wj["counties"], plate_of)
    out = [{"pop": None, "pop_prev": None, "area_km2": district_area_km2(hdx[c["geoid"]]["rings"], proj)}
           for c in wj["counties"]]
    for d in tuik["districts"]:
        k = matched.get(d["code"])
        if k is not None:
            out[k]["pop"], out[k]["pop_prev"] = d["total"], d["total_prev"]
    return out


def district_lenses(world_i: dict, stats: list[dict], grid: HexGrid) -> tuple[list, list]:
    """(density, growth) per hex from the district statistics (see the module docstring)."""
    samples, owner = world_i["county_samples"], world_i["owner"]
    hits = Counter(k for s in samples for k in s if k >= 0)
    extra: dict[int, int] = {}
    for k, cell in enumerate(world_i["district_cell"]):
        if not hits[k] and cell is not None and cell >= 0 and stats[k]["pop"]:
            extra[cell] = extra.get(cell, 0) + stats[k]["pop"]
    dens_k = [s["pop"] / s["area_km2"] if s["pop"] is not None and s["area_km2"] > 0 else None for s in stats]
    grow_k = [s["pop"] / s["pop_prev"] - 1 if s["pop"] and s["pop_prev"] else None for s in stats]
    hex_area = 1.5 * math.sqrt(3) * grid.radius ** 2
    density, growth = [None] * grid.size, [None] * grid.size
    for i, smp in enumerate(samples):
        if owner[i] < 0 or not smp:
            continue
        land = [k for k in smp if k >= 0]
        dvals = [dens_k[k] for k in land if dens_k[k] is not None]
        if dvals:
            add = extra.get(i, 0) / (hex_area * len(land) / len(smp))
            density[i] = round(sum(dvals) / len(dvals) + add, 2)
        w = [(grow_k[k], dens_k[k]) for k in land if grow_k[k] is not None and dens_k[k]]
        if w and sum(d for _, d in w):
            growth[i] = round(sum(g * d for g, d in w) / sum(d for _, d in w), 4)
    return density, growth


# --- lens definitions --------------------------------------------------------------------------------------------

def _lens(id, group, name, icon, emoji, unit, fmt, scale, ramp, higher_is, source, description, values, note=None):
    out = {"id": id, "group": group, "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt,
           "scale": scale, "ramp": ramp, "higher_is": higher_is, "source": source, "description": description,
           "values": values}
    if note:
        out["note"] = note
    return out


def make_lenses(world_i: dict, wj: dict, stats: list[dict], nip: dict, citizens: dict, gsyh: dict,
                population: dict, quakes: list[tuple[float, float, float]]) -> dict:
    grid = HexGrid(**world_i["grid"])
    owner = world_i["owner"]
    plates = [s["fips"] for s in wj["states"]]
    density, growth = district_lenses(world_i, stats, grid)
    cz = citizens.get("cities") or {}

    def share(plate, row, key):
        r = (cz.get(plate) or {}).get(row)
        if not r or not r.get("total") or r["counts"].get(key) is None:
            return None
        return round(r["counts"][key] / r["total"], 4)

    def nip_latest(key, field=None):
        out = {}
        for plate, series in (nip.get(key) or {}).items():
            _, v = latest(series)
            out[plate] = (v or {}).get(field) if field else v
        return out

    prov = lambda by: province_values(owner, plates, by)  # noqa: E731
    gdp_pc, gdp_year = gdp_per_capita(gsyh, population)
    pct, cover = world_i.get("pct") or {}, world_i.get("cover") or [1] * grid.size
    land = lambda key: [round(pct[key][i] / 100, 2) if owner[i] >= 0 and cover[i] else None  # noqa: E731
                        for i in range(grid.size)]
    lenses = [
        _lens("density", "nufus", "Nüfus yoğunluğu", "l-people", "👥", "kişi / km²", "int", "log",
              ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"], "neutral", "tuik_adnks_ilce",
              "Km² başına nüfus: her ilçenin 2025 ADNKS nüfusu, HDX sınırlarından eşit alanlı izdüşümde ölçülen ilçe "
              "alanına bölünür; altıgen, içindeki ilçelerin alan ağırlıklı ortalamasını gösterir.", density),
        _lens("growth", "nufus", "Nüfus artışı", "l-density", "📈", "2024–2025 yıllık değişim", "pct", "linear",
              DIVERGING, "neutral", "tuik_adnks_ilce",
              "İlçe nüfusunun 2024'ten 2025'e yüzde değişimi (ADNKS); altıgende nüfus ağırlıklı.", growth),
        _lens("age", "nufus", "Ortanca yaş", "l-age", "🎂", "yıl", "years", "linear",
              ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"], "neutral", "tuik_nip",
              "İl nüfusunun ortanca yaşı (TÜİK NIP).", prov(nip_latest("median_age", "T")), PROVINCE_NOTE),
        _lens("elder", "nufus", "65 yaş ve üstü", "l-age", "👴", "nüfus içindeki payı", "pct", "linear",
              ["#1c1028", "#3e2457", "#6b3f7f", "#a06496", "#d295a7", "#f6d5cf"], "neutral", "tuik_adnks_yas",
              "65 yaş ve üstündekilerin il nüfusu içindeki payı (ADNKS).",
              prov({p: share(p, "age", "elder") for p in plates}), PROVINCE_NOTE),
        _lens("household", "nufus", "Hanehalkı büyüklüğü", "l-homeownership", "🏠", "kişi", "float", "linear",
              ["#1c1a05", "#45410f", "#76701d", "#a8a033", "#d4ce62", "#f8f6c4"], "neutral", "tuik_nip",
              "Hanehalkı başına ortalama kişi sayısı (TÜİK NIP).", prov(nip_latest("household")), PROVINCE_NOTE),
        _lens("born_elsewhere", "nufus", "Başka ile kayıtlı", "l-foreign-born", "🧳", "nüfus içindeki payı", "pct",
              "linear", ["#0b0405", "#382a54", "#395d9c", "#3497a9", "#60ceac", "#def5e5"], "neutral",
              "tuik_kayitli_il",
              "Nüfus kütüğü başka bir ilde olan il sakinlerinin payı (ADNKS). Kütük ili doğum yeri değildir: çoğu "
              "zaman baba tarafının memleketidir.", prov({p: share(p, "nativity", "other_province") for p in plates}),
              PROVINCE_NOTE),
        _lens("migration", "nufus", "Net göç hızı", "l-commute", "🚚", "‰", "float", "linear", DIVERGING, "neutral",
              "tuik_nip", "İlin aldığı ve verdiği iç göç farkının nüfusa oranı, binde (TÜİK NIP).",
              prov(nip_latest("migration", "rate")), PROVINCE_NOTE),
        _lens("gdp_pc", "refah", "Kişi başına GSYH", "l-income", "💰", "₺ / kişi", "try", "log",
              ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"], "good", "tuik_il_gsyh",
              f"İl GSYH'si ({gdp_year}, cari fiyatlarla) ÷ aynı yılın il nüfusu.", prov(gdp_pc), PROVINCE_NOTE + GDP_PC_NOTE),
        _lens("university", "bilgi", "Yükseköğretim", "l-degrees", "🎓", "yetişkinlerin payı", "pct", "linear",
              ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"], "good", "tuik_egitim",
              "15 yaş ve üstü nüfusta yükseköğretim (ön lisans ve üstü) mezunlarının payı.",
              prov({p: ((cz.get(p) or {}).get("education") or {}).get("university_plus") for p in plates}),
              PROVINCE_NOTE),
        _lens("forest", "cografya", "Orman", "l-forest", "🌲", "arazinin payı", "pct", "linear",
              ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"], "neutral", "worldcover",
              "Altıgenin ağaçlarla kaplı arazi payı (ESA WorldCover).", land("forest")),
        _lens("farmland", "cografya", "Tarım arazisi", "l-farmland", "🚜", "arazinin payı", "pct", "linear",
              ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"], "neutral", "worldcover",
              "Altıgenin ekili tarım arazisi payı (ESA WorldCover; mera sayılmaz).", land("crop")),
        _lens("developed", "cografya", "Yapılaşma", "l-developed", "🏙️", "arazinin payı", "pct", "linear",
              ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"], "neutral", "worldcover",
              "Altıgenin yapılaşmış arazi payı (ESA WorldCover).", land("developed")),
        _lens("earthquakes", "deprem", "Depremler", "l-disasters", "🌋",
              f"deprem ({QUAKE_KM:.0f} km içinde, M ≥ {QUAKE_MAG:.0f})", "int", "linear",
              ["#14161f", "#2e2a4a", "#5b3466", "#93405f", "#cf6a4a", "#f4b860"], "neutral", "usgs_deprem",
              f"1900'den bu yana altıgenin merkezine {QUAKE_KM:.0f} km uzaklıktaki {QUAKE_MAG:.0f} ve üzeri "
              "büyüklükteki depremlerin dış merkez sayısı (USGS).", quake_counts(quakes, grid, owner),
              "Dış merkez sayısıdır, deprem tehlikesi haritası değildir. Resmî tehlike için AFAD Türkiye Deprem "
              "Tehlike Haritası'na bakın."),
    ]
    for lens in lenses:
        lens["domain"] = (symmetric_domain(lens["values"]) if lens["ramp"] is DIVERGING
                          else percentile_domain(lens["values"], lens["scale"] == "log"))
        lens["description"] += DOMAIN_NOTE
    groups = [g for g in GROUPS if any(l["group"] == g["id"] for l in lenses)]
    return {"groups": groups, "lenses": lenses}


def build() -> None:
    world_i = load_interim("_world")
    wj = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    citizens = json.loads((WEB_DATA / "citizens.json").read_text(encoding="utf-8"))
    eq = json.loads((WEB_DATA / "earthquakes.json").read_text(encoding="utf-8"))["events"]
    cols = eq["columns"]
    quakes = [(r[cols.index("x")], r[cols.index("y")], r[cols.index("mag")]) for r in eq["rows"]]
    stats = district_stats(world_i, wj)
    pop = load_interim_payload("tuik_adnks_ilce")
    doc = make_lenses(world_i, wj, stats, load_interim("tuik_nip"), citizens, load_interim("tuik_il_gsyh")["provinces"],
                      load_interim("tuik_adnks_yas")["population"], quakes)
    write_web("lenses.json", {"vintage": pop.get("vintage") or "", **doc})
    print("    " + ", ".join(f"{l['id']} {sum(v is not None for v in l['values'])}" for l in doc["lenses"]))
