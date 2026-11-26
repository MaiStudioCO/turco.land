"""Where cities and towns are: provincial capitals, TÜİK ↔ map district matching, metro districts and towns.

A helper module (no build()). A city's metro is the province's connected built-up area around the capital (ESA
WorldCover built-up share per hex); the districts that touch it join the city. Towns are the remaining large
districts. The rules are published in nation.json (METRO_RULE, TOWN_RULE).
"""

from __future__ import annotations

import json
import re
from collections import deque

from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.provinces import CAPITAL, METROPOLITAN, NAME, tr_key
from ..core.store import load_interim

BUILT_UP_PCT = 10  # a hex is built up when ESA WorldCover built-up covers at least this share of its land
TOWN_MIN = 100_000


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


METRO_RULE = (
    f"Şehir: ilin merkez ilçesi (valiliğin bulunduğu ilçe) ile, nüfusu {_n(TOWN_MIN)} ve üzeri olup merkez ilçeden "
    f"başlayan kesintisiz yapılaşmış alana (karasının en az %{BUILT_UP_PCT}'u yapılaşmış altıgenler, ESA WorldCover) "
    "değen aynı ildeki ilçeler."
)
TOWN_RULE = (
    f"İlçe merkezi: nüfusu {_n(TOWN_MIN)} ve üzeri olup hiçbir şehrin parçası olmayan ilçeler (TÜİK ADNKS). Nüfus, "
    "TÜİK'in ayırdığı illerde ilçe merkezinin nüfusudur; büyükşehir illerinde belde ve köy ayrımı olmadığından ilçenin "
    "tüm nüfusudur. Haritada yalnızca adı ve nüfusu gösterilir."
)


def _key(label: str, plate: str) -> str:
    """TÜİK district label → matching key: drop a leading province name ('Tekirdağ Saray' → 'saray'),
    '<İl> Merkez' → 'merkez'."""
    prov = NAME.get(plate, "")
    name = label.strip()
    if prov and name.startswith(prov + " "):
        name = name[len(prov) + 1:]
    return tr_key(re.sub(r"\s*\(.*?\)\s*$", "", name))


def match_tuik_districts(tuik: list[dict], world_counties: list[dict], world_plates: list[str]):
    """({TÜİK code: district index}, [unmatched TÜİK rows]), matching within the same province."""
    index: dict[tuple[str, str], int] = {}
    for k, (c, plate) in enumerate(zip(world_counties, world_plates)):
        index[(plate, tr_key(c["name"]))] = k
    found, unmatched = {}, []
    for d in tuik:
        k = index.get((d["plate"], _key(d["label"], d["plate"])))
        if k is None:
            unmatched.append(d)
        else:
            found[d["code"]] = k
    return found, unmatched


def built_up_area(start: int, state: int, owner: list[int], developed: list[int], grid: HexGrid,
                  threshold: int = BUILT_UP_PCT) -> set[int]:
    """`start` plus every hex of the same province reachable from it through hexes at least `threshold`% built up."""
    seen, queue = {start}, deque([start])
    while queue:
        c = queue.popleft()
        for n in grid.neighbours(c):
            if n not in seen and owner[n] == state and (developed[n] or 0) >= threshold:
                seen.add(n)
                queue.append(n)
    return seen


def metro_districts(capital: int, centers: dict[int, int | None], candidates: list[int], area: set[int],
                    touch: dict[int, set[int]], urban_cell: list[int], min_center: int = TOWN_MIN) -> set[int]:
    """The capital district plus the candidates with at least `min_center` people whose urban hex lies in the
    built-up `area` or which appear in the samples of a hex in it (districts smaller than a hex)."""
    metro = {capital}
    for k in candidates:
        if k != capital and (centers.get(k) or 0) >= min_center and (urban_cell[k] in area or touch.get(k, set()) & area):
            metro.add(k)
    return metro


def urban_cells(county: list[int], developed: list[int], district_cell: list[int], n: int) -> list[int]:
    """Per district: its own hex (county == k) with the largest built-up share, i.e. where the town actually is;
    the district's district_cell when it owns no hex or none of its hexes is built up."""
    best: dict[int, tuple[int, int]] = {}
    for i, (k, d) in enumerate(zip(county, developed)):
        if k >= 0 and (d or 0) > best.get(k, (0, -1))[0]:
            best[k] = (d, i)
    return [best[k][1] if k in best else district_cell[k] for k in range(n)]


def towns(centers: dict[int, int | None], metros: list[set[int]], min_center: int = TOWN_MIN) -> list[int]:
    """Districts with at least `min_center` people that are in no metro, largest first."""
    inside = set().union(*metros) if metros else set()
    return sorted((k for k, v in centers.items() if (v or 0) >= min_center and k not in inside),
                  key=lambda k: -(centers[k] or 0))


def metro_and_towns() -> dict:
    """Everything above on the built data. Without the TÜİK district file every city is its capital district alone
    and there are no towns (and a note says so)."""
    world = load_interim("_world")
    hdx = {d["pcode"]: d["plate"] for d in load_interim("hdx_cod_ab")["districts"]}
    wj = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    plate_of = [hdx[p] for p in world["counties"]]
    try:
        tuik = load_interim("tuik_adnks_ilce")
    except FileNotFoundError:
        print("    ! tuik_adnks_ilce not processed: cities are their capital districts only, no towns")
        tuik = {"year": None, "districts": []}
    matched, unmatched = match_tuik_districts(tuik["districts"], wj["counties"], plate_of)
    # TÜİK splits il/ilçe merkezi from belde/köy except in metropolitan provinces (no villages there): use the centre
    # where it exists, else the district total.
    centers = {matched[d["code"]]: d["center"] if d["rural"] is not None else d["total"]
               for d in tuik["districts"] if d["code"] in matched}
    grid = HexGrid(**wj["grid"])
    cell_of = urban_cells(wj["county"], wj["pct"]["developed"], world["district_cell"], len(wj["counties"]))
    touch: dict[int, set[int]] = {}
    for i, smp in enumerate(world["county_samples"]):
        for k in set(smp):
            if k >= 0:
                touch.setdefault(k, set()).add(i)
    states = [s["fips"] for s in wj["states"]]
    by_plate: dict[str, list[int]] = {}
    for k, p in enumerate(plate_of):
        by_plate.setdefault(p, []).append(k)
    capital_of, metro = {}, {}
    for plate, ks in by_plate.items():
        want = tr_key(CAPITAL[plate])
        hit = [k for k in ks if tr_key(wj["counties"][k]["name"]) == want]
        if len(hit) != 1:
            raise ValueError(f"capital {CAPITAL[plate]!r} of plate {plate}: {len(hit)} districts match")
        capital_of[plate] = hit[0]
        area = built_up_area(cell_of[hit[0]], states.index(plate), wj["owner"], wj["pct"]["developed"], grid)
        metro[plate] = metro_districts(hit[0], centers, ks, area, touch, cell_of)
    return {"matched": matched, "unmatched": unmatched, "centers": centers, "capital": capital_of, "metro": metro,
            "towns": towns(centers, list(metro.values())), "urban_cell": cell_of, "plate_of": plate_of,
            "metropolitan": METROPOLITAN, "year": tuik["year"]}
