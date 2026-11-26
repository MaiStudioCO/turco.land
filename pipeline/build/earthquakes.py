"""Earthquakes (earthquakes.json, lazy): USGS history (M ≥ 4 since 1900) and AFAD's recent events, kept when the
epicentre is on Turkish land or within 50 km of it (sea, islands, border areas), each filed under the nearest Turkish
province. No source place string is published: foreign places are never named."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["usgs_deprem", "afad_deprem", "world.json", "_world", "hdx_cod_ab"]
PRODUCES = ["earthquakes.json"]

NEAR_KM = 50.0
NOTABLE_MIN = 7.0
# date, magnitude (USGS), Turkish name — matched by date ± 1 day and magnitude ± 0.3
NOTABLE = [
    ("1939-12-26", 7.7, "1939 Erzincan depremi"),
    ("1999-08-17", 7.6, "1999 Gölcük (Marmara) depremi"),
    ("1999-11-12", 7.2, "1999 Düzce depremi"),
    ("2011-10-23", 7.1, "2011 Van depremi"),
    ("2020-10-30", 7.0, "2020 İzmir depremi (Sisam açıkları)"),
    ("2023-02-06", 7.8, "2023 Kahramanmaraş depremi (Pazarcık)"),
    ("2023-02-06", 7.5, "2023 Kahramanmaraş depremi (Elbistan)"),
]
RULES = {
    "events": f"USGS kataloğundaki 4 ve üzeri büyüklükteki depremler (1900'den bugüne); merkez üssü Türkiye karasında ya "
              f"da Türkiye karasına {NEAR_KM:g} km'den yakın denizde olanlar, en yakın Türkiye iline yazılır. Merkez "
              "üssü başka bir ülkenin karasında olan depremler gösterilmez.",
    "recent": "AFAD'ın son on günde yayımladığı 3 ve üzeri büyüklükteki depremler, aynı yakınlık kuralıyla.",
    "notable": "7 ve üzeri büyüklükteki depremler; bilinen adlarıyla.",
}


def nearest_turkish(cell: int, owner: list[int], grid: HexGrid, max_km: float) -> int:
    """`cell` if it is Turkish land, else the nearest Turkish land cell within max_km of its centre, else -1."""
    if cell < 0:
        return -1
    if owner[cell] >= 0:
        return cell
    x, y = grid.center(*grid.col_row(cell))
    rings = math.ceil(max_km / (math.sqrt(3) * grid.radius)) + 1
    seen, frontier, best = {cell}, [cell], None
    for _ in range(rings):
        nxt = [n for c in frontier for n in grid.neighbours(c) if n not in seen]
        nxt = list(dict.fromkeys(nxt))
        seen.update(nxt)
        for n in nxt:
            if owner[n] >= 0:
                d = math.dist(grid.center(*grid.col_row(n)), (x, y))
                if d <= max_km and (best is None or d < best[0]):
                    best = (d, n)
        frontier = nxt
    return best[1] if best else -1


def _place(ev: dict, world: dict, grid: HexGrid, proj: MapProjection, plates: list[str], shapes: dict | None = None):
    x, y = proj(ev["lon"], ev["lat"])
    cell = grid.cell_at(x, y)
    if cell < 0 or world["owner"][cell] < -1:  # off the map, or on foreign land (-2): not a Turkish earthquake
        return None
    land = nearest_turkish(cell, world["owner"], grid, NEAR_KM)
    if land < 0:
        return None
    # An epicentre on land takes the province whose boundary holds it (a border hex belongs to one il only);
    # one at sea or beside the border falls back to the nearest Turkish hex.
    inside = next((p for p, ss in (shapes or {}).items() if any(s.contains(ev["lon"], ev["lat"]) for s in ss)), None)
    return round(x, 1), round(y, 1), cell, inside or plates[world["owner"][land]]


def make_earthquakes(usgs: list[dict], afad: list[dict], world: dict, grid: HexGrid, proj: MapProjection,
                     shapes: dict | None = None) -> dict:
    plates = [s["fips"] for s in world["states"]]
    rows, notable = [], []
    states: dict[str, dict] = defaultdict(lambda: {"m5": 0, "m6": 0, "m7": 0, "max": None, "last": None})
    used = set()
    for ev in usgs:
        p = _place(ev, world, grid, proj, plates, shapes)
        if p is None:
            continue
        x, y, cell, plate = p
        date = ev["time"][:10]
        rows.append([date, ev["mag"], ev["depth"], x, y, cell, plate])
        s = states[plate]
        for k, lim in (("m5", 5), ("m6", 6), ("m7", 7)):
            s[k] += ev["mag"] >= lim
        s["max"] = max(s["max"] or 0, ev["mag"])
        s["last"] = max(s["last"] or "", date) if ev["mag"] >= 5 else s["last"]
        if ev["mag"] >= NOTABLE_MIN:
            name = None
            for k, (d, m, n) in enumerate(NOTABLE):
                if k not in used and abs((_day(d) - _day(date))) <= 1 and abs(m - ev["mag"]) <= 0.3:
                    name, _ = n, used.add(k)
                    break
            notable.append({"id": ev["id"], "name": name or f"{date[:4]} {world['states'][plates.index(plate)]['name']} depremi",
                            "date": date, "mag": ev["mag"], "x": x, "y": y, "cell": cell, "state": plate,
                            "note": f"USGS büyüklüğü ({ev.get('magType') or '?'})"})
    recent = []
    for ev in afad:
        p = _place(ev, world, grid, proj, plates, shapes)
        if p is None:
            continue
        x, y, cell, plate = p
        recent.append({"t": ev["time"], "mag": ev["mag"], "depth": ev["depth"], "x": x, "y": y, "cell": cell,
                       "state": plate, "src": "afad"})
    return {"version": 1, "sources": ["usgs_deprem", "afad_deprem"], "rules": RULES,
            "events": {"columns": ["t", "mag", "depth", "x", "y", "cell", "state"], "rows": rows},
            "recent": recent, "notable": notable, "states": dict(states)}


def _day(iso: str) -> int:
    y, m, d = (int(v) for v in iso[:10].split("-"))
    from datetime import date
    return date(y, m, d).toordinal()


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    proj = MapProjection(**load_interim("_world")["projection"])
    grid = HexGrid(**world["grid"])
    usgs = load_interim("usgs_deprem")["events"]
    try:
        afad = load_interim("afad_deprem")["events"]
    except FileNotFoundError:
        afad = []
    from ..sources.dkmp_milli_park import province_shapes

    out = make_earthquakes(usgs, afad, world, grid, proj, province_shapes())
    out["vintage"] = {"usgs": f"USGS FDSN, {usgs[-1]['time'][:10]} tarihine kadar" if usgs else "USGS",
                      "afad": "AFAD, son on gün"}
    print(f"    {len(out['events']['rows'])} events kept of {len(usgs)}, {len(out['recent'])} recent, "
          f"{len(out['notable'])} notable")
    write_web("earthquakes.json", out)


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = Path(web_dir) / "earthquakes.json"
    if not p.exists():
        return [("NOTE", "earthquakes.json missing")]
    d = json.loads(p.read_text())
    rows = d["events"]["rows"]
    named = [n["name"] for n in d["notable"] if not n["name"][:4].isdigit() or "depremi" not in n["name"]]
    return [("PASS", f"earthquakes.json: {len(rows)} events, {len(d['recent'])} recent, {len(d['notable'])} notable"),
            ("FAIL" if named else "PASS", f"earthquakes.json: odd notable names {named}" if named
             else "earthquakes.json: notable events named in Turkish")]
