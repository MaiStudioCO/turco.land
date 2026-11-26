# Data contracts (v2)

The pipeline (Python) and the browser (web/js) agree on these files in `web/data/`. Change a contract here first, then on
both sides. All coordinates are **map km**: Albers equal-area fitted to Türkiye (`pipeline/core/region.py`), origin top-left, y **down** (see `pipeline/core/geo.py`).
Per-cell arrays have length `grid.cols * grid.rows`, with index `row * cols + col` (pointy-top, odd-r layout, see
`pipeline/core/hexgrid.py` ⇄ `web/js/hex.js`). `null` always means "no data". Never write `0` as a stand-in for "unknown".

User-facing text in the files (names, rules, descriptions, notes, units) is Turkish; keys and ids are not.

### What the key names mean

The JSON keeps generic key names: `states` are the 81 iller, `counties` the 973 ilçeler, `metros` and `cbsa` the
cities.json şehirler. This section is the only place that maps them; the rest of this document uses the key names as
they appear in the files.

| Key name in the files | Means here | Id |
|---|---|---|
| `state`, `states`, `fips`, `abbr` | il (province), 81 of them | the two-digit **plate** code, `"06"` |
| `county`, `counties`, `geoid` | ilçe (district), 973 of them | the HDX pcode, `"TUR006001"` |
| `city`, `metro`, `cbsa` | şehir: a cities.json entry (an il's city or a town) | a cities.json `id` |

* **Il.** world.json and states.json carry both keys `fips` and `abbr`; both hold the plate (`"06"`), and
  `name` is the official name (`"Ankara"`, `pipeline/core/provinces.py`). Every other file names a province by its
  plate in a key called `state` (or `plate` in citizens.json `origins`). Provinces are sorted by plate.
* **Ilçe.** `geoid` is the HDX pcode: `TUR` + a 3-digit province code + a 3-digit district code (`"TUR034017"`). The
  plate is `int(geoid[3:6])` zero-padded to 2 digits (`counties.plate_of`: `"TUR034017"` → `"34"`). `name` is TKGM's
  spelling (central districts are `"Merkez"`). Districts are sorted by pcode.
* **Şehir.** The city of an il (its il merkezi plus the districts of its built-up area, `kind: "city"`) has the
  plate as its `id` (`"06"`). A town (`kind: "town"`, a large district outside every city) has its district's pcode
  as its `id` (`"TUR041006"`). A key called `cbsa` (resources, counties, wonders) or `city` (infrastructure, the URL
  hash) holds one of these ids.
* **`owner = -2`** (foreign land) is never named anywhere: no country names in world.json or any interim.

## Pipeline conventions

* **Sources** (`pipeline/sources/*.py`) are discovered automatically: any `Source` subclass with `info = SourceInfo(...)`.
  `process()` returns a dict. It may include `"vintage"` (str) and `"_files"` (list of raw-file paths relative to
  `data/raw/<id>/` that this processing actually used; the Almanac cites only those).
* **Builders** (`pipeline/build/*.py`) are discovered automatically: a module with `REQUIRES`, `PRODUCES` and `build()`.
  They run in dependency order. Interims made by builders start with `_`. Helpers without `build()` (`economy.py`,
  `places.py`) are fine.
* The **`_world` interim** (made by `world`) holds: `grid`, `projection` (`MapProjection` kwargs), `owner`, `county`,
  `county_samples` (7 district indices per Turkish land cell, `[]` for other cells; sample 0 = centre), `district_cell`
  (one land cell per district, same order as `counties`: the cell under the district's representative point if its
  province owns it, else the province's nearest land cell; districts smaller than a hex are only reachable this way),
  `names_unmatched`, `states` (plate list, same order as world.json states), `counties` (pcode list), `water`, `cover`,
  `pct` (same as world.json). Builders that need to know whether a cell is land must use `owner[cell] >= 0`.
* **TÜİK districts.** TÜİK tables label districts by name, not pcode. `places.match_tuik_districts` matches a TÜİK label
  to a map district within the same province (a leading province name and a trailing parenthesis are dropped,
  `"<İl> Merkez"` → `Merkez`). Use it instead of matching names yourself.
* Python is **standard library only**. Downloads go through `Source.download()` (or `Source.download_prefix()` for the
  leading block of a big sorted file), which cache them and record provenance in `data/raw/<id>/manifest.json`;
  `Source.discard(rel_path)` forgets a cached file that turned out to be bad. All three wrap `core.fetch`.
* Under `--offline` (`core.fetch.OFFLINE`, `Source.offline`) sources skip discovery requests and use the newest complete
  cached data; a download of a file that is not cached raises `OfflineError`.
* **Builder checks.** Any module in `pipeline/build/` may define `check(web_dir: Path) -> list[(level, message)]`, level one
  of `PASS`, `NOTE`, `WARN`, `FAIL`. `pipeline check` discovers and runs them after its own checks (section "builder
  checks", each line prefixed with the module name), so a new builder never edits `pipeline/check.py`. Rules: read only
  `web_dir` (tests point it at a tiny synthetic dataset); report a **missing output as a NOTE** (never WARN/FAIL: the unit
  tests run every discovered check against a dataset without your files); a check that raises is reported as a FAIL.
  Validate your file's shape against this document (keys, types, null rules, cell ranges against world.json) and add a
  short data-quality summary (counts, coverage) as PASS/NOTE lines.
* **Required files** (`pipeline/check.py` `REQUIRED`): world, cities, states, nation, lenses, sources. Everything else is
  optional.

## world.json

```jsonc
{
  "version": 2,
  "grid": {"radius": 8.0, "cols": 142, "rows": 94},
  "width": 1950.1, "height": 1105.5, "margin": 80.0,
  "projection": {"min_x": -872.17, "max_y": 434.18, "margin": 80.0,
                 "albers": {"lat1": 37.0, "lat2": 41.0, "lat0": 39.0, "lon0": 35.0}},
                     // MapProjection kwargs: the browser art turns cell centres back into lon/lat with it
  "owner":  [int],   // -1 water, -2 foreign land (neighbouring countries, Aegean islands, Cyprus; never named), >=0 index into states
  "county": [int],   // index into counties, -1 if none
  "elev":   [int],   // metres. Land: mean of land samples only. Water: mean of the hex's ETOPO samples below sea
                     // level (its depth, <= 0); lakes: min(mean, 0); -4000 where ETOPO has no samples
  "elev_max": [int], // optional: metres, the highest land sample in the hex (0 for water); the art uses it for snow
  "water":  [int],   // 0 land, 1 open sea, 2 coastal water (next to land or shallower than 200 m), 3 lake
  "relief": [int],   // 0 flat, 1 hills, 2 mountains, 3 peaks (alpine). 0 for water. A hex whose lower 60% of land
                     // samples is flat lowland (spread < 60 m, under 400 m) is eased one class (valley floors)
  "cover":  [int],   // land-cover id (see tables.cover). 0 = none (water, foreign land, no WorldCover land samples)
  "pct": {           // share of the cell's land samples, 0..100 ints (Turkish cells; 0 elsewhere)
    "forest": [int], "crop": [int], "grass": [int], "shrub": [int],
    "wetland": [int], "developed": [int]   // no "pasture": WorldCover has no such class (pasture counts as grass)
  },
  "tables": {
    "water":  [{"id": 0, "name": "Kara", "rule": "..."}, {"id": 1, "name": "Açık deniz", "color": "#1b4266", "rule": "..."}, ...],
    "relief": [{"id": 0, "name": "Düzlük", "rule": "..."}, ...],
    "cover":  [{"id": 3, "key": "forest_mixed", "name": "Orman", "color": "#...", "worldcover": [10], "rule": "..."}, ...],
    "notes":  {"water": "...", "relief": "...", "cover": "..."}   // how each table was derived (Turkish)
  },
  "states":   [{"fips": "01", "abbr": "01", "name": "Adana"}],
  "counties": [{"geoid": "TUR001001", "name": "Aladağ"}],
  "rivers":   [{"name": "Ceyhan", "rank": 9, "pts": [x0, y0, x1, y1, ...]}]   // clipped to the map; name null
                                                                              // outside Türkiye's river table
}
```

Relief classes (`tables.relief` rules): 0 when the elevation standard deviation in the hex is under 60 m; 1 at ≥ 60 m;
2 at ≥ 180 m or a mean ≥ 2,300 m; 3 at a mean ≥ 2,700 m.

Cover ids (fixed): 0 none · 1 forest_deciduous · 2 forest_evergreen · 3 forest_mixed · 4 scrub · 5 grassland ·
6 pasture · 7 cropland · 8 wetland · 9 urban · 10 barren · 11 ice. turco.land uses 0, 3, 4, 5, 7, 8, 9, 10, 11
(ESA WorldCover has no forest types and no pasture; ids 1, 2 and 6 stay reserved for the art).
Dominant cover per cell = the largest group among its land samples (WorldCover 10 forest · 20 scrub · 30+100 grassland ·
40 cropland · 90+95 wetland · 60 barren · 70 ice; 80 water and no-data ignored). A cell is **urban** if WorldCover 50
(built-up) ≥ 30% of land samples.

## cities.json

Built by `pipeline/build/cities.py` (with `places.py` for the city and town rules). A list sorted by population,
descending: one **city** per il (81) and the **towns** (60 today).

```jsonc
{
  "id": "06", "kind": "city", "scope": "province",
  "name": "Ankara", "full": "Ankara (il geneli)",
  "states": ["06"], "metro": true, "capital": true,   // metro: a büyükşehir il; capital: Ankara only
  "x": 755.2, "y": 420.0, "cell": 5024,              // banner position and land cell (map km)
  "population": 5910320, "employed": 1367744,
  "yields": {"food": 6880, "production": 447316, "gold": 4672844054987, "science": 202963, "culture": 108289},
  "jobs": {"agriculture": 6880, "mining": 6951, "manufacturing": 256334, "...": 0},   // keys = nation.industries
  "median_income": null, "median_rent": null, "home_value": null, "unemployment": null, "rent_burden": null,
  "gdp": 4672844054987, "gdp_year": 2024,
  "gdp_by_industry": {"agriculture": 63775913501, "industry": 133958495880, "...": 0},  // keys = nation.gdp_industries
  "growth": 0.0436, "growth_years": [2020, 2025],
  "city_population": 5293367,
  "counties": ["TUR006002", "TUR006007", "TUR006010", "..."],   // pcodes of the city's districts
  "footprint": [4599, 4739, 4740, "..."],                         // sorted land cells of those districts
  "pop_series": {"2007": 4466756, "...": 0, "2025": 5910320},     // TÜİK ADNKS, whole il
  "ranks": {"population": 2, "gdp": 2, "gdp_per_capita": 3, "growth": 22,
            "food": 5, "production": 2, "gold": 2, "science": 2, "culture": 3},
  "peers": ["35", "16", "07", "42", "01"]
}
```

* **City figures are the whole il's** (`scope: "province"`): `population` (TÜİK ADNKS, latest year), `employed` and
  `jobs` (SGK 4/1-a insured persons by the workplace's il and NACE division, `economy.py`), `gdp` and `gdp_by_industry`
  (TÜİK il GSYH, whole Turkish lira at current prices, `gdp_year` its year). `employed` is the sum of all SGK divisions;
  a `jobs` key is null when any of its divisions is not reported.
* **Yields** are defined once in `economy.py` and listed in nation.json `yields`: food, production, science and culture
  are SGK workers in the listed industries (`unit: "workers"`); gold is the il's GSYH (`unit: "try"`).
* `median_income`, `median_rent`, `home_value`, `unemployment` and `rent_burden` are keys with no Turkish province
  data: always `null`.
* **City placement.** The banner `cell` is the most built-up hex of the il's merkez ilçe (the district of the
  valilik); if another city already holds it, the nearest free cell of the same il within 2 rings. `x`/`y` is that
  cell's centre.
* **`counties`** (the city's districts) follow `nation.json.rules.metro`: the merkez ilçe plus every district of the
  same il with at least 100,000 people that touches the continuous built-up area (hexes whose land is ≥ 10% built up,
  ESA WorldCover) grown from the merkez ilçe. `city_population` is the summed ilçe-merkezi population of those
  districts. **`footprint`** = the land cells (`owner >= 0`) whose `world.county` is one of them, plus the city's own
  `cell`, so it is never empty.
* **Towns** (`kind: "town"`, `nation.json.rules.town`): districts with at least 100,000 people that are not part of
  any city. `id` is the district pcode, `counties` is that one district, `footprint: [cell]`, `full` is
  `"Gebze (Kocaeli)"`. `population` is the ilçe-merkezi population (`scope: "district_center"`), except in büyükşehir
  provinces, where TÜİK has no belde/köy split and the figure is the whole district's (`scope: "district"`). Every
  other figure is `null` (`yields` and `jobs` keep their keys with null values), `growth`, `growth_years` and
  `pop_series` are null, `ranks` are all null and `peers: []`.
* **`ranks`**: 1 = highest, among `kind: "city"` only, for `population`, `gdp`, `gdp_per_capita` (`gdp / population`),
  `growth` (1 = fastest growing) and each yield key; `null` where the value is null; non-null ranks are a permutation
  of 1..N.
* **`peers`**: the 5 other cities (not towns) whose population is closest to this one's, by |log(p / q)|, nearest first.

**Growth** (cities, states and `nation.nation`): `growth = population(latest) / population(latest − 5) − 1`, a fraction
(0.0436 = +4.36%), from the city's own `pop_series` (TÜİK ADNKS, whole il), with `growth_years = [latest − 5, latest]`
(today `[2020, 2025]`). It is null when either year is missing. `check` fails if |growth| > 25%, if rows disagree on
`growth_years`, if `growth_years` does not end at nation.json `year`, or if a state or the nation has no growth while
`growth_years` is set. District growth (counties.json and the `growth` lens) is a different, one-year figure.

## states.json

Built by `pipeline/build/states.py`. A list of the 81 iller in world.json `states` order. Each record has `fips`,
`abbr` (both the plate), `name`, the same economic fields as its city (`population`, `employed`, `yields`, `jobs`, the
five null medians, `gdp`, `gdp_year`, `growth`, `growth_years`) plus `scope: "province"`,
`gdp_by_industry` and `city_population`, and these Türkiye fields:

```jsonc
{
  "fips": "06", "abbr": "06", "name": "Ankara",
  "...": "economic fields as in cities.json",
  "median_age": 36.4,
  "net_migration_rate": 5.2,
  "household_size": 2.9,
  "universities": {"count": 21, "students": 331580, "all_students": 363073},
  "land": {"forest": 0.102, "crop": 0.414, "grass": 0.42, "shrub": 0.0, "wetland": 0.0, "developed": 0.023},
  "label": {"x": 741.3, "y": 396.0, "angle": 0.0, "size": 31.5},
  "energy": {"unit": "MW", "total": 1418,
             "by_type": {"hydro": 0, "coal_plant": 620, "gas_plant": 798, "geothermal": 0, "wind": 0, "solar": 0},
             "sites": {"hydro": 0, "coal_plant": 1, "gas_plant": 1, "geothermal": 0, "wind": 0, "solar": 0},
             "note": "Haritadaki büyük santrallerin kurulu gücü (MW), ilin tüm üretimi değildir. ..."},
  "ranks": {"food": 5, "production": 2, "gold": 2, "science": 2, "culture": 3},
  "gdp_per_capita": 796863, "gdp_per_capita_year": 2024
}
```

`median_age` (TÜİK NIP, latest year), `net_migration_rate` (‰, NIP UlkeIciGoc), `household_size` (persons per household,
NIP latest year, or null), `universities` (`{count, students, all_students}` from YÖK: `students` are örgün, birinci +
ikinci öğretim; `all_students` add açık and uzaktan öğretim; zeros for a province with no university; null when
`yok_ogrenci` is missing), `gdp_per_capita` and `gdp_per_capita_year` (the province's GSYH ÷ its population of the
GSYH's own year, from lenses.gdp_per_capita), `land` (world `pct` keys present: no `pasture`), `label` (font size
clamped to 5..110 km) and `energy` (mapped capacity from resources.json, or null). `ranks` cover the yield keys (null
where the yield is null).

* **`land`**: land-cover shares as **0..1 fractions**: the mean of world.json `pct` over the il's cells
  (`owner == index`) that have land-cover samples (`cover > 0`). `null` for an il without such cells (none today).
* **`label`**: an optional suggested anchor for the big il name: `angle` in degrees clockwise (horizontal unless a
  tilt of at most 45° along a clearly elongated il allows a much bigger name), `size` a suggested font height in map km.
  The 5 km minimum can still exceed the smallest iller, so the frontend should clamp or hide those labels. `null` for an
  il without hexes (none today).
* **`energy`**: MW summed from resources.json items whose `state` is this il, for every resource type with unit `MW`
  (all such types appear; `0` means no mapped site). **It only counts the mapped plants above each type's threshold**
  (see resources.json), so it is **not** the il's total capacity; `note` says so for the UI. `sites` = number of
  mapped items per type. `energy` is `null` if resources.json was not built.
* **`ranks`**: `{yieldKey: 1..81}` (1 = largest) among iller with a non-null yield.

## nation.json

Written by `pipeline/build/cities.py`.

```jsonc
{
  "vintage": "TÜİK ADNKS 2025 · SGK 4/1-a 2025", "year": 2025,
  "gdp_vintage": "TÜİK il GSYH 2024, cari fiyatlarla",   // or null
  "nation": { /* the economic shape of a city, for Türkiye; growth_years [2020, 2025] */ },
  "yields": [{"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Gıda", "color": "#7fbf3f",
              "unit": "workers", "industries": ["agriculture"], "description": "..."}],   // unit workers|try
  "industries": {"agriculture": "Tarım, ormancılık ve balıkçılık", "...": "..."},          // SGK industry keys
  "gdp_industries": {"agriculture": "Tarım, ormancılık ve balıkçılık", "industry": "...", "...": "..."},
  "rules": {"metro": "Şehir: ...", "town": "İlçe merkezi: ..."}                            // quote in the UI
}
```

`year` is the ADNKS population year (the year the panels show); `nation.population` is Türkiye's ADNKS total,
`nation.employed` all SGK 4/1-a insured persons, `nation.gdp` the national GSYH of `gdp_year`. The keys
`median_income`, `median_rent`, `home_value`, `unemployment` and `rent_burden` are still present in `nation` and are
always `null`. `check` requires `vintage` (string), `year` (int), `gdp_vintage` (string or null), each yield's `unit`
in workers|usd|try with a #hex `color`, and `industries` as `{key: label}`.

## lenses.json

Produced by `pipeline/build/lenses.py`.

```jsonc
{
  "vintage": "İl ve ilçelere göre nüfus (ADNKS), 2025 (...)",
  "groups": [{"id": "nufus", "name": "Nüfus"}, {"id": "refah", "name": "Refah"}, {"id": "bilgi", "name": "Bilim ve eğitim"},
             {"id": "cografya", "name": "Coğrafya"}, {"id": "deprem", "name": "Deprem"}],
  "lenses": [{
    "id": "density", "group": "nufus", "name": "Nüfus yoğunluğu", "icon": "l-people", "emoji": "👥",
    "unit": "kişi / km²", "format": "int", "scale": "log", "domain": [5.9, 690],
    "ramp": ["#1b1035", "..."], "higher_is": "neutral", "source": "tuik_adnks_ilce", "description": "...",
    "values": [number|null],       // per cell; null on every cell that is not Turkish land
    "note": "..."                  // optional: a short caveat the legend always shows
  }]
}
```

`format` is one of `int`, `usd`, `try`, `pct`, `float`, `minutes`, `years`, `category` (`check.py` `LENS_FORMATS`); turco.land
uses `int`, `try`, `pct`, `float` and `years`. `pct` values are **0..1 fractions**. `scale` is `log` or `linear`,
`higher_is` `good`, `bad` or `neutral`. `domain` is the 2nd–98th percentile of the hex values rounded outward to two
significant digits (lo > 0 on a log scale); the two lenses on the diverging ramp (`growth`, `migration`) get a
symmetric domain `[-m, m]`. Every `description` ends with a sentence saying so.

The 13 lenses as built, in file order:

| id | group | unit | format | scale | source | values |
|---|---|---|---|---|---|---|
| `density` | nufus | `kişi / km²` | int | log | tuik_adnks_ilce | district population ÷ district area (HDX rings, equal-area); hex = mean over its land samples' districts, plus the people of a district too small to hold a sample at its `district_cell` |
| `growth` | nufus | `2024–2025 yıllık değişim` | pct | linear | tuik_adnks_ilce | district change 2024→2025; hex = mean over its samples' districts, weighted by district density |
| `age` | nufus | `yıl` | years | linear | tuik_nip | il median age |
| `elder` | nufus | `nüfus içindeki payı` | pct | linear | tuik_adnks_yas | il 65+ share (citizens.json age row) |
| `household` | nufus | `kişi` | float | linear | tuik_nip | il mean household size |
| `born_elsewhere` | nufus | `nüfus içindeki payı` | pct | linear | tuik_kayitli_il | share registered in another il (citizens.json nativity row) |
| `migration` | nufus | `‰` | float | linear | tuik_nip | il net internal migration rate |
| `gdp_pc` | refah | `₺ / kişi` | try | log | tuik_il_gsyh | il GSYH ÷ the same year's population (as states.json `gdp_per_capita`) |
| `university` | bilgi | `yetişkinlerin payı` | pct | linear | tuik_egitim | il `education.university_plus` from citizens.json |
| `forest` | cografya | `arazinin payı` | pct | linear | worldcover | world `pct.forest` / 100 |
| `farmland` | cografya | `arazinin payı` | pct | linear | worldcover | world `pct.crop` / 100 |
| `developed` | cografya | `arazinin payı` | pct | linear | worldcover | world `pct.developed` / 100 |
| `earthquakes` | deprem | `50 km içindeki M ≥ 5 depremler` | int | linear | usgs_deprem | count of earthquakes.json events of M ≥ 5 within 50 km of the hex centre |

* **Province lenses** (`age`, `elder`, `household`, `born_elsewhere`, `migration`, `gdp_pc`, `university`) put the
  il's value on every hex of the il; their `note` says so ("İl düzeyinde ..."). `gdp_pc`'s note adds that ADNKS
  counts the 31 December population, so it differs slightly from TÜİK's published per-person figure.
* `earthquakes` has a `note`: a count of epicentres, not a hazard map (it points to AFAD's official hazard map). The
  land lenses are null on Turkish cells without WorldCover samples (`cover == 0`).
* **Signs.** A `pct` lens must stay within -1..1, and only `growth` and `migration` may go below 0
  (`check.py` `SIGNED_PCT_LENSES`); every other pct lens is a share of something.

**Categorical lenses** (`"format": "category"`; none today, but the contract and `check` support them): each value
is an integer index into `categories` (or null); `"categories": [{"id", "name", "color", "description"?}]` (≥ 2), `ramp`
= the categories' colours in the same order, `"scale": "linear"`, `"domain": [0, n - 1]`. The legend shows swatches
(click one to show only it) and tooltips show the category name.

## resources.json

Built by `pipeline/build/resources.py` from the WRI Global Power Plant Database 2021 (`wri_gppd`). Every type is a
power-plant type in category `energy` with unit `MW`.

```jsonc
{
  "types": [{"id": "hydro", "name": "Hidroelektrik santrali", "category": "energy", "emoji": "💧", "icon": "r-hydro",
             "color": "#3fa7d6", "unit": "MW", "description": "Kurulu gücü en az 300 MW olan ...", "source": "wri_gppd"}],
  "items": [{"type": "hydro", "name": "Atatürk Barajı", "x": 1240.1, "y": 684.0, "cell": 8183, "value": 2400,
             "detail": "", "state": "63", "cbsa": null}],
  "summary": {
    "note": "Yalnızca haritadaki santrallerin toplamıdır: her türün bir büyüklük eşiği vardır. ...",
    "national": {"hydro": {"count": 12, "value": 11135, "unit": "MW"}, "...": {}},
    "states":   {"06": {"coal_plant": {"count": 1, "value": 620, "unit": "MW"}, "...": {}}}   // only types present
  }
}
```

* **Types** (in rank order, only those with at least one item): `hydro` (single plants ≥ 300 MW), `coal_plant`
  (≥ 300 MW), `gas_plant` (≥ 500 MW), and `geothermal`, `wind`, `solar`, which are summed per hex and shown where a hex
  reaches 50 MW. Oil-fired plants are left out. Thresholds are also in each type's `description`; WRI covers about half
  of Türkiye's installed capacity, which every description and `summary.note` say.
* **Items**: `value` = MW (rounded). A per-hex sum is named after its largest plant with `" (+n)"` and its `detail` says
  how many plants it holds; a single plant's `detail` is its year and owner when WRI has them, else `""`. WRI's English
  suffixes are turned into Turkish (`"... Dam"` → `"... Barajı"`). A plant just off the coast snaps to the nearest Turkish
  land hex within one ring; one further out is dropped. `x`/`y` are moved to the cell's centre when they fall outside
  `cell`. `state` = the plate of the il that owns `cell`; `cbsa` = the cities.json id whose districts hold the cell's
  district (a town wins over its il's city), or `null`. Items are sorted by type rank, then by `value` descending.
* The frontend draws at most one icon per cell at low zoom (the highest-ranked type wins) and may show more when zoomed in.
* **`summary`**: `national` has every type in `types`; `states` has, per plate with at least one item, the types present
  there. `value` is the sum of the items' `value`. `check` recomputes both from the items.

## counties.json

Built by `pipeline/build/counties.py`. One row per ilçe, in world.json `counties` order (973 rows), **column-oriented**:

```jsonc
{
  "vintage": "İl ve ilçelere göre nüfus (ADNKS), 2025 (...)",
  "fields": [{"key": "population", "label": "Nüfus", "format": "int", "unit": "kişi", "higher_is": "neutral",
              "source": "tuik_adnks_ilce", "description": "İlçe nüfusu, 2025 (ADNKS)."}],   // one per column, in order
  "columns": ["geoid", "name", "state", "population", "land_km2", "density", "growth", "forest", "crop", "developed",
              "cbsa", "cell"],
  "rows": [["TUR001001", "Aladağ", "01", 15839, 1339.6, 11.8, -0.0217, 0.614, 0.034, 0.0, null, 8023]]
}
```

`rows[i][j]` is column `columns[j]` of district i; `fields[j].key == columns[j]`. Allowed formats are the lens formats
except `category`, plus `text` and `km2` (`check.py` `COUNTY_FORMATS`).

| column | format | unit | value |
|---|---|---|---|
| `geoid` | text | | HDX pcode |
| `name` | text | | district name |
| `state` | text | | plate, `int(geoid[3:6])` zero-padded |
| `population` | int | `kişi` | TÜİK ADNKS, latest year |
| `land_km2` | km2 | `km²` | area of the HDX rings in the equal-area map projection, 1 decimal |
| `density` | float | `kişi / km²` | population ÷ `land_km2`, 1 decimal |
| `growth` | pct | | population(latest) / population(previous year) − 1, 4 decimals |
| `forest`, `crop`, `developed` | pct | | mean world.json `pct` / 100 over the hexes the district owns (`world.county == i`), 3 decimals |
| `cbsa` | text | | cities.json id of the city or town that holds the district, or null |
| `cell` | int | | representative land cell (`_world.district_cell`) |

* `growth` is stored with format `pct`, like the lens, and may be negative; the advisors show it as a signed
  percentage ("signed" format in `web/js/ext/advisors`). It is a one-year change, unlike the five-year city and il
  growth.
* A district that owns no hex (smaller than a hex, or its hexes went to a neighbour) has **null** `forest`, `crop` and
  `developed` (55 today), but it still has a `cell`: the stand-in hex from `_world.district_cell`, so it can be ringed
  and framed.
* `check` requires `geoid` to match `TUR\d{6}`, rows in world.json order, pct columns within -1..1 and a `cbsa` that is
  a cities.json id.

## Optional map-layer files

Every file below is **optional**: the app and `check` work without it, and each owning builder validates its own file with
a `check(web_dir)` (see Pipeline conventions). Shared rules:

* Top level has `"version": 1`, `"vintage"` (a human string, or `{part: string}`), and `"sources": [source ids]`
  (sources.json ids, so the Almanac can cite them).
* `cell` = a world.json cell index; a site's `cell` is a Turkish land cell (`owner >= 0`) unless stated. `x`, `y` = map
  km. `county` = a district pcode from world.json `counties` (or null), `state` = a plate, `cbsa` / `city` = a
  cities.json `id` (or null).
* Money is **Turkish lira** (whole ₺, not thousands); shares are 0..1 fractions; `null` = unknown, never `0`.
* Rules that pick things (semts, wonders, routes, earthquakes) are published inside the file as Turkish text (`rule` /
  `rules`) so the UI and the Almanac can quote them.
* **Loading** (browser): `infrastructure`, `wonders`, `trade` load eagerly right after the first frame (`EAGER_DATA` in
  `web/js/main.js`; keep each **under ~300 kB**); `citizens`, `districts`, `earthquakes` (and `counties`) load on demand
  with `app.loadData(name)`.

### citizens.json (lazy)

The people of each city as rows of little figures for the City View, built by `pipeline/build/citizens.py`. Rows are
the whole il's. Figures use **largest-remainder rounding** (each row's figures sum exactly to its `figures` count), so
the frontend only draws icons. About 130 kB.

```jsonc
{
  "version": 1, "vintage": "TÜİK ADNKS 2025 · SGK 4/1-a", "year": 2025,
  "sources": ["tuik_adnks_yas", "tuik_egitim", "tuik_kayitli_il", "sgk_yillik", "tuik_nip"],
  "figures": {"workforce": 20, "age": 10},          // icons per row (education and nativity have no figures)
  "rows": {"workforce": "Sigortalı çalışanlar, iş yerinin faaliyetine göre (SGK 4/1-a; meslek değil)", "...": "..."},
  "groups": {   // the categories of each row, in display order; each {key, label, icon, lines}
    "workforce": [{"key": "farmer", "label": "Çiftçi ve ormancı", "icon": "c-farmer", "lines": "SGK: tarım, ormancılık, balıkçılık"},
                  {"key": "maker"}, {"key": "builder"}, {"key": "service"}, {"key": "clerk"}, {"key": "engineer"},
                  {"key": "scholar"}, {"key": "healer"}],
    "age": [{"key": "child"}, {"key": "young"}, {"key": "midlife"}, {"key": "elder"}],
    "education": [{"key": "none"}, {"key": "primary"}, {"key": "high_school"}, {"key": "university"}, {"key": "graduate"}],
    "nativity": [{"key": "same_province"}, {"key": "other_province"}]
  },
  "rule": {"specialist_high": 1.5, "specialist_low": 0.67, "min_share": 0.01, "max_high": 4, "max_low": 2, "text": "..."},
  "national": { /* a row for Türkiye; "specialists": [] and no "reliable" */ },
  "cities": {"06": { /* a row */ }, "TUR041006": null}   // every cities.json id; towns are null
}
// a row (Ankara, shortened):
{
  "workforce": {"total": 1367744, "counts": {"farmer": 6880, "...": 0}, "shares": {"farmer": 0.005, "...": 0},
                "figures": {"farmer": 0, "maker": 4, "...": 0}},
  "age": {"total": 5910320, "counts": {...}, "shares": {...}, "figures": {...}, "median": 36.4},
  "education": {"total": 4733497, "counts": {...}, "shares": {...}, "unknown": 17626, "university_plus": 0.3327},
  "nativity": {"total": 5781687, "counts": {"same_province": 1631694, "other_province": 4149993}, "shares": {...},
               "origins": [{"plate": "19", "name": "Çorum", "count": 442275}, "..."], "same_province": 0.282},
  "specialists": [{"row": "education", "key": "graduate", "share": 0.057, "national": 0.03, "ratio": 1.89}],
  "reliable": true
}
```

* **workforce** = SGK 4/1-a insured persons grouped by the **workplace's activity**, not by occupation (farmer, maker,
  builder, service, clerk, engineer, scholar, healer; `lines` names the SGK industries of each). Civil servants (4/1-c)
  and the self-employed (4/1-b) are not counted.
* **age**: TÜİK ADNKS, child 0–14, young 15–29, midlife 30–64, elder 65+; `median` from TÜİK NIP (null on the national row).
* **education**: adults **15+** by the highest school finished (none, primary, high_school, university, graduate).
  TÜİK's "bilinmeyen" is `unknown` and is not in `total`. `university_plus` = (university + graduate) ÷ total, 4 decimals.
* **nativity**: Turkish citizens by the il they are registered in (nüfusa kayıtlı olunan il; not the place of birth):
  same_province, other_province; `same_province` = that share, `origins` = the top 3 other iller `{plate, name, count}`.
  The national row has neither.
* There is no **commute** row: TÜİK publishes no province commute table.
* Group `label`s are Turkish: the UI must read them from `groups`. `counts` are whole people; `shares` = count ÷ `total`,
  3 decimals. A row is null when its source is missing, never zeros. `reliable` is always `true`.
* **specialists**: categories of any row whose share is ≥ 1.5× (up to 4, strongest first) or ≤ 0.67× (up to 2) the
  national share; categories under 1% both in the city and nationally are skipped.

### districts.json (lazy)

Semts and city badges from SGK 4/1-a insured employees by NACE division (`sgk_yillik`) plus YÖK formal students
(`yok_ogrenci`), built by `pipeline/build/districts.py`. SGK publishes provinces, not districts, so every entry belongs to
an il's city (cities.json `kind: "city"`, id = plate); towns get no entry and the top-level `counties` is empty.
LQ (location quotient) = (il jobs in the semt's divisions ÷ il jobs) ÷ (the same Türkiye ratio). About 140 kB.

```jsonc
{
  "version": 1, "vintage": "SGK İstatistik Yıllığı 2025", "year": 2025, "sources": ["sgk_yillik", "yok_ogrenci"],
  "rule": {"min_lq": 1.25, "min_jobs": 500, "min_share": 0.01, "specialty_lq": 3.0, "specialty_jobs": 5000,
           "specialty_share": 0.005, "max_per_city": 4, "harbor_needs_port": true, "badge_lq": 4.0, "badge_share": 0.03,
           "college_share": 0.15, "text": "...(Turkish, quote this in the UI)...",
           "county_note": "SGK il altında bölüm verisi yayımlamaz: ilçe düzeyinde semt yoktur."},
  "catalog": [{
    "id": "campus", "name": "Kampüs", "icon": "d-campus", "color": "#4a7bd0",
    "divisions": ["72", "85", "62", "63"],              // NACE divisions summed for the semt's score
    "sub": {"72": "Ar-Ge", "85": "Eğitim", "62": "Yazılım", "63": "Bilgi hizmetleri"},   // specialities ("13+14" sums two)
    "badge": {"id": "scientific", "label": "Bilim şehri", "labels": {"62": "Teknoloji şehri", "...": "..."}},
    "description": "...", "caveat": "..." | null
  }],
  "industries": {"01": {"title": "Bitkisel ve hayvansal üretim ...", "national_emp": 116292}},   // 88 divisions
  "national": {"emp": 16943851, "avg_pay": null},
  "cities": {"16": {
    "emp": 733459, "avg_pay": null,
    "top": [{"division": "29", "emp": 70549, "lq": 6.68, "avg_pay": null, "oty_pct": null,
             "suppressed": 0, "lower_bound": false}],           // up to 8 divisions with ≥ 500 jobs, by LQ
    "districts": [{"id": "industrial_zone", "lq": 1.71, "emp": 309033, "share": 0.4213, "avg_pay": null,
                   "sub": "29", "sub_lq": 6.68, "sub_emp": 70549, "sub_lower_bound": false,
                   "via": "broad", "strength": 128332, "suppressed": 0, "lower_bound": false}],   // ≤ 4, strongest first
    "badge": {"id": "industrial", "label": "Otomotiv şehri", "district": "industrial_zone", "basis": "sgk",
              "text": "Otomotiv: ulusal istihdam payının 6,7 katı"}
  }},
  "counties": {}
}
```

* **Fixed-value keys**: `avg_pay`, `oty_pct` are always null, `suppressed` always 0, `lower_bound` always false
  (the City View still reads them). `industries[code].national_emp` is Türkiye's SGK count for the division.
* **cities** are keyed by plate (all 81). A city whose SGK total is missing would be `null` (none today).
* **Semts** (fixed ids, in this order): campus Kampüs (72, 85, 62, 63) · commercial_hub Çarşı (64, 65, 66, 68, 70) ·
  industrial_zone Sanayi bölgesi (05–09, 10–33) · harbor Liman (50, 52; needs a port in infrastructure.json) ·
  theater_square Sanat meydanı (90, 91, 59, 60) · entertainment_complex Eğlence ve turizm (55, 56, 79, 93) · aerodrome
  Havalimanı (51; needs an airport) · government_plaza Yönetim meydanı (84) · aqueduct Su kemeri ve baraj (35, 36).
* **Rule** (also in `rule.text`): a semt appears when its summed LQ ≥ 1.25 with ≥ 500 jobs or ≥ 1% of the il's
  jobs (`via: "broad"`), or when one of its specialities has LQ ≥ 3 with ≥ 5,000 jobs or ≥ 0.5% of the jobs (never under
  500; `via: "specialty"`). Ranked by `strength` (jobs above the national norm, emp − emp / LQ); up to 4.
* **Badge**: Başkent for Ankara (`basis: "capital"`); else the strongest semt, or agriculture (01–03), whose own LQ or
  speciality LQ is ≥ 4 with ≥ 3% of the jobs (`basis: "sgk"`); else Üniversite şehri when YÖK formal students are ≥ 15%
  of the population (`basis: "yok"`); else the strongest semt. Labelled by the speciality when its LQ ≥ 3. Tarım şehri
  has no semt (`district: null`). An il with no semt and no other badge has `badge: null`. Badges are not official titles.
* SGK 4/1-a leaves out civil servants (4/1-c) and the self-employed and farmers (4/1-b): public administration and
  farming look smaller than they are. No pay or year-on-year figures.

### infrastructure.json (eager)

Tile improvements: roads and rail rasterised onto hex links (no polylines), plus ports and airports as sites. Built by
`pipeline/build/infrastructure.py` from `natural_earth_roads` (NE 1:10m roads and railroads), `uab_limanlar` (UAB port
statistics) and `dhmi` (DHMİ airport statistics). About 50 kB.

```jsonc
{
  "version": 1,
  "vintage": {"roads": "Natural Earth", "rail": "Natural Earth", "airports": "DHMİ 2025 yıl sonu", "ports": "UAB 2025 Ocak-Aralık"},
  "sources": ["natural_earth_roads", "dhmi", "uab_limanlar"],
  "rules": {"roads": "...", "rail": "...", "airports": "...", "ports": "..."},   // selection rules, Turkish, quotable
  "road_classes": [{"id": "otoyol", "name": "Otoyol"}, {"id": "devlet", "name": "Devlet yolu"}],
  "rail_tiers": [{"id": "ana", "name": "Ana hat"}, {"id": "ikincil", "name": "İkincil hat"}],
  "hubs": {"L": "Büyük havalimanı (10 milyon+ yolcu)", "M": "Orta (2-10 milyon)", "S": "Küçük (0,5-2 milyon)",
           "N": "0,5 milyondan az yolcu"},
  "roads": [[1869, 2011, 1, "E87"]],   // [cell a, cell b, class index, route name or null]; a < b, neighbours, unique pair
  "rail": [[2291, 2433, 0]],           // [a, b, tier index]; a < b, neighbours, unique pair
  "ports": [{"id": "aliaga", "name": "Aliağa", "type": "coastal", "rank": 1,
             "tons": 88699276, "international": 72145807, "cabotage": 14796061, "transit": 1757408, "year": 2025,
             "x": 263.3, "y": 504.0, "cell": 5983, "county": "TUR035001", "city": null, "state": "35"}],   // by tons, desc
  "airports": [{"id": "istanbul", "name": "İstanbul", "private": true, "hub": "L",
                "passengers": 84513937, "passengers_prev": 80430740, "cargo_t": 2086241.341, "movements": 549296,
                "year": 2025, "x": 429.5, "y": 240.0, "cell": 2871, "county": "TUR034002", "city": "34", "state": "34"}]
                // by passengers, desc
}
```

* **Links** join **neighbouring** cells; a link is dropped when both ends are off Turkish land (`owner < 0`) or either
  end is foreign land (`owner == -2`). Each line is sampled every 2 km, gaps are filled by a hex line walk, and a cell
  the line only clips at a corner is dropped (so a road along a row boundary does not zigzag). A pair appears once,
  with its best class.
* **Road classes**: 0 `otoyol` = NE roads flagged `expressway`; 1 `devlet` = other NE roads of scale rank ≤ 7 typed
  Major Highway, Secondary Highway, Road or Beltway. Route names: a bare NE number becomes `O-n` (1–2 digits) or `D-n`
  (3 digits); otherwise the NE label (e.g. `E87`); where several share a link, O-roads and lower numbers win.
  **Rail tiers**: 0 `ana` = NE scale rank ≤ 5, 1 `ikincil` = 6–7. Natural Earth line work is map art, not statistics.
* **Ports**: one per UAB liman başkanlığı (a harbour-master area, not a single port), placed on the coastal hex of its
  district (the district's land hex with the most sea neighbours). `tons` = `international` (yurt dışı) + `cabotage` +
  `transit`, in **ton**, for `year`. `type` is always `coastal`; `rank` 1 = most tons.
* **Airports**: every DHMİ airport with passengers in `year`, placed on the most built-up hex of its district (district
  matches are hand-made, `core/places_tr.py`). `passengers` and `passengers_prev` (the year before) are people,
  `cargo_t` is cargo in **ton**, `movements` aircraft movements, `private` true for privately operated airports.
  `hub` from passengers: L ≥ 10 million, M ≥ 2 million, S ≥ 0.5 million, else N.
* `county` = the district pcode, `state` = its plate, `city` = the cities.json id of the **city** (`kind: "city"`)
  whose districts include it, else null (towns are not used here).

### trade.json (eager)

Migration routes (göç yolları) between iller, drawn like strategy-map trade routes. The file and its layer id are named
`trade`; `"kind": "migration"` says what it holds. Built by `pipeline/build/trade.py` from `tuik_goc` (TÜİK
inter-province migration), after infrastructure.json, whose links the drawn paths follow. About 25 kB.

```jsonc
{
  "version": 1, "kind": "migration", "vintage": "TÜİK iller arası göç 2025", "year": 2025,
  "sources": ["tuik_goc", "natural_earth_roads"],
  "rule": "İki il arasında iki yönde taşınan kişi sayısına göre en büyük 40 göç akışı; ...",   // quote in the UI
  "path_note": "TÜİK kimin nereden nereye taşındığını kaydeder, hangi yolu kullandığını değil: ...",   // quote in the UI
  "units": {"people": "kişi"},
  "national": {"people": 2475019},
  "zones": [{"id": "01", "name": "Adana", "short": "Adana",
             "anchor": {"cell": 8874, "x": 969.9, "y": 744.0, "city": "01"}}],   // the 81 iller, by plate
  "routes": [{"a": "06", "b": "34", "people": 33757, "a_to_b": 15209, "b_to_a": 18548, "net_to_b": -3339,
              "dist_km": 337, "rank": 1, "path": [5024, 4882, 4740, "..."]}]   // rank order (people, desc)
}
```

* **Zones** are the 81 iller; `anchor` is the il's city banner (`cell`, `x`, `y` of the cities.json city).
* **Routes**: for each pair of iller, `a < b` by plate, `a_to_b` and `b_to_a` are the people who moved in each
  direction in `year`, `people` their sum and `net_to_b = a_to_b − b_to_a`. Pairs whose anchors are less than 150 km
  apart are skipped; the 40 largest by `people` are kept. `dist_km` is the straight distance between the anchors.
* `path` is a chain of neighbouring cells from `a`'s anchor to `b`'s along the cheapest links (otoyol < devlet yolu <
  rail < cross-country land < water steps): a drawing aid, not data (TÜİK records origin and destination, not the route).
* `national.people` = everyone who moved from one il to another in `year`.

### wonders.json (eager)

Simge yerler, built by `pipeline/build/wonders.py` from `unesco_whc`, `dkmp_milli_park` and `yok_ogrenci`. About 16 kB,
47 wonders. Every wonder gets a hex of its own: a site whose hex is taken moves to the nearest free Turkish land hex
within two rings.

```jsonc
{
  "version": 1,
  "vintage": {"unesco": "UNESCO Dünya Mirası Listesi, 2025", "parks": "DKMP milli park istatistikleri, 2025",
              "universities": "Üniversitelere göre öğrenci sayıları (...)"},
  "sources": ["unesco_whc", "dkmp_milli_park", "yok_ogrenci"],
  "rules": [{"id": "unesco", "kind": "landmark", "text": "Türkiye'deki 22 UNESCO Dünya Mirası alanının tamamı, ..."},
            {"id": "national_park", "kind": "natural", "text": "Alanı en büyük 15 milli park (DKMP, 2025). ..."},
            {"id": "university", "kind": "university", "text": "Örgün öğretim öğrenci sayısı (birinci ve ikinci öğretim) en yüksek 20 üniversite (YÖK). ..."}],
  "national": {"unesco_sites": 22, "national_parks": 49, "national_parks_ha": 887219,
               "universities": 205, "university_students": 6301434},
  "wonders": [
    {"id": "unesco-356", "name": "İstanbul'un Tarihi Alanları", "short": "Tarihi İstanbul", "kind": "landmark",
     "rule": "unesco", "rank": 1, "metrics": {"category": "Kültürel", "year": 1985},
     "x": 445.6, "y": 272.7, "cell": 3298, "county": "TUR034038", "cbsa": "34", "state": "34", "cells": null, "curated": false},
    {"id": "park-02.0035", "name": "Ağrı Dağı Milli Parkı", "short": "Ağrı Dağı", "kind": "natural",
     "rule": "national_park", "rank": 1, "metrics": {"ha": 88015, "declared": "2004-11-17"}, "...": "..."},
    {"id": "univ-selcuk-universitesi", "name": "Selçuk Üniversitesi", "short": "Selçuk", "kind": "university",
     "rule": "university", "rank": 1, "metrics": {"students": 61768, "all_students": 61783, "type": "Devlet"}, "...": "..."}
  ]
}
```

* **Rules** (in this order; wonders are in rule order, `rank` 1-based within the rule):
  * `unesco` (kind `landmark`): every UNESCO World Heritage site in Türkiye, ranked by inscription year (then UNESCO id).
    A serial site is drawn at its part nearest UNESCO's centre point. Names are the Turkish ones from
    `UNESCO_TR`. Metrics: `{category: "Kültürel" | "Doğal" | "Karma", year}` (the inscription year).
  * `national_park` (kind `natural`): the 15 largest national parks by area (DKMP); no visitor counts are published.
    Parks whose table point is missing or wrong are skipped, and the rule text names them. Metrics:
    `{ha, declared}` (area in hectares, declaration date).
  * `university` (kind `university`): the 20 universities with the most örgün students (birinci + ikinci öğretim),
    drawn at their il's city, not on a campus. Metrics: `{students (örgün), all_students (with açık and uzaktan),
    type: "Devlet" | "Vakıf" | "Vakıf MYO"}`.
* **Ids**: `unesco-<UNESCO id>`, `park-<DKMP code>`, and for universities `univ-` + a slug of the name (Turkish letters
  folded, words joined by hyphens: `univ-selcuk-universitesi`), so an id survives a change in the ranking.
* `county` = the pcode of the cell's district, `state` = the plate of the il owning the cell, `cbsa` = the cities.json
  id whose districts hold the cell (a town wins over its il's city), or null. `cells` is always null (no protected-land
  polygons) and `curated` always false (no hand-picked rule).
* `national`: counts over the whole source tables, not only the mapped wonders; `university_students` sums every
  student, including açık and uzaktan öğretim.

### earthquakes.json (lazy)

Built by `pipeline/build/earthquakes.py` from `usgs_deprem` (USGS FDSN catalogue, M ≥ 4 since 1900) and `afad_deprem`
(AFAD, the last ten days). About 230 kB; loaded by the *Depremler* map layer (`web/js/ext/quakes`) and the Deprem
advisor. The `earthquakes` lens is computed from it at build time.

```jsonc
{
  "version": 1, "sources": ["usgs_deprem", "afad_deprem"],
  "vintage": {"usgs": "USGS FDSN, 2026-11-24 tarihine kadar", "afad": "AFAD, son on gün"},
  "rules": {"events": "...", "recent": "...", "notable": "..."},          // Turkish, quote in the UI
  "events": {"columns": ["t", "mag", "depth", "x", "y", "cell", "state"],
             "rows": [["1904-08-11", 6.1, 15.0, 247.8, 658.4, 7827, "09"]]},   // 4,710 rows, oldest first
  "recent": [{"t": "2026-11-25T21:05:28", "mag": 3.1, "depth": 12.0, "x": 1295.7, "y": 575.3, "cell": 6910,
              "state": "23", "src": "afad"}],
  "notable": [{"id": "iscgem16958205", "name": "1912 Tekirdağ depremi", "date": "1912-08-09", "mag": 7.23,
               "x": 289.2, "y": 293.0, "cell": 3429, "state": "59", "note": "USGS büyüklüğü (mw)"}],
  "states": {"09": {"m5": 9, "m6": 2, "m7": 0, "max": 6.57, "last": "2022-08-31"}}
}
```

* **Kept events**: an event is kept when its epicentre's cell is Turkish land, or is water within 50 km of a Turkish
  land cell. Epicentres on foreign land (`owner == -2`) and off the map are dropped. `cell` is the epicentre's cell
  (it may be water); `state` is the plate of the il owning that cell or, at sea, the nearest Turkish land cell. No
  source place string is published.
* **events**: USGS, `t` = date (`YYYY-MM-DD`), `mag`, `depth` in km. **recent**: AFAD events under the same rule, `t` =
  date and time as AFAD gives it, `src: "afad"`.
* **notable**: every kept USGS event of **M ≥ 7**, named from a hand list (date ± 1 day, magnitude ± 0.3) or
  `"<year> <il> depremi"`; `note` gives USGS's magnitude type.
* **states** (by plate, only iller with at least one kept event): `m5`, `m6`, `m7` = counts of events of at least that
  magnitude, `max` = the largest magnitude of any kept event, `last` = the date of the latest M ≥ 5 event, or null.

## sources.json

A list of `{id, title, publisher, homepage, license, description, used_for, vintage, files: [{file, url, retrieved, sha256, bytes}]}`,
one per source in `pipeline/sources` (22 today). `files` lists only files the latest `process()` used (`_files`), or
every manifest entry if the source didn't say. A file saved by `download_prefix()` has a `partial` note in the manifest,
and its `sha256`/`bytes` describe the saved part.

## Browser module boundaries (web/js)

* `world.js`: `prepareWorld(world, cities, extras) → w` with `w.grid`, `w.raw`, `w.stateColor[]`, `w.cityByCell: Map<cell, city>`;
  `applyLens(w, lens, band = null)` sets `w.colors`/`w.rgb`; exports `WATER = -1`, `FOREIGN = -2`.
* `camera.js`: `Camera` with `fit()`, `toScreen()`, `toWorld()`, `zoomAt()`, `panBy()`, `centerOn()`, `flyTo(x, y, scale, ms)`,
  `step(dt) → bool stillMoving`, `view()`.
* `render/*`: map drawing and banners. `main.js` owns input, state and wiring. `ui/*` owns DOM panels.
* The `state` object (owned by `main.js`, read by `render/*`): `cities`, `lens` (a lenses.json lens or null = terrain),
  `band` (`[t0, t1]` in normalised lens units 0..1, or null: cells outside are dimmed, see `applyLens`), `hoverCell`,
  `selectedCity` (a city object or null), `selectedState` (a state index, abbr, fips or `{index|abbr|fips}`, or null;
  resolved with `world.js` `stateIndex(w, ref)`), `showResources`.
* `render/snapshot.js`: `renderToCanvas(target, cam, w, state, nation, opts) → {cam, hits}` draws a full frame off-screen
  (share images, OG cards) without touching the on-screen cache. `target` is a canvas, OffscreenCanvas or 2D context;
  `opts`: `banners = true`, `overlay = true`, `dpr = 1`, `fit = "contain"|"cover"|"same"`, or an explicit `scale`, `x`, `y`.

## Browser extension API (window.__app; main.js "extension API", app/api.js)

Extensions live in `web/js/ext/<name>/index.js` and export `install(app)`; `ext/index.js` loads `cityView`, `advisors`,
`layers` (roads, rail, ports, airports, wonders and migration routes) and `quakes` (earthquakes). The API:

**Data.**
* `app.data.<name>`: the core files (`world`, `cities`, `states`, `nation`, `lenses`, `resources`, `sources`) are loaded
  before anything runs. Optional files: `undefined` until loaded, `null` when missing (404) or invalid.
* `app.loadData(name) → Promise<data | null>`: loads `data/<name>.json` once (cached promise; later calls return the same
  promise) and sets `app.data[name]`. Emits `"data"` `{name, data}` when it arrives. `infrastructure`,
  `wonders`, `trade` are requested automatically right after the first frame; `citizens`, `districts`, `earthquakes`
  (and `counties`) only when something calls `loadData`. `app.loadCounties()` = `app.loadData("counties")`.

**Static map layers** (art that belongs in the cached map, drawn once per cache render):

```js
const off = app.registerStaticLayer({
  id: "roads",                 // unique; registering the same id again replaces the layer
  z: 55,                       // where it draws among the built-in steps (app.layerZ / render/map.js Z)
  draw(ctx, vp, w, o) {},      // required. ctx starts in world km (saved/restored around the call)
  visible() { return on; },    // optional; false = not drawn, not hit-tested (part of the cache key)
  sig() { return "v1"; },      // optional; any string that changes when the art must re-render (cache key)
  minRpx: 6, maxRpx: Infinity, // optional zoom range in hex radius css px (drawn when minRpx <= Rpx < maxRpx)
  hit(xKm, yKm, Rpx) { return item | null; },   // optional hover / click test, pointer in world km
  tooltip(item) { return "<b>html</b>" | {text: "plain"} | null; },  // optional; a string is HTML: escape data yourself
  click(item, ev) { return true; },             // optional; true consumes the click (see below)
  warm(ctx, vp, w, o) {},      // optional; paint sprites for vp's zoom in idle time (stamps may land anywhere)
  snapshot: true,              // default true: drawn into share images too
});
off();   // or app.unregisterStaticLayer("roads" | layer)
```

* `o` = `{Rpx, s, dpr, lod, lens, selectedCity, showResources, snapshot, app, cells, range: {r0, r1, c0, c1},
  world(), screen(), toScreen(x, y) → [css px]}`. `cells` are the visible cell indices; `o.screen()` switches ctx to
  screen css px of the cache canvas (use `o.toScreen`), `o.world()` back. Use sprites (`render/art/sprites.js`
  getSprite/drawSprite) for anything richer than a few paths.
* Built-in z steps: `WATER 10`, `LAND 20` (land tiles), `GRID 30`, `GLYPHS 40` (terrain), `RIVERS_BORDERS 50`, `CITIES 60`
  (city tiles), `FOG 70` (edge mist), `RESOURCES 80` (screen-space icons), `LABELS 90` (province names). A layer with z
  between two steps draws after the lower one; equal to a step = right after it. Suggested slots: 45 terrain
  improvements, **55 roads and rail**, 58 restricted ground / protected land hatching, **65 sites** (ports, airports,
  wonders, plaques), **85 migration routes** (above resources, under province names).
* The cache key includes every layer's id, `visible()` and `sig()`, so toggling or restyling re-renders the cache and
  nothing else does. Errors in `draw`/`hit`/`sig`/... are logged once per layer and the layer is skipped.
* **Performance**: nothing may animate continuously (an idle map draws no frames); keep each layer under ~3 ms per cache
  render at typical zooms (time it with `drawStatic(..., {layers: app.staticLayers(), timings: T})`: it reports
  `layer:<id>`); precompute geometry once (not per draw); cull to `vp`.
* `app.staticLayers()` lists the registered layers; `app.hitLayer(mx, my)` (screen css px) → `{layer: id, item} | null`.

**Hover and click.** The hover tooltip asks the layers (highest z first, only those drawn at the current zoom) after the
city banners: the first non-null `hit()` wins and its `tooltip(item)` is shown (the cell tooltip otherwise). The
`"hover"` event payload is `{cell, city, resource, x, y, layer, item}` (`layer` = id or null). A click builds
`ev = {cell, city, resource, state, x, y, pointerType, layer, item}`; outside a mode the layer's `click(item, ev)` goes
first (true consumes it), then the `"mapclick"` handlers, then the default (select city/state). While a mode is active
(City View, advisors) the `"mapclick"` handlers go first and the layer's `click` only after them.

**Map toggles.** `app.ui.addMapToggle({id, label, icon, get() → bool, set(on), title?, default?}) → remove()`: a switch
in the "Map" menu next to the Resources toggle in the lens dock (one button + a small menu, so it fits phones). `set` is
yours (flip the state your layer's `visible()` reads); main redraws. The hash key `layers` lists the switches that are on
(`#layers=roads,rail,wonders`, `layers=none`) and is written only while some switch differs from its default; switches
added after load are set from it, and ids whose extension has not loaded yet stay in the URL. `app.ui.mapToggles()` →
`[{id, label, on}]`. `app.ui.setMapToggle(id, on) → bool` switches one from code exactly as the menu would (redraw,
hash), e.g. an advisor's "show the migration routes" button; false if no toggle has that id (yet).

**URL.** Core keys: `lens`, `city` (a cities.json id: a plate or a town's pcode), `state`, `at`, plus extension keys
(`advisor`, `layers`, ...).
* `#state=` accepts a plate code (`06`, or `6`, which is zero-padded) or a province name (`ankara`; compared in
  Turkish lower case, `_` and `+` read as spaces); a link keeps the form it was opened with. The app itself writes the
  plate.
* `at=x,y,z`: `x`, `y` = the map-km point at the centre of the screen (rounded), and `z` = **log2(camera scale ÷
  home-fit scale)**, the zoom relative to the "whole country fits" view: `0` = home framing, `1` = twice as close,
  negative = zoomed out past it. It is relative so a link frames the same area on any screen size; it is *not* the
  absolute scale (css px per km) that `app.flyTo(x, y, scale)` and `camera.scale` use. Convert with
  `scale = fitScale × 2^z`. `at` is written only once the viewer (or an extension) has moved the camera.
* When the hash is written: during a fly-to the link names the **destination** right away (within one 350 ms debounce
  of the flight starting); after a pan or wheel zoom it catches up 350 ms after the camera settles; `app.setMode`
  writes it on the next task. Lens, selection and mode changes push a history entry (Back undoes them); camera moves
  replace the current one. `app.hash.flush()` writes immediately (Share calls it before copying).

**Optional state and debug handles** (not data contracts; don't rely on them from other extensions without asking):
* `state.cityBadges`: an optional `Map<city id, {label, color: "#rrggbb"}>` that `render/banners.js` reads to draw a
  city-type tab on banners that show their yield row. Filled by `ext/cityView` from districts.json; absent = no tabs.
* `app.cityView.model`: read-only getter on the City View's current model (debugging).
* `app.mapArt = {model, on, layers}`: added by `ext/layers` for debugging. `model` holds `ports`,
  `airports`, `wonders`, each item `{data (the json row), cell, x, y}`. The layers' hit items have the shape
  `{kind: "port"|"airport"|"wonder"|"route", data}` (route items: `data.route` with `a`/`b`); the
  advisors rely on that shape for map-to-dashboard links, so keep it.

**Who reads which fields.** The advisors read every counties.json column except `geoid`, `cbsa` and `cell` as table
columns (and `cbsa` to group districts by city), resources.json items' `cbsa`, districts.json `cities`, `catalog` and
`industries`, citizens.json `cities`, `national` and `groups`, trade.json `zones` and `routes`, infrastructure.json,
wonders.json and earthquakes.json. The City View reads citizens.json, districts.json `cities` and resources.json
items' `cbsa`. Update `web/js/ext/advisors` and `web/js/ext/cityView` when renaming a field in those files.

**Lenses.** Legend ticks print numbers only, plus short units: `%` for pct, a `₺` prefix for try, `/km²` for an int lens
whose unit starts with "kişi", and an int or float unit of at most 4 characters (`‰`, `yıl`). A longer `unit` is printed
once under the ticks, so keep `unit` a plain phrase ("arazinin payı"), not part of the number. `lens.note` is shown in
the legend; `format: "category"` lenses get a swatch legend (see lenses.json).
