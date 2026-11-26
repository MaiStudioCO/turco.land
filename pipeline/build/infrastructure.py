"""Tile improvements: roads and rail rasterised onto hex links, plus airports (DHMİ) and ports (UAB) as sites.

Roads and rail are Natural Earth 1:10m line work drawn between hex centres (map art, not statistics). Airports and
harbour-master areas are placed in their districts (core/places_tr.py) on the district's most built-up hex (airports)
or its coastal hex (ports).
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.places_tr import AIRPORT_DISTRICT, PORT_DISTRICT, airport_key
from ..core.provinces import tr_key
from ..core.store import load_interim, write_web
from .places import urban_cells

REQUIRES = ["_world", "world.json", "natural_earth_roads", "dhmi", "uab_limanlar", "cities.json", "hdx_cod_ab"]
PRODUCES = ["infrastructure.json"]

SAMPLE_KM = 2.0
MAJOR_MAX_SCALERANK = 7
RAIL_MAX_SCALERANK = 7
RAIL_MAIN_SCALERANK = 5
ROAD_CLASSES = [{"id": "otoyol", "name": "Otoyol"}, {"id": "devlet", "name": "Devlet yolu"}]
RAIL_TIERS = [{"id": "ana", "name": "Ana hat"}, {"id": "ikincil", "name": "İkincil hat"}]
HUBS = {"L": "Büyük havalimanı (10 milyon+ yolcu)", "M": "Orta (2-10 milyon)", "S": "Küçük (0,5-2 milyon)",
        "N": "0,5 milyondan az yolcu"}
RULES = {
    "roads": "Natural Earth 1:10m yolları: otoyollar (expressway) ve ölçek sırası 7 ve altı ana yollar; Türkiye "
             "karasına değen ve komşu ülke karasına girmeyen altıgen bağlantıları. Haritada süs olarak çizilir.",
    "rail": "Natural Earth 1:10m demir yolları: ölçek sırası 5 ve altı ana hat, 6-7 ikincil hat.",
    "airports": "DHMİ 2025 yıl sonu istatistiklerinde yolcusu olan her havalimanı, bulunduğu ilçenin en yoğun "
                "yapılaşmış altıgeninde (konumlar elle eşlenmiştir).",
    "ports": "UAB 2025 liman başkanlıkları: her başkanlık bir kıyı bölgesidir, tek bir liman değil; bulunduğu ilçenin "
             "denize komşu altıgeninde gösterilir. Tonaj yurt dışı, kabotaj ve transit toplamıdır.",
}


def _axial(grid: HexGrid, cell: int) -> tuple[int, int]:
    col, row = grid.col_row(cell)
    return col - (row - (row & 1)) // 2, row


def _from_axial(grid: HexGrid, q: int, r: int) -> int:
    col = q + (r - (r & 1)) // 2
    if 0 <= col < grid.cols and 0 <= r < grid.rows:
        return grid.index(col, r)
    return -1


def hex_distance(grid: HexGrid, a: int, b: int) -> int:
    (q1, r1), (q2, r2) = _axial(grid, a), _axial(grid, b)
    return (abs(q1 - q2) + abs(r1 - r2) + abs((q1 + r1) - (q2 + r2))) // 2


def hex_walk(grid: HexGrid, a: int, b: int) -> list[int]:
    """Cells on the hex line from a to b, both included (cube lerp with a tiny nudge to break ties)."""
    n = hex_distance(grid, a, b)
    if n <= 1:
        return [a, b] if a != b else [a]
    (q1, r1), (q2, r2) = _axial(grid, a), _axial(grid, b)
    out = []
    for i in range(n + 1):
        t = i / n
        x = q1 + (q2 - q1) * t + 1e-6
        z = r1 + (r2 - r1) * t + 1e-6
        y = -x - z
        rx, ry, rz = round(x), round(y), round(z)
        dx, dy, dz = abs(rx - x), abs(ry - y), abs(rz - z)
        if dx > dy and dx > dz:
            rx = -ry - rz
        elif dy <= dz:
            rz = -rx - ry
        c = _from_axial(grid, rx, rz)
        if c >= 0 and (not out or out[-1] != c):
            out.append(c)
    return out


def sample_cells(grid: HexGrid, pts: list[tuple[float, float]], keep=None) -> list[list[int]]:
    """Runs of distinct consecutive cells along a projected line, sampled every SAMPLE_KM. `keep(x, y)` False
    breaks the run (the sample is dropped)."""
    runs, run = [], []

    def add(x, y):
        nonlocal run
        if keep is not None and not keep(x, y):
            if len(run) > 1:
                runs.append(run)
            run = []
            return
        c = grid.cell_at(x, y)
        if c < 0:
            return
        if not run or run[-1] != c:
            run.append(c)

    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        steps = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / SAMPLE_KM))
        for i in range(steps):
            t = i / steps
            add(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
    if pts:
        add(*pts[-1])
    if len(run) > 1:
        runs.append(run)
    return runs


def straighten(grid: HexGrid, run: list[int]) -> list[int]:
    """Drop detour cells: where the cells before and after a cell are neighbours themselves, the line only clipped
    that cell's corner. Without this, a road running along a row boundary zigzags between two rows."""
    out = []
    for c in run:
        while len(out) >= 2 and c in grid.neighbours(out[-2]):
            out.pop()
        if not out or out[-1] != c:
            out.append(c)
    return out


def links_of(grid: HexGrid, run: list[int]) -> list[tuple[int, int]]:
    out = []
    run = straighten(grid, [c for path in ([run[0]], *(hex_walk(grid, a, b)[1:] for a, b in zip(run, run[1:])))
                            for c in path])
    for a, b in zip(run, run[1:]):
        path = hex_walk(grid, a, b)
        for u, v in zip(path, path[1:]):
            if u != v:
                out.append((u, v) if u < v else (v, u))
    return out




def road_class(f: dict) -> int | None:
    if f.get("expressway") == 1:
        return 0
    sr = f.get("scalerank") if f.get("scalerank") is not None else 99
    if sr <= MAJOR_MAX_SCALERANK and f.get("type") in ("Major Highway", "Secondary Highway", "Road", "Beltway"):
        return 1
    return None


def route_name(f: dict) -> str | None:
    local = (f.get("local") or "").strip()
    if re.fullmatch(r"\d+", local):  # a bare number: Turkish O-roads have 1–2 digits (O-3), D-roads 3 (D-100)
        return f"{'O' if len(local) <= 2 else 'D'}-{local}"
    if re.fullmatch(r"O-?\d+", local):
        return local if "-" in local else f"O-{local[1:]}"
    label = (f.get("label") or "").strip()
    return label or None


def _route_key(name: str) -> tuple:
    digits = "".join(ch for ch in name if ch.isdigit())
    return (0 if name.startswith("O") else 1, int(digits) if digits else 999, name)


def build_roads(grid, proj, owner, roads):
    cls_of: dict = defaultdict(lambda: 9)
    names: dict = defaultdict(Counter)
    for f in roads:
        cls = road_class(f)
        if cls is None:
            continue
        name = route_name(f)
        for line in f["lines"]:
            for run in sample_cells(grid, [proj(lon, lat) for lon, lat in line]):
                for a, b in links_of(grid, run):
                    if (owner[a] < 0 and owner[b] < 0) or owner[a] == -2 or owner[b] == -2:
                        continue
                    if cls < cls_of[(a, b)]:
                        cls_of[(a, b)] = cls
                        names[(a, b)].clear()
                    if cls == cls_of[(a, b)] and name:
                        names[(a, b)][name] += 1
    return [[a, b, c, min(names[(a, b)], key=_route_key) if names[(a, b)] else None]
            for (a, b), c in sorted(cls_of.items())]


def build_rail(grid, proj, owner, rail):
    tier_of: dict = {}
    for f in rail:
        sr = f["scalerank"] if f["scalerank"] is not None else 99
        if sr > RAIL_MAX_SCALERANK:
            continue
        tier = 0 if sr <= RAIL_MAIN_SCALERANK else 1
        for line in f["lines"]:
            for run in sample_cells(grid, [proj(lon, lat) for lon, lat in line]):
                for a, b in links_of(grid, run):
                    if owner[a] == -2 or owner[b] == -2 or (owner[a] < 0 and owner[b] < 0):
                        continue
                    tier_of[(a, b)] = min(tier, tier_of.get((a, b), 9))
    return [[a, b, t] for (a, b), t in sorted(tier_of.items())]


def hub_of(passengers: int) -> str:
    return "L" if passengers >= 10_000_000 else "M" if passengers >= 2_000_000 else "S" if passengers >= 500_000 else "N"


def coastal_cell(own: list[int], fallback: int, water: list[int], grid: HexGrid) -> int:
    """The district's land cell that touches the sea (most sea neighbours), else `fallback`."""
    best = None
    for c in own:
        sea = sum(1 for n in grid.neighbours(c) if water[n] in (1, 2))
        if sea and (best is None or sea > best[0]):
            best = (sea, c)
    return best[1] if best else fallback


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", tr_key(name)).strip("-") or tr_key(name)


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    wi = load_interim("_world")
    grid = HexGrid(**world["grid"])
    proj = MapProjection(**wi["projection"])
    owner, water = world["owner"], world["water"]
    ne = load_interim("natural_earth_roads")
    roads = build_roads(grid, proj, owner, ne["roads"])
    rail = build_rail(grid, proj, owner, ne["rail"])

    plates = [s["fips"] for s in world["states"]]
    hdx = {d["pcode"]: d["plate"] for d in load_interim("hdx_cod_ab")["districts"]}
    plate_of = [hdx[p] for p in wi["counties"]]
    index = {(p, tr_key(c["name"])): k for k, (c, p) in enumerate(zip(world["counties"], plate_of))}
    urban = urban_cells(world["county"], world["pct"]["developed"], wi["district_cell"], len(world["counties"]))
    own: dict[int, list[int]] = defaultdict(list)
    for i, k in enumerate(world["county"]):
        if k >= 0:
            own[k].append(i)
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    city_of = {g: c["id"] for c in cities if c["kind"] == "city" for g in c["counties"]}

    def site(table_value, coastal=False):
        plate, district = table_value
        k = index[(plate, tr_key(district))]
        cell = coastal_cell(own[k], urban[k], water, grid) if coastal else urban[k]
        x, y = grid.center(*grid.col_row(cell))
        geoid = world["counties"][k]["geoid"]
        return {"x": round(x, 1), "y": round(y, 1), "cell": cell, "county": geoid,
                "city": city_of.get(geoid), "state": plate}

    dh = load_interim("dhmi")
    airports = []
    for a in dh["airports"]:
        if not a["passengers"]:
            continue
        key = airport_key(a["name"])
        airports.append({"id": _slug(key), "name": key, "private": a["private"], "hub": hub_of(a["passengers"]),
                         "passengers": a["passengers"], "passengers_prev": a["passengers_prev"],
                         "cargo_t": a["cargo_t"], "movements": a["movements"], "year": dh["year"],
                         **site(AIRPORT_DISTRICT[key])})
    airports.sort(key=lambda a: -a["passengers"])
    ua = load_interim("uab_limanlar")
    ports = sorted(({"id": _slug(p["name"]), "name": p["name"], "type": "coastal", "tons": p["tons"],
                     "international": p["international"], "cabotage": p["cabotage"], "transit": p["transit"],
                     "year": ua["year"], **site(PORT_DISTRICT[p["name"]], coastal=True)} for p in ua["ports"]),
                   key=lambda p: -p["tons"])
    for r, p in enumerate(ports, 1):
        p["rank"] = r
    print(f"    {len(roads)} road links, {len(rail)} rail links, {len(airports)} airports, {len(ports)} ports")
    write_web("infrastructure.json", {
        "version": 1,
        "vintage": {"roads": ne.get("vintage", "Natural Earth"), "rail": ne.get("vintage", "Natural Earth"),
                    "airports": f"DHMİ {dh['year']} yıl sonu", "ports": f"UAB {ua['year']} Ocak-Aralık"},
        "sources": ["natural_earth_roads", "dhmi", "uab_limanlar"],
        "rules": RULES, "road_classes": ROAD_CLASSES, "rail_tiers": RAIL_TIERS, "hubs": HUBS,
        "roads": roads, "rail": rail, "ports": ports, "airports": airports,
    })


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = Path(web_dir) / "infrastructure.json"
    if not p.exists():
        return [("NOTE", "infrastructure.json missing")]
    d = json.loads(p.read_text())
    wp = Path(web_dir) / "world.json"
    if not wp.exists():
        return [("NOTE", "infrastructure.json: no world.json to check against")]
    w = json.loads(wp.read_text())
    grid = HexGrid(**w["grid"])
    bad = [l for l in d.get("roads", []) + d.get("rail", []) if l[1] not in grid.neighbours(l[0])]
    off = [s["name"] for s in d.get("airports", []) + d.get("ports", []) if w["owner"][s["cell"]] < 0]
    out = [("FAIL", f"infrastructure.json: {len(bad)} links join non-neighbours") if bad else
           ("PASS", f"infrastructure.json: {len(d['roads'])} road and {len(d['rail'])} rail links join neighbours")]
    out.append(("FAIL", f"infrastructure.json: sites off land: {off}") if off else
               ("PASS", f"infrastructure.json: {len(d['airports'])} airports and {len(d['ports'])} ports on land"))
    return out
