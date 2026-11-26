"""The district table (counties.json): one row per world.json district, in its order."""

import json
import unittest

from pipeline.build.counties import COLUMNS, make_counties, plate_of
from pipeline.core.paths import WEB_DATA


class ColumnsTest(unittest.TestCase):
    def test_columns(self):
        self.assertEqual(COLUMNS, ["geoid", "name", "state", "population", "land_km2", "density", "growth", "forest",
                                   "crop", "developed", "cbsa", "cell"])

    def test_a_district_without_a_hex_has_no_cover(self):
        # District 1 owns no hex; its stand-in cell (0) belongs to district 0, whose land cover is not district 1's.
        world_i = {"county": [0, 0], "district_cell": [0, 0],
                   "pct": {"forest": [80, 60], "crop": [10, 20], "developed": [5, 5]}}
        wj = {"counties": [{"geoid": "TUR001001", "name": "A"}, {"geoid": "TUR001002", "name": "B"}]}
        stats = [{"pop": 1000, "pop_prev": 990, "area_km2": 100.0}, {"pop": 500, "pop_prev": 500, "area_km2": 5.0}]
        rows = make_counties(world_i, wj, stats, [])
        i = {k: COLUMNS.index(k) for k in ("forest", "crop", "developed", "cell")}
        self.assertEqual([rows[0][i[k]] for k in ("forest", "crop", "developed")], [0.7, 0.15, 0.05])
        self.assertEqual([rows[1][i[k]] for k in ("forest", "crop", "developed")], [None, None, None])
        self.assertEqual(rows[1][i["cell"]], 0)  # still drawn at its stand-in hex

    def test_plate_of(self):
        # TÜİK geoids carry a three-digit province code: TUR034xxx is İstanbul (34), TUR001xxx Adana (01).
        self.assertEqual(plate_of("TUR001001"), "01")
        self.assertEqual(plate_of("TUR034017"), "34")
        self.assertEqual(plate_of("TUR081004"), "81")


@unittest.skipUnless((WEB_DATA / "counties.json").exists(), "counties.json not built")
class RealCountiesTest(unittest.TestCase):
    def test_rows_follow_world_order(self):
        doc = json.loads((WEB_DATA / "counties.json").read_text())
        world = json.loads((WEB_DATA / "world.json").read_text())
        self.assertEqual([r[0] for r in doc["rows"]], [c["geoid"] for c in world["counties"]])
        self.assertEqual([f["key"] for f in doc["fields"]], doc["columns"])
        cols = doc["columns"]
        pop = sum(r[cols.index("population")] or 0 for r in doc["rows"])
        self.assertGreater(pop, 85_000_000)

    def test_state_is_the_plate(self):
        doc = json.loads((WEB_DATA / "counties.json").read_text())
        states = {s["abbr"] for s in json.loads((WEB_DATA / "states.json").read_text())}
        cols = doc["columns"]
        by_name = {r[cols.index("name")]: r[cols.index("state")] for r in doc["rows"]}
        self.assertEqual(by_name["Esenyurt"], "34")
        self.assertEqual(by_name["Şahinbey"], "27")
        self.assertLessEqual({r[cols.index("state")] for r in doc["rows"]}, states)


if __name__ == "__main__":
    unittest.main()
