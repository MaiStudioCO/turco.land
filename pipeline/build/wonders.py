"""Simge yerler (wonders.json): each picked by a published rule.

* unesco: every UNESCO World Heritage site in Türkiye (22), numbered in inscription order. A site made of several
  parts is drawn at the part nearest UNESCO's centre point (the centre of a serial site can fall between its parts).
* national_park: the N_PARKS largest national parks by area (DKMP 2025; no visitor counts are published). Parks whose
  table point does not fall in their province are left out.
* university: the N_UNIS universities with the most students in formal programmes (YÖK: birinci + ikinci öğretim;
  open and distance students are not on a campus), drawn at their province's city.

Every wonder gets a hex of its own: a site whose hex is taken moves to the nearest free Turkish land hex within two
rings. Writes web/data/wonders.json (Turkish text).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from ..core.geo import MapProjection
from ..core.provinces import tr_key
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .resources import city_of_districts, land_cell

REQUIRES = ["unesco_whc", "dkmp_milli_park", "yok_ogrenci", "_world", "world.json", "cities.json"]
PRODUCES = ["wonders.json"]

N_PARKS, N_UNIS, FREE_RINGS = 15, 20, 2

# UNESCO id → (Turkish name, short name). Names as the Ministry of Culture and Tourism lists them.
UNESCO_TR = {
    "357": ("Göreme Milli Parkı ve Kapadokya Kayalık Alanları", "Göreme ve Kapadokya"),
    "358": ("Divriği Ulu Camii ve Darüşşifası", "Divriği Ulu Camii"),
    "356": ("İstanbul'un Tarihi Alanları", "Tarihi İstanbul"),
    "377": ("Hattuşa: Hitit Başkenti", "Hattuşa"),
    "448": ("Nemrut Dağı", "Nemrut Dağı"),
    "484": ("Xanthos-Letoon", "Xanthos-Letoon"),
    "485": ("Hierapolis-Pamukkale", "Pamukkale"),
    "614": ("Safranbolu Şehri", "Safranbolu"),
    "849": ("Troya Arkeolojik Alanı", "Troya"),
    "1366": ("Selimiye Camii ve Külliyesi", "Selimiye"),
    "1405": ("Çatalhöyük Neolitik Alanı", "Çatalhöyük"),
    "1452": ("Bursa ve Cumalıkızık: Osmanlı İmparatorluğu'nun Doğuşu", "Bursa ve Cumalıkızık"),
    "1457": ("Bergama Çok Katmanlı Kültürel Peyzaj Alanı", "Bergama"),
    "1018": ("Efes", "Efes"),
    "1488": ("Diyarbakır Kalesi ve Hevsel Bahçeleri Kültürel Peyzajı", "Diyarbakır Surları"),
    "1518": ("Ani Arkeolojik Alanı", "Ani"),
    "1519": ("Afrodisias", "Afrodisias"),
    "1572": ("Göbeklitepe", "Göbeklitepe"),
    "1622": ("Arslantepe Höyüğü", "Arslantepe"),
    "1669": ("Gordion", "Gordion"),
    "1694": ("Orta Çağ Anadolu'sunun Ahşap Hipostil Camileri", "Ahşap camiler"),
    "1731": ("Sardes ve Bin Tepe Lidya Tümülüsleri", "Sardes"),
}
CATEGORY_TR = {"Cultural": "Kültürel", "Natural": "Doğal", "Mixed": "Karma"}
UNI_TYPE_TR = {"DEVLET": "Devlet", "VAKIF": "Vakıf", "VAKIF MYO": "Vakıf MYO"}


def slug(name: str) -> str:
    """A stable id from a name: Turkish letters folded, words joined by hyphens ("Selçuk Üniversitesi" →
    "selcuk-universitesi"), so a university keeps its id when the ranking changes."""
    return "-".join(k for k in (tr_key(w) for w in re.split(r"[^\w]+", name)) if k)


def rules(n_unesco: int, skipped_parks: list[str]) -> list[dict]:
    skipped = (" Tablodaki konumu hatalı ya da eksik olduğu için gösterilemeyenler: " + ", ".join(skipped_parks) + "."
               if skipped_parks else "")
    return [
        {"id": "unesco", "kind": "landmark", "text":
            f"Türkiye'deki {n_unesco} UNESCO Dünya Mirası alanının tamamı, listeye giriş sırasıyla numaralı. Birden "
            "çok parçadan oluşan alanlar, UNESCO'nun merkez noktasına en yakın parçada gösterilir."},
        {"id": "national_park", "kind": "natural", "text":
            f"Alanı en büyük {N_PARKS} millî park (DKMP, 2025). Ziyaretçi sayısı yayımlanmadığı için alana göre "
            "sıralanır; tablodaki konumu kendi iline düşmeyen parklar haritaya konmaz." + skipped},
        {"id": "university", "kind": "university", "text":
            f"Örgün öğretim öğrenci sayısı (birinci ve ikinci öğretim) en yüksek {N_UNIS} üniversite (YÖK). Açık ve uzaktan "
            "öğretim öğrencileri sıralamaya katılmaz. Üniversiteler gerçek kampüs konumlarında değil, bulundukları illerin "
            "merkezlerinde gösterilir."},
    ]


def _nearest(points: list[list[float]], lon: float, lat: float) -> tuple[float, float]:
    if not points:
        return lon, lat
    return tuple(min(points, key=lambda p: (p[0] - lon) ** 2 + (p[1] - lat) ** 2))


class Placer:
    """x/y → a free Turkish land cell (the hex there, or the nearest free one within FREE_RINGS rings)."""

    def __init__(self, world: dict, grid: HexGrid):
        self.owner, self.grid, self.taken = world["owner"], grid, set()

    def _d2(self, c, x, y):
        cx, cy = self.grid.center(*self.grid.col_row(c))
        return (cx - x) ** 2 + (cy - y) ** 2

    def __call__(self, x: float, y: float):
        cell = land_cell(x, y, self.owner, self.grid)
        if cell < 0:
            return None
        if cell in self.taken:
            seen, frontier, cell = {cell}, [cell], -1
            for _ in range(FREE_RINGS):
                ring = [n for c in frontier for n in self.grid.neighbours(c) if n not in seen]
                seen.update(ring)
                free = [n for n in dict.fromkeys(ring) if self.owner[n] >= 0 and n not in self.taken]
                if free:
                    cell = min(free, key=lambda n: self._d2(n, x, y))
                    break
                frontier = ring
            if cell < 0:
                return None
        self.taken.add(cell)
        x, y = round(x, 1), round(y, 1)
        if self.grid.cell_at(x, y) != cell:
            x, y = (round(v, 1) for v in self.grid.center(*self.grid.col_row(cell)))
        return x, y, cell


def make_wonders(unesco: list[dict], parks: list[dict], unis: list[dict], world: dict, grid: HexGrid,
                 proj: MapProjection, cities: list[dict]) -> dict:
    place = Placer(world, grid)
    plates = [s["fips"] for s in world["states"]]
    city_of = city_of_districts(cities)
    city_xy = {c["id"]: (c["x"], c["y"]) for c in cities if c.get("kind") == "city"}
    out: list[dict] = []

    def add(id, name, short, kind, rule, rank, metrics, x, y):
        p = place(x, y)
        if p is None:
            print(f"    {name}: no free Turkish hex nearby, left out")
            return
        x, y, cell = p
        k = world["county"][cell]
        geoid = world["counties"][k]["geoid"] if k >= 0 else None
        out.append({"id": id, "name": name, "short": short, "kind": kind, "rule": rule, "rank": rank,
                    "metrics": metrics, "x": x, "y": y, "cell": cell, "county": geoid,
                    "cbsa": city_of.get(geoid) if geoid else None, "state": plates[world["owner"][cell]],
                    "cells": None, "curated": False})

    for rank, s in enumerate(sorted(unesco, key=lambda s: (s["year"], int(s["id"]))), 1):
        name, short = UNESCO_TR[s["id"]]
        add(f"unesco-{s['id']}", name, short, "landmark", "unesco", rank,
            {"category": CATEGORY_TR.get(s["category"], s["category"]), "year": s["year"]},
            *proj(*_nearest(s["points"], s["lon"], s["lat"])))

    placed, skipped = [], []
    for p in sorted(parks, key=lambda p: -p["ha"]):
        if len(placed) == N_PARKS:
            break
        (placed if p["lon"] is not None else skipped).append(p)
    for rank, p in enumerate(placed, 1):
        add(f"park-{p['code']}", p["name"], p["name"].removesuffix(" Milli Parkı"), "natural", "national_park", rank,
            {"ha": p["ha"], "declared": p["declared"]}, *proj(p["lon"], p["lat"]))

    for rank, u in enumerate(sorted(unis, key=lambda u: -u["campus"])[:N_UNIS], 1):
        add(f"univ-{slug(u['name'])}", u["name"], u["name"].removesuffix(" Üniversitesi"), "university", "university", rank,
            {"students": u["campus"], "all_students": u["students"], "type": UNI_TYPE_TR.get(u["type"], u["type"])},
            *city_xy[u["plate"]])

    for rule in ("unesco", "national_park", "university"):  # renumber after any site left out
        for k, x in enumerate(sorted((x for x in out if x["rule"] == rule), key=lambda x: x["rank"]), 1):
            x["rank"] = k
    return {"version": 1, "sources": ["unesco_whc", "dkmp_milli_park", "yok_ogrenci"], "rules": rules(len(unesco), [p["name"].removesuffix(" Milli Parkı") for p in skipped]),
            "national": {"unesco_sites": len(unesco), "national_parks": len(parks),
                         "national_parks_ha": sum(p["ha"] for p in parks), "universities": len(unis),
                         "university_students": sum(u["students"] for u in unis)},
            "wonders": out}


def build() -> None:
    world = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    proj = MapProjection(**load_interim("_world")["projection"])
    pay = {n: load_interim_payload(n) for n in ("unesco_whc", "dkmp_milli_park", "yok_ogrenci")}
    doc = make_wonders(pay["unesco_whc"]["data"]["sites"], pay["dkmp_milli_park"]["data"]["parks"],
                       pay["yok_ogrenci"]["data"]["universities"], world, HexGrid(**world["grid"]), proj, cities)
    doc["vintage"] = {"unesco": pay["unesco_whc"].get("vintage"), "parks": pay["dkmp_milli_park"].get("vintage"),
                      "universities": pay["yok_ogrenci"].get("vintage")}
    write_web("wonders.json", doc)
    print(f"    {len(doc['wonders'])} wonders: {dict(Counter(x['rule'] for x in doc['wonders']))}; "
          f"parks without a valid point: {pay['dkmp_milli_park']['data'].get('unplaced')}")


KINDS = {"natural", "university", "landmark"}


def check(web_dir) -> list[tuple[str, str]]:
    path = Path(web_dir) / "wonders.json"
    if not path.exists():
        return [("NOTE", "wonders.json not built (optional)")]
    d = json.loads(path.read_text())
    if "unesco" not in {r.get("id") for r in d.get("rules") or []}:
        return [("NOTE", "wonders.json not built from the Türkiye rules: checks skipped")]
    wpath = Path(web_dir) / "world.json"
    owner = json.loads(wpath.read_text())["owner"] if wpath.exists() else None
    bad, ranks = [], Counter()
    cells = Counter(x.get("cell") for x in d["wonders"])
    for x in d["wonders"]:
        if x.get("kind") not in KINDS:
            bad.append(f"{x.get('id')}: kind {x.get('kind')!r}")
        if owner is not None and not (isinstance(x.get("cell"), int) and owner[x["cell"]] >= 0):
            bad.append(f"{x.get('id')}: cell not on Turkish land")
        if cells[x.get("cell")] > 1:
            bad.append(f"{x.get('id')}: shares its hex")
        ranks[(x["rule"], x["rank"])] += 1
    bad += [f"duplicate rank {k}" for k, v in ranks.items() if v > 1]
    by = Counter(x["rule"] for x in d["wonders"])
    out = [("FAIL", f"wonders.json: {m}") for m in bad[:12]]
    if not bad:
        out.append(("PASS", f"wonders.json: {len(d['wonders'])} simge yer ({', '.join(f'{v} {k}' for k, v in by.items())})"))
    if by.get("unesco", 0) != d["national"]["unesco_sites"]:
        out.append(("WARN", f"wonders.json: {by.get('unesco', 0)} of {d['national']['unesco_sites']} UNESCO sites placed"))
    return out
