"""Tile resources (resources.json): Türkiye's large power plants from the WRI Global Power Plant Database (2021).

Hydro, coal and gas plants count one by one above a size threshold; geothermal, wind and solar plants are small and
many, so they are summed per hex and shown where a hex reaches CLUSTER_MIN. Oil-fired plants (three, small) are left
out. A plant whose point falls just off the coast snaps to the nearest Turkish land hex within one ring; one further
out is dropped. Each item names its province (`state`, the plate code) and the cities.json city or town whose
districts hold its hex (`cbsa`, the city key), or None.

energy_by_state() sums the mapped MW per province for states.json.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.provinces import tr_key
from ..core.store import load_interim, write_web

REQUIRES = ["wri_gppd", "_world", "world.json", "cities.json"]
PRODUCES = ["resources.json"]

PLANT_MIN = {"hydro": 300, "coal_plant": 300, "gas_plant": 500}  # MW, single plants
CLUSTER_MIN = {"geothermal": 50, "wind": 50, "solar": 50}  # MW, summed per hex
FUEL_TYPE = {"Hydro": "hydro", "Coal": "coal_plant", "Gas": "gas_plant", "Geothermal": "geothermal",
             "Wind": "wind", "Solar": "solar"}  # WRI primary_fuel → type; Oil and others are skipped

SOURCE_NOTE = "WRI Global Power Plant Database 2021; Türkiye'nin kurulu gücünün yaklaşık yarısını kapsar."
SUMMARY_NOTE = ("Yalnızca haritadaki santrallerin toplamıdır: her türün bir büyüklük eşiği vardır. " + SOURCE_NOTE)
ENERGY_NOTE = ("Haritadaki büyük santrallerin kurulu gücü (MW), ilin tüm üretimi değildir. " + SOURCE_NOTE)


def _fmt(n: float) -> str:
    return f"{round(n):,}".replace(",", ".")


def _t(id, name, emoji, color, description):
    return {"id": id, "name": name, "category": "energy", "emoji": emoji, "icon": f"r-{id}", "color": color,
            "unit": "MW", "description": f"{description} {SOURCE_NOTE}", "source": "wri_gppd"}


_CLUSTER = "Aynı altıgendeki santraller toplanır"
TYPES = [
    _t("hydro", "Hidroelektrik santrali", "💧", "#3fa7d6",
       f"Kurulu gücü en az {PLANT_MIN['hydro']} MW olan barajlı hidroelektrik santralleri."),
    _t("coal_plant", "Kömür santrali", "🏭", "#5a5a5a",
       f"Kurulu gücü en az {PLANT_MIN['coal_plant']} MW olan kömürlü termik santraller (linyit ve ithal kömür)."),
    _t("gas_plant", "Doğal gaz santrali", "⚡", "#f08a24",
       f"Kurulu gücü en az {PLANT_MIN['gas_plant']} MW olan doğal gaz santralleri."),
    _t("geothermal", "Jeotermal", "♨️", "#d9534f",
       f"Jeotermal santraller. {_CLUSTER}; toplamı en az {CLUSTER_MIN['geothermal']} MW olan altıgenler gösterilir."),
    _t("wind", "Rüzgâr", "🌬️", "#9fd8cb",
       f"Rüzgâr santralleri. {_CLUSTER}; toplamı en az {CLUSTER_MIN['wind']} MW olan altıgenler gösterilir. "
       "Veritabanı Türkiye'nin rüzgâr kapasitesinin küçük bir bölümünü içerir."),
    _t("solar", "Güneş", "☀️", "#ffc93c",
       f"Güneş santralleri (çatı sistemleri hariç). {_CLUSTER}; toplamı en az {CLUSTER_MIN['solar']} MW olan "
       "altıgenler gösterilir. Veritabanı Türkiye'nin güneş kapasitesinin küçük bir bölümünü içerir."),
]
RANK = {t["id"]: i for i, t in enumerate(TYPES)}

_SUFFIX = [(re.compile(r"\s+Dam$"), {"": " Barajı"}),
           (re.compile(r"\s+power (station|plant)$", re.I), {"coal_plant": " Termik Santrali", "": " Santrali"})]


def tr_name(name: str, type_id: str) -> str:
    """WRI's English suffixes in Turkish: 'Atatürk Dam' → 'Atatürk Barajı', 'Soma power station' → 'Soma Termik
    Santrali' (a coal plant) or '… Santrali'. Names already in Turkish are kept."""
    for pat, repl in _SUFFIX:
        if pat.search(name):
            return pat.sub(repl.get(type_id, repl[""]), name)
    return name


def land_cell(x: float, y: float, owner: list[int], grid: HexGrid) -> int:
    """The Turkish land cell at x/y, else the nearest one in the first ring around it; -1 if none."""
    cell = grid.cell_at(x, y)
    if cell < 0:
        return -1
    if owner[cell] >= 0:
        return cell
    land = [n for n in grid.neighbours(cell) if owner[n] >= 0]
    if not land:
        return -1
    return min(land, key=lambda n: (grid.center(*grid.col_row(n))[0] - x) ** 2 + (grid.center(*grid.col_row(n))[1] - y) ** 2)


def city_of_districts(cities: list[dict]) -> dict[str, str]:
    """district pcode → cities.json id (a town wins over its province's city)."""
    out: dict[str, str] = {}
    for kind in ("city", "town"):
        for c in cities:
            if c.get("kind") == kind:
                for g in c.get("counties") or []:
                    out[g] = c["id"]
    return out


def name_district(name: str, own_plate: str, counties: list[dict]) -> int | None:
    """The index of the ilçe a plant's name points to when WRI's coordinate fell in another il, or None.

    "Enka Gebze Doğalgaz Santrali" sits at Adapazarı's coordinates in WRI; Gebze is an ilçe of Kocaeli. A name word
    counts only when it names exactly one ilçe in Türkiye, and never when another word names an ilçe of the coordinate's
    own il ("Bandırma Kurşunlu" stays in Balıkesir although Kurşunlu is also an ilçe of Çankırı)."""
    by_key: dict[str, list[int]] = defaultdict(list)
    for k, c in enumerate(counties):
        by_key[tr_key(c["name"])].append(k)
    plate = lambda k: f"{int(counties[k]['geoid'][3:6]):02d}"  # noqa: E731
    hits = [by_key[w] for w in (tr_key(x) for x in re.split(r"[\s\-()]+", name)) if w in by_key]
    if any(plate(k) == own_plate for ks in hits for k in ks):
        return None
    unique = [ks[0] for ks in hits if len(ks) == 1]
    return unique[0] if unique else None


def _item(type_id, name, x, y, cell, value, detail):
    return {"type": type_id, "name": name, "x": x, "y": y, "cell": cell, "value": round(value), "detail": detail}


def _detail(p: dict) -> str:
    bits = [b for b in (str(p["year"]) if p.get("year") else None, p.get("owner")) if b]
    return " · ".join(bits)


def make_resources(plants: list[dict], world: dict, grid: HexGrid, proj: MapProjection, cities: list[dict]) -> dict:
    owner = world["owner"]
    singles, clusters = [], defaultdict(list)
    for p in plants:
        t = FUEL_TYPE.get(p["fuel"])
        if t is None:
            continue
        x, y = proj(p["lon"], p["lat"])
        cell = land_cell(x, y, owner, grid)
        if cell < 0:
            continue
        if t in PLANT_MIN:
            if p["mw"] >= PLANT_MIN[t]:
                singles.append(_item(t, tr_name(p["name"], t), x, y, cell, p["mw"], _detail(p)))
        else:
            clusters[(t, cell)].append((p, x, y))

    items = singles
    for (t, cell), group in clusters.items():
        mw = sum(p["mw"] for p, _, _ in group)
        if mw < CLUSTER_MIN[t]:
            continue
        group.sort(key=lambda g: -g[0]["mw"])
        lead = group[0][0]
        x = sum(gx * p["mw"] for p, gx, _ in group) / mw
        y = sum(gy * p["mw"] for p, _, gy in group) / mw
        if len(group) == 1:
            name, detail = lead["name"], _detail(lead)
        else:
            name = f"{lead['name']} (+{len(group) - 1})"
            detail = f"{len(group)} santral; en büyüğü {lead['name']} ({_fmt(lead['mw'])} MW)"
        items.append(_item(t, name, x, y, cell, mw, detail))

    for it in items:  # x/y and cell agree (snapped or averaged points move to their cell's centre)
        x, y = round(it["x"], 1), round(it["y"], 1)
        if grid.cell_at(x, y) != it["cell"]:
            x, y = (round(v, 1) for v in grid.center(*grid.col_row(it["cell"])))
        it["x"], it["y"] = x, y

    plates = [s["fips"] for s in world["states"]]
    city_of = city_of_districts(cities)
    for it in items:
        c = it["cell"]
        it["state"] = plates[owner[c]]
        k = name_district(it["name"], it["state"], world["counties"])
        cells = [i for i, kk in enumerate(world["county"]) if kk == k] if k is not None else []
        if cells:  # the named ilçe's hex nearest WRI's point (a border plant barely moves)
            moved_from = it["state"]
            c = min(cells, key=lambda i: (grid.center(*grid.col_row(i))[0] - it["x"]) ** 2 + (grid.center(*grid.col_row(i))[1] - it["y"]) ** 2)
            it["cell"], (it["x"], it["y"]) = c, (round(v, 1) for v in grid.center(*grid.col_row(c)))
            it["state"] = plates[owner[c]]
            note = f"Konum adındaki ilçeye göre düzeltildi (WRI koordinatı {world['states'][plates.index(moved_from)]['name']} ilinde)."
            it["detail"] = f"{it['detail']} · {note}" if it["detail"] else note
        k = world["county"][c]
        it["cbsa"] = city_of.get(world["counties"][k]["geoid"]) if k >= 0 else None
    items.sort(key=lambda it: (RANK[it["type"]], -it["value"]))
    present = {it["type"] for it in items}
    types = [t for t in TYPES if t["id"] in present]
    return {"types": types, "items": items, "summary": summarize(items, types)}


def summarize(items: list[dict], types: list[dict]) -> dict:
    national = {t["id"]: {"count": 0, "value": 0, "unit": "MW"} for t in types}
    states: dict[str, dict] = {}
    for it in items:
        for row in (national[it["type"]],
                    states.setdefault(it["state"], {}).setdefault(it["type"], {"count": 0, "value": 0, "unit": "MW"})):
            row["count"] += 1
            row["value"] += it["value"]
    return {"note": SUMMARY_NOTE, "national": national, "states": dict(sorted(states.items()))}


def energy_by_state(res: dict) -> dict[str, dict]:
    """plate → {unit, total, by_type, sites, note} over the mapped MW items; "" is the all-zero default row."""
    ids = [t["id"] for t in res["types"] if t["unit"] == "MW"]
    mw: dict[str, dict] = {}
    sites: dict[str, dict] = {}
    for it in res["items"]:
        if it["type"] in ids and it.get("state"):
            mw.setdefault(it["state"], dict.fromkeys(ids, 0))[it["type"]] += it["value"] or 0
            sites.setdefault(it["state"], dict.fromkeys(ids, 0))[it["type"]] += 1
    out = {}
    for plate in ["", *mw]:
        by_type = {k: round(v) for k, v in mw.get(plate, dict.fromkeys(ids, 0)).items()}
        out[plate] = {"unit": "MW", "total": sum(by_type.values()), "by_type": by_type,
                      "sites": sites.get(plate, dict.fromkeys(ids, 0)), "note": ENERGY_NOTE}
    return out


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    proj = MapProjection(**load_interim("_world")["projection"])
    out = make_resources(load_interim("wri_gppd")["plants"], world, HexGrid(**world["grid"]), proj, cities)
    write_web("resources.json", out)
    counts = defaultdict(int)
    for it in out["items"]:
        counts[it["type"]] += 1
    print("    " + ", ".join(f"{k} {v}" for k, v in counts.items()))


def check(web_dir) -> list[tuple[str, str]]:
    from pathlib import Path

    p = Path(web_dir) / "resources.json"
    if not p.exists():
        return [("NOTE", "resources.json missing")]
    d = json.loads(p.read_text())
    if not any(t.get("source") == "wri_gppd" for t in d.get("types", [])):
        return [("NOTE", "resources.json not built from wri_gppd: plant checks skipped")]
    names = {it["name"] for it in d["items"]}
    want = [n for n in ("Afşin Elbistan Termik Santrali", "Atatürk Barajı") if n not in names]
    english = [n for n in names if re.search(r"\b(Dam|power station)\b", n)]
    return [("PASS", f"resources.json: {len(d['items'])} sites, {len(d['types'])} types"),
            ("WARN" if want else "PASS", f"resources.json: missing {want}" if want else
             "resources.json: Afşin-Elbistan and Atatürk Barajı present"),
            ("WARN" if english else "PASS", f"resources.json: English names {english[:5]}" if english else
             "resources.json: names in Turkish")]
