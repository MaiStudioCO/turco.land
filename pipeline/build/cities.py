"""Cities (one per province, at the provincial capital), district towns, and nation.json.

A city is a province seen through its centre: the banner sits on the capital district's most built-up hex, the
footprint covers the metro districts (places.py), and the figures are the whole province's (`scope: "province"`):
TÜİK population, TÜİK provincial GDP, SGK insured workers. `city_population` is the summed ilçe-merkezi population
of the metro districts. Towns are large district centres outside every metro: name and population only.
"""

from __future__ import annotations

import math

from ..core.hexgrid import HexGrid
from ..core.provinces import METROPOLITAN, NAME
from ..core.store import load_interim, write_web
from .economy import GDP_INDUSTRIES, INDUSTRIES, YIELDS, economy

REQUIRES = ["_world", "world.json", "hdx_cod_ab", "tuik_adnks_yas", "tuik_adnks_ilce", "tuik_il_gsyh", "sgk_yillik",
            "tuik_nip"]
PRODUCES = ["cities.json", "nation.json"]

CAPITAL_PLATE = "06"
PEERS = 5
GROWTH_SPAN = 5
RANK_KEYS = ["population", "gdp", "gdp_per_capita", "growth"] + [y["key"] for y in YIELDS]


def _interim(name: str):
    try:
        return load_interim(name)
    except FileNotFoundError:
        print(f"    ! {name} not processed: its fields stay null")
        return None


def ring_search(grid: HexGrid, start: int, max_rings: int):
    seen, frontier = {start}, [start]
    yield 0, start
    for ring in range(1, max_rings + 1):
        nxt = []
        for c in frontier:
            for n in grid.neighbours(c):
                if n not in seen:
                    seen.add(n)
                    nxt.append(n)
                    yield ring, n
        frontier = nxt


def free_cell(grid: HexGrid, owner: list[int], taken: set, cell: int, state: int, max_rings: int = 2) -> int:
    """`cell` if free, else the nearest untaken land cell of the same province within `max_rings`."""
    x, y = grid.center(*grid.col_row(cell))
    best = None
    for _, c in ring_search(grid, cell, max_rings):
        if owner[c] != state or c in taken:
            continue
        score = math.dist(grid.center(*grid.col_row(c)), (x, y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else cell


def add_ranks(cities: list[dict]) -> None:
    """ranks among kind == "city" only (1 = highest; null where the value is null); peers: the PEERS cities closest
    in population. Towns get null ranks and no peers."""
    def value(c, key):
        if key == "gdp_per_capita":
            return c["gdp"] / c["population"] if c.get("gdp") is not None and c.get("population") else None
        return c.get(key) if key in ("population", "gdp", "growth") else c["yields"].get(key)

    real = [c for c in cities if c["kind"] == "city"]
    for c in cities:
        c["ranks"] = {k: None for k in RANK_KEYS}
        c["peers"] = []
    for key in RANK_KEYS:
        have = sorted((c for c in real if value(c, key) is not None), key=lambda c: -value(c, key))
        for r, c in enumerate(have, 1):
            c["ranks"][key] = r
    sized = [c for c in real if c.get("population")]  # peers need a population (null when ADNKS is missing)
    for i, c in enumerate(sized):
        lp = math.log(c["population"])
        near = sorted((abs(math.log(o["population"]) - lp), j) for j, o in enumerate(sized) if j != i)
        c["peers"] = [sized[j]["id"] for _, j in near[:PEERS]]


def _series(yas: dict | None, key) -> dict | None:
    src = (yas or {}).get("national") if key is None else ((yas or {}).get("population") or {}).get(key)
    return dict(src) if src else None


def _growth(series: dict | None) -> tuple[float | None, list[int] | None]:
    if not series:
        return None, None
    latest = max(int(y) for y in series)
    a, b = series.get(str(latest - GROWTH_SPAN)), series.get(str(latest))
    if not a or b is None:
        return None, None
    return round(b / a - 1, 4), [latest - GROWTH_SPAN, latest]


def make_cities(world: dict, wi: dict, places: dict, yas: dict | None, gsyh: dict | None, sgk: dict | None):
    grid = HexGrid(**world["grid"])
    owner, counties = world["owner"], world["counties"]
    plates = [s["fips"] for s in world["states"]]
    state_of = {p: k for k, p in enumerate(plates)}
    gdp_year = max(gsyh["years"]) if gsyh else None
    pop_year = max((yas or {}).get("years") or [0]) or None

    def gdp_codes(plate):
        return ((gsyh or {}).get("provinces", {}).get(plate) or {}).get(str(gdp_year))

    def sgk_of(plate):
        return ((sgk or {}).get("provinces") or {}).get(plate)

    taken: set[int] = set()
    out: list[dict] = []
    for plate in plates:
        cap = places["capital"][plate]
        cell = free_cell(grid, owner, taken, places["urban_cell"][cap], state_of[plate])
        taken.add(cell)
        x, y = grid.center(*grid.col_row(cell))
        metro = sorted(places["metro"][plate])
        series = _series(yas, plate)
        pop = series.get(str(pop_year)) if series and pop_year else None
        econ = economy(pop, sgk_of(plate), gdp_codes(plate), gdp_year)
        econ["growth"], econ["growth_years"] = _growth(series)
        footprint = sorted({i for i, k in enumerate(world["county"]) if k in set(metro) and owner[i] >= 0} | {cell})
        out.append({
            "id": plate, "kind": "city", "scope": "province", "name": NAME[plate], "full": f"{NAME[plate]} (il geneli)",
            "states": [plate], "metro": plate in METROPOLITAN, "capital": plate == CAPITAL_PLATE,
            "x": round(x, 1), "y": round(y, 1), "cell": cell,
            **econ,
            "city_population": sum(places["centers"].get(k) or 0 for k in metro) or None,
            "counties": [counties[k]["geoid"] for k in metro], "footprint": footprint, "pop_series": series,
        })
    for k in places["towns"]:
        plate = places["plate_of"][k]
        cell = free_cell(grid, owner, taken, places["urban_cell"][k], state_of[plate])
        taken.add(cell)
        x, y = grid.center(*grid.col_row(cell))
        econ = economy(None, None, None, None)
        econ["population"] = places["centers"].get(k)
        out.append({
            "id": counties[k]["geoid"], "kind": "town",
            # TÜİK has no belde/köy split in metropolitan provinces: there the figure is the whole district's
            "scope": "district" if plate in METROPOLITAN else "district_center",
            "name": counties[k]["name"], "full": f"{counties[k]['name']} ({NAME[plate]})",
            "states": [plate], "metro": False, "capital": False, "x": round(x, 1), "y": round(y, 1), "cell": cell,
            **econ, "city_population": None, "counties": [counties[k]["geoid"]],
            "footprint": [cell], "pop_series": None,
        })
    out.sort(key=lambda c: -(c["population"] or 0))
    add_ranks(out)

    nat = economy(((yas or {}).get("national") or {}).get(str(pop_year)) if pop_year else None,
                  (sgk or {}).get("national"), ((gsyh or {}).get("national") or {}).get(str(gdp_year)), gdp_year)
    nat["growth"], nat["growth_years"] = _growth(_series(yas, None))
    # GSYH per person in the GSYH's own year (GSYH 2024 ÷ population 2024), as states.json does per il.
    pop_g = ((yas or {}).get("national") or {}).get(str(gdp_year)) if gdp_year else None
    g = (((gsyh or {}).get("national") or {}).get(str(gdp_year)) or {}).get("B1GQ") if gdp_year else None
    nat["gdp_per_capita"] = round(g / pop_g) if g and pop_g else None
    nat["gdp_per_capita_year"] = gdp_year if nat["gdp_per_capita"] is not None else None
    nation = {
        "vintage": f"TÜİK ADNKS {pop_year} · SGK 4/1-a {(sgk or {}).get('year', '–')}",
        "year": pop_year or 0,
        "gdp_vintage": f"TÜİK il GSYH {gdp_year}, cari fiyatlarla" if gdp_year else None,
        "nation": nat,
        "yields": YIELDS,
        "industries": {k: label for k, (_, label) in INDUSTRIES.items()},
        "gdp_industries": {k: label for k, (_, label) in GDP_INDUSTRIES.items()},
        "rules": places.get("rules"),
    }
    return out, nation


def build() -> None:
    import json

    from ..core.paths import WEB_DATA
    from .places import METRO_RULE, TOWN_RULE, metro_and_towns

    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    places = metro_and_towns()
    places["rules"] = {"metro": METRO_RULE, "town": TOWN_RULE}
    cities, nation = make_cities(world, load_interim("_world"), places, _interim("tuik_adnks_yas"),
                                 _interim("tuik_il_gsyh"), _interim("sgk_yillik"))
    n_city = sum(c["kind"] == "city" for c in cities)
    print(f"    {n_city} cities, {len(cities) - n_city} towns")
    write_web("cities.json", cities)
    write_web("nation.json", nation)
