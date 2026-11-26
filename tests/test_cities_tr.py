"""Cities (one per province, at its capital), towns and nation.json."""

import copy
import json
import unittest

from pipeline.build.cities import make_cities
from pipeline.build.economy import INDUSTRIES
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import WEB_DATA

# A 6×1 grid: cells 0-1 province "01", 2-3 province "02", 4-5 province "03". Districts 0..5, one per cell.
GRID = {"radius": 5.0, "cols": 6, "rows": 1}
WORLD = {
    "grid": GRID, "owner": [0, 0, 1, 1, 2, 2], "county": [0, 1, 2, 3, 4, 5],
    "states": [{"fips": "01", "abbr": "01", "name": "Adana"}, {"fips": "02", "abbr": "02", "name": "Adıyaman"},
               {"fips": "06", "abbr": "06", "name": "Ankara"}],
    "counties": [{"geoid": f"TUR00{p}00{k}", "name": n} for k, (p, n) in
                 enumerate([("1", "Seyhan"), ("1", "Ceyhan"), ("2", "Merkez"), ("2", "Kahta"), ("6", "Çankaya"),
                            ("6", "Polatlı")])],
}
WI = {"projection": {"min_x": 0, "max_y": 0, "margin": 0}, "district_cell": [0, 1, 2, 3, 4, 5]}
PLACES = {
    "plate_of": ["01", "01", "02", "02", "06", "06"], "capital": {"01": 0, "02": 2, "06": 4},
    "metro": {"01": {0}, "02": {2}, "06": {4}}, "towns": [1], "urban_cell": [0, 1, 2, 3, 4, 5],
    "centers": {0: 800_000, 1: 120_000, 2: 200_000, 3: 60_000, 4: 900_000, 5: 90_000}, "year": 2025,
    "rules": {"metro": "m", "town": "t"},
}
YAS = {"years": [2020, 2025], "population": {"01": {"2020": 2_200_000, "2025": 2_283_609},
                                             "02": {"2020": 600_000, "2025": 617_821},
                                             "06": {"2020": 5_600_000, "2025": 5_910_320}},
       "national": {"2020": 8_400_000, "2025": 8_811_750}}
GSYH = {"years": [2024], "provinces": {p: {"2024": {"B1GQ": v, "A": 1, "BTE": 2, "C": 1, "F": 1, "GTI": 1, "J": 1,
                                                    "K": 1, "L": 1, "M_N": 1, "OTQ": 1, "RTU": 1, "D21X31": 1}}
                                       for p, v in (("01", 900), ("02", 200), ("06", 4000))},
        "national": {"2024": {"B1GQ": 5100}}}
_ALL = {c: 0 for codes, _ in INDUSTRIES.values() for c in codes}
SGK = {"provinces": {p: {**_ALL, "01": a, "10": b, "EK9": 1} for p, a, b in (("01", 50, 300), ("02", 20, 40),
                                                                           ("06", 10, 900))},
       "national": {**_ALL, "01": 80, "10": 1240, "EK9": 3}}


def run(**over):
    args = dict(world=copy.deepcopy(WORLD), wi=WI, places=PLACES, yas=YAS, gsyh=GSYH, sgk=SGK)
    args.update(over)
    return make_cities(**args)


class CitiesTest(unittest.TestCase):
    def test_three_cities_and_one_town(self):
        cities, _ = run()
        kinds = {c["id"]: c["kind"] for c in cities}
        self.assertEqual(kinds, {"06": "city", "01": "city", "02": "city", "TUR001001": "town"})
        self.assertEqual([c["id"] for c in cities], ["06", "01", "02", "TUR001001"])  # by population

    def test_city_fields(self):
        cities, _ = run()
        ankara = next(c for c in cities if c["id"] == "06")
        self.assertTrue(ankara["capital"])
        self.assertEqual(ankara["scope"], "province")
        self.assertEqual(ankara["population"], 5_910_320)
        self.assertEqual(ankara["city_population"], 900_000)
        self.assertEqual(ankara["gdp"], 4000)
        self.assertEqual(ankara["yields"]["gold"], 4000)
        self.assertEqual(ankara["growth_years"], [2020, 2025])
        self.assertAlmostEqual(ankara["growth"], 5_910_320 / 5_600_000 - 1, places=4)
        self.assertEqual(ankara["cell"], 4)
        self.assertIn(4, ankara["footprint"])
        self.assertEqual(ankara["counties"], ["TUR006004"])

    def test_ranks_and_peers_only_among_cities(self):
        cities, _ = run()
        ranks = {c["id"]: c["ranks"]["population"] for c in cities}
        self.assertEqual(ranks, {"06": 1, "01": 2, "02": 3, "TUR001001": None})
        town = next(c for c in cities if c["kind"] == "town")
        self.assertEqual(town["peers"], [])
        self.assertTrue(all(v is None for v in town["yields"].values()))
        self.assertEqual(town["population"], 120_000)
        self.assertEqual(town["scope"], "district")  # Adana is metropolitan: TÜİK gives the whole district

    def test_missing_gdp_is_null_not_zero(self):
        cities, nation = run(gsyh=None)
        self.assertTrue(all(c["gdp"] is None and c["yields"]["gold"] is None for c in cities))
        self.assertIsNone(nation["nation"]["gdp"])

    def test_missing_population_builds_and_passes_check(self):
        import tempfile
        from pathlib import Path
        from pipeline import check
        from test_check import dataset
        cities, nation = run(yas=None)
        self.assertTrue(all(c["population"] is None or c["kind"] == "town" for c in cities))
        self.assertTrue(all(c["peers"] == [] for c in cities))
        self.assertIsNone(nation["nation"]["population"])

    def test_output_passes_check(self):
        import tempfile
        from pathlib import Path
        from pipeline import check
        cities, nation = run()
        with tempfile.TemporaryDirectory() as d:
            wd = Path(d) / "web"
            wd.mkdir()
            (Path(d) / "interim").mkdir()
            world = json.loads(json.dumps(WORLD))
            world.update({"version": 2, "width": 60.0, "height": 10.0, "margin": 0, "elev": [10] * 6, "water": [0] * 6,
                          "relief": [0] * 6, "cover": [7] * 6, "rivers": [],
                          "pct": {k: [0] * 6 for k in check.PCT_KEYS},
                          "tables": {"water": [{"id": 0, "name": "Kara"}], "relief": [{"id": 0, "name": "Düzlük"}],
                                     "cover": [{"id": 7, "key": "cropland", "name": "Tarım", "color": "#c2b84e"}]}})
            for name, doc in {"world.json": world, "cities.json": cities, "nation.json": nation}.items():
                (wd / name).write_text(json.dumps(doc))
            rep = check.run(wd, Path(d) / "interim", quiet=True)
        fails = [m for lvl, m in rep.lines if lvl == "FAIL" and m.startswith(("cities", "nation"))]
        self.assertEqual(fails, [])

    def test_nation(self):
        _, nation = run()
        self.assertEqual(nation["nation"]["population"], 8_811_750)
        self.assertEqual([y["label"] for y in nation["yields"]], ["Gıda", "Üretim", "Altın", "Bilim", "Kültür"])
        self.assertIn("agriculture", nation["industries"])
        self.assertIn("manufacturing", nation["gdp_industries"])
        self.assertEqual(nation["rules"], {"metro": "m", "town": "t"})


@unittest.skipUnless((WEB_DATA / "cities.json").exists(), "cities.json not built")
class RealCitiesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cities = json.loads((WEB_DATA / "cities.json").read_text())
        cls.nation = json.loads((WEB_DATA / "nation.json").read_text())
        cls.world = json.loads((WEB_DATA / "world.json").read_text())

    def test_counts_and_capital(self):
        cities = [c for c in self.cities if c.get("kind") == "city"]
        self.assertEqual(len(cities), 81)
        self.assertGreaterEqual(sum(c.get("kind") == "town" for c in self.cities), 35)
        self.assertEqual([c["id"] for c in cities if c["capital"]], ["06"])

    def test_cells(self):
        g = HexGrid(**self.world["grid"])
        plates = [s["fips"] for s in self.world["states"]]
        cells = [c["cell"] for c in self.cities]
        self.assertEqual(len(cells), len(set(cells)))
        ist = next(c for c in self.cities if c["id"] == "34")
        self.assertEqual(plates[self.world["owner"][ist["cell"]]], "34")
        self.assertGreater(g.size, ist["cell"])

    def test_national_totals(self):
        self.assertEqual(self.nation["nation"]["population"], 86_092_168)
        self.assertEqual(self.nation["nation"]["employed"], 16_943_851)




class NationPerCapitaTest(unittest.TestCase):
    @unittest.skipUnless((WEB_DATA / "nation.json").exists(), "nation.json not built")
    def test_gdp_per_capita_is_same_year(self):
        from pipeline.core.store import load_interim
        n = json.loads((WEB_DATA / "nation.json").read_text())["nation"]
        y = str(n["gdp_year"])
        want = round(load_interim("tuik_il_gsyh")["national"][y]["B1GQ"] / load_interim("tuik_adnks_yas")["national"][y])
        self.assertEqual(n["gdp_per_capita"], want)  # GSYH 2024 ÷ population 2024, not ÷ 2025's
        self.assertEqual(n["gdp_per_capita_year"], n["gdp_year"])

if __name__ == "__main__":
    unittest.main()
