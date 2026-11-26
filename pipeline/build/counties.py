"""The district table (counties.json): one row per world.json district (ilçe), in its order —
2025 population, area from the HDX rings (equal-area), density, 2024→2025 growth, land-cover shares of the hexes it
owns, the cities.json city or town that holds it and its representative hex."""

from __future__ import annotations

import json

from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web
from .lenses import district_stats
from .resources import city_of_districts

REQUIRES = ["_world", "world.json", "cities.json", "hdx_cod_ab", "tuik_adnks_ilce"]
PRODUCES = ["counties.json"]

COLUMNS = ["geoid", "name", "state", "population", "land_km2", "density", "growth", "forest", "crop", "developed",
           "cbsa", "cell"]


def _f(key, label, fmt, unit, source, description, higher_is="neutral"):
    return {"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher_is, "source": source,
            "description": description}


FIELDS = [
    _f("geoid", "Kod", "text", None, "hdx_cod_ab", "İlçenin HDX kodu (TUR + plaka + sıra)."),
    _f("name", "İlçe", "text", None, "hdx_cod_ab", "İlçe adı."),
    _f("state", "İl", "text", None, "hdx_cod_ab", "İlin plaka kodu."),
    _f("population", "Nüfus", "int", "kişi", "tuik_adnks_ilce", "İlçe nüfusu, 2025 (ADNKS)."),
    _f("land_km2", "Alan", "km2", "km²", "hdx_cod_ab", "İlçe sınırlarının alanı (eşit alanlı izdüşüm)."),
    _f("density", "Yoğunluk", "float", "kişi / km²", "tuik_adnks_ilce", "Km² başına nüfus."),
    _f("growth", "Nüfus artışı", "pct", None, "tuik_adnks_ilce", "2024'ten 2025'e nüfus değişimi."),
    _f("forest", "Orman", "pct", None, "worldcover", "İlçenin altıgenlerinde orman payı (ESA WorldCover)."),
    _f("crop", "Tarım arazisi", "pct", None, "worldcover", "İlçenin altıgenlerinde ekili arazi payı."),
    _f("developed", "Yapılaşma", "pct", None, "worldcover", "İlçenin altıgenlerinde yapılaşmış arazi payı."),
    _f("cbsa", "Şehir", "text", None, "tuik_adnks_ilce", "İlçeyi içeren şehrin ya da ilçe merkezinin kimliği."),
    _f("cell", "Altıgen", "int", None, "hdx_cod_ab", "İlçeyi temsil eden altıgen."),
]


def plate_of(geoid: str) -> str:
    """The province plate ("34") of a TÜİK district geoid ("TUR034017"): the code after TUR is three digits."""
    return f"{int(geoid[3:6]):02d}"


def make_counties(world_i: dict, wj: dict, stats: list[dict], cities: list[dict]) -> list[list]:
    city_of = city_of_districts(cities)
    pct = world_i.get("pct") or {}
    cells: dict[int, list[int]] = {}
    for i, k in enumerate(world_i["county"]):
        if k >= 0:
            cells.setdefault(k, []).append(i)
    rows = []
    for k, c in enumerate(wj["counties"]):
        s = stats[k]
        own = cells.get(k) or []  # a district smaller than a hex has no cover of its own (its stand-in hex is a neighbour's)
        cover = {key: round(sum(pct[key][i] for i in own) / len(own) / 100, 3) if own and key in pct else None
                 for key in ("forest", "crop", "developed")}
        area = round(s["area_km2"], 1)
        rows.append([c["geoid"], c["name"], plate_of(c["geoid"]), s["pop"], area,
                     round(s["pop"] / area, 1) if s["pop"] is not None and area > 0 else None,
                     round(s["pop"] / s["pop_prev"] - 1, 4) if s["pop"] and s["pop_prev"] else None,
                     cover["forest"], cover["crop"], cover["developed"], city_of.get(c["geoid"]),
                     world_i["district_cell"][k]])
    return rows


def build() -> None:
    world_i = load_interim("_world")
    wj = json.loads((WEB_DATA / "world.json").read_text(encoding="utf-8"))
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    rows = make_counties(world_i, wj, district_stats(world_i, wj), cities)
    write_web("counties.json", {"vintage": load_interim_payload("tuik_adnks_ilce").get("vintage") or "",
                                "fields": FIELDS, "columns": COLUMNS, "rows": rows})
    print(f"    {len(rows)} districts, {sum(r[3] or 0 for r in rows):,} people")
