"""Provinces (states.json): each province's economy (the same figures as its city), land-cover shares, a suggested
label anchor, NIP context (median age, net migration rate, household size), its universities (YÖK) and the mapped
power-plant capacity (resources.json).
"""

from __future__ import annotations

import json
import math
from collections import deque

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from .economy import ECON_KEYS, YIELDS
from .resources import energy_by_state

REQUIRES = ["world.json", "cities.json", "resources.json", "tuik_nip", "tuik_il_gsyh", "tuik_adnks_yas", "yok_ogrenci"]
PRODUCES = ["states.json"]

MIN_LABEL_KM, MAX_LABEL_KM = 5.0, 110.0  # suggested font height range, map km (8 km hexes: small provinces)
PCT_KEYS = ["forest", "crop", "grass", "shrub", "wetland", "developed"]  # world.json pct keys (no pasture)
CITY_EXTRA = ["scope", "gdp_by_industry", "city_population"]


def label_anchor(grid: HexGrid, owner: list[int], s: int, name: str) -> dict | None:
    """{x, y, angle, size} for province index `s`, or None if it owns no hex.

    angle: degrees, clockwise on screen (y down), in (-90, 90]. size: suggested font height in map km.
    """
    cells = [i for i, o in enumerate(owner) if o == s]
    if not cells:
        return None
    # Multi-source BFS from the border hexes inward.
    dist = {}
    queue = deque()
    for c in cells:
        nb = grid.neighbours(c)
        if len(nb) < 6 or any(owner[n] != s for n in nb):
            dist[c] = 0
            queue.append(c)
    while queue:
        c = queue.popleft()
        for n in grid.neighbours(c):
            if owner[n] == s and n not in dist:
                dist[n] = dist[c] + 1
                queue.append(n)
    pts = {c: grid.center(*grid.col_row(c)) for c in cells}
    mx = sum(p[0] for p in pts.values()) / len(cells)
    my = sum(p[1] for p in pts.values()) / len(cells)

    # Principal axis of the hex centres. Labels stay horizontal unless tilting them
    # along a clearly elongated province (at most 45°) allows a much bigger name.
    sxx = sum((p[0] - mx) ** 2 for p in pts.values())
    syy = sum((p[1] - my) ** 2 for p in pts.values())
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts.values())
    theta = 0.5 * math.atan2(2 * sxy, sxx - syy)  # (-90°, 90°], clockwise on screen
    angles = [0.0] + ([theta] if 1 <= abs(math.degrees(theta)) <= 45 else [])
    step = grid.radius / 4

    def reach(x: float, y: float, ux: float, uy: float) -> float:
        """Distance (km) from (x, y) along (ux, uy) before leaving the province's hexes."""
        t = 0.0
        while True:
            c = grid.cell_at(x + (t + step) * ux, y + (t + step) * uy)
            if c < 0 or owner[c] != s:
                return t + step / 2
            t += step

    def fit(c: int, t: float) -> float:
        """Font height (km) for a label centred on hex c at angle t: ~0.6 em per character
        over 90% of the local run through c, and no taller than 80% of the local breadth.
        The run is then re-measured along the label's top and bottom edges (twice), so the
        whole box, not just its centre line, stays inside the province."""
        (x, y), ux, uy = pts[c], math.cos(t), math.sin(t)
        across = 2 * min(reach(x, y, -uy, ux), reach(x, y, uy, -ux))
        h, offsets = 0.8 * across, [0.0]
        for _ in range(3):
            along = min(
                2 * min(reach(x - o * uy, y + o * ux, ux, uy), reach(x - o * uy, y + o * ux, -ux, -uy))
                for o in offsets
            )
            h = min(h, 0.9 * along / (0.6 * max(len(name), 4)))
            offsets = [0.0, h / 2, -h / 2]
        return h

    # Candidates: the pole of inaccessibility and hexes nearly as deep; pick the one (and angle)
    # that fits the biggest label, a tilted label only if it is 25% bigger than a flat one.
    far = max(dist.values())
    best = None
    for c in cells:
        if dist[c] < far - 1:
            continue
        for t in angles:
            size = fit(c, t) / (1.25 if t else 1.0)
            score = (round(size), -math.hypot(pts[c][0] - mx, pts[c][1] - my))
            if best is None or score > best[0]:
                best = (score, c, t, size * (1.25 if t else 1.0))
    _, pole, angle, size = best
    px, py = pts[pole]
    return {
        "x": round(px, 1),
        "y": round(py, 1),
        "angle": round(math.degrees(angle), 1),
        "size": round(max(MIN_LABEL_KM, min(MAX_LABEL_KM, size)), 1),
    }


def land_shares(world: dict, s: int) -> dict | None:
    """Mean world `pct` (0..100) over the province's cells with land-cover samples, as 0..1 fractions."""
    pct, cover, owner = world.get("pct"), world.get("cover"), world["owner"]
    if not pct or not cover:
        return None
    cells = [i for i, o in enumerate(owner) if o == s and cover[i]]
    if not cells:
        return None
    return {k: round(sum(pct[k][i] for i in cells) / len(cells) / 100, 3) for k in PCT_KEYS if k in pct}


def _latest(series: dict | None):
    if not series:
        return None
    return series[max(series, key=int)]


def universities_by_plate(unis: list[dict] | None) -> dict[str, dict] | None:
    """plate → {count, students (örgün: birinci + ikinci öğretim), all_students (incl. açık and uzaktan)}."""
    if unis is None:
        return None
    out: dict[str, dict] = {}
    for u in unis:
        r = out.setdefault(u["plate"], {"count": 0, "students": 0, "all_students": 0})
        r["count"] += 1
        r["students"] += u.get("campus") or 0
        r["all_students"] += u.get("students") or 0
    return out


def make_states(world: dict, cities: list[dict], nip: dict | None, energy: dict | None = None,
                unis: list[dict] | None = None) -> list[dict]:
    """energy: plate → record from resources.energy_by_state (with the "" default row), or None.
    unis: yok_ogrenci universities [{plate, students, campus}], or None when the source is missing."""
    uni = universities_by_plate(unis)
    grid = HexGrid(**world["grid"])
    by_id = {c["id"]: c for c in cities if c.get("kind") == "city"}
    out = []
    for k, s in enumerate(world["states"]):
        city = by_id.get(s["fips"], {})
        med = _latest(((nip or {}).get("median_age") or {}).get(s["fips"]))
        mig = _latest(((nip or {}).get("migration") or {}).get(s["fips"]))
        rec = {"fips": s["fips"], "abbr": s["abbr"], "name": s["name"]}
        rec.update({key: city.get(key) for key in ECON_KEYS + CITY_EXTRA})
        if rec["yields"] is None:
            rec["yields"] = {y["key"]: None for y in YIELDS}
        if rec["jobs"] is None:
            rec["jobs"] = {}
        rec["median_age"] = med["T"] if med else None
        rec["net_migration_rate"] = mig["rate"] if mig else None
        rec["household_size"] = _latest(((nip or {}).get("household") or {}).get(s["fips"]))
        rec["universities"] = dict(uni.get(s["fips"]) or {"count": 0, "students": 0, "all_students": 0}) if uni is not None else None
        rec["land"] = land_shares(world, k)
        rec["label"] = label_anchor(grid, world["owner"], k, s["name"])
        rec["energy"] = dict(energy.get(s["fips"]) or energy[""]) if energy is not None else None
        out.append(rec)
    for y in YIELDS:
        have = sorted((r for r in out if r["yields"].get(y["key"]) is not None), key=lambda r: -r["yields"][y["key"]])
        for r in out:
            r.setdefault("ranks", {})[y["key"]] = None
        for rank, r in enumerate(have, 1):
            r["ranks"][y["key"]] = rank
    return out


def build() -> None:
    from ..core.paths import WEB_DATA

    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    try:
        nip = load_interim("tuik_nip")
    except FileNotFoundError:
        nip = None
    res_path = WEB_DATA / "resources.json"
    energy = energy_by_state(json.loads(res_path.read_text(encoding="utf-8"))) if res_path.exists() else None
    if energy is None:
        print("    resources.json not built yet: energy left null")
    try:
        unis = load_interim("yok_ogrenci")["universities"]
    except FileNotFoundError:
        unis = None
    states = make_states(world, cities, nip, energy, unis)
    try:  # GDP per person of the GDP's own year (GSYH 2024 ÷ 2024 population), not divided by a later population
        from .lenses import gdp_per_capita

        per, year = gdp_per_capita(load_interim("tuik_il_gsyh")["provinces"], load_interim("tuik_adnks_yas")["population"])
    except FileNotFoundError:
        per, year = {}, None
    for rec in states:
        rec["gdp_per_capita"] = per.get(rec["fips"])
        rec["gdp_per_capita_year"] = year if rec["gdp_per_capita"] is not None else None
    write_web("states.json", states)
