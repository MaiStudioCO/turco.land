"""Provinces (states.json): the province's economy, land shares, label anchors, NIP context."""

import json
import unittest

from pipeline.build.states import make_states
from pipeline.core.paths import WEB_DATA
from test_cities_tr import run, WORLD


def world_with_land():
    w = json.loads(json.dumps(WORLD))
    w["cover"] = [3, 7, 7, 5, 9, 7]
    w["pct"] = {"forest": [80, 0, 0, 10, 0, 0], "crop": [10, 90, 70, 20, 10, 60], "grass": [10, 10, 30, 70, 20, 40],
                "shrub": [0] * 6, "wetland": [0] * 6, "developed": [0, 0, 0, 0, 70, 0]}
    return w


NIP = {"median_age": {"06": {"2025": {"T": 36.4, "M": 35.1, "F": 37.6}}},
       "migration": {"06": {"2025": {"in": 10, "out": 5, "net": 5, "rate": 3.1}}},
       "household": {"06": {"2024": 3.1, "2025": 3.0}}}
UNIS = [{"name": "A", "type": "DEVLET", "plate": "06", "students": 100, "campus": 80},
        {"name": "B", "type": "VAKIF", "plate": "06", "students": 50, "campus": 50},
        {"name": "C", "type": "DEVLET", "plate": "02", "students": 30, "campus": 20}]


class StatesTest(unittest.TestCase):
    def setUp(self):
        self.world = world_with_land()
        cities, _ = run()
        self.states = make_states(self.world, cities, NIP)

    def test_world_order_and_city_economy(self):
        self.assertEqual([s["fips"] for s in self.states], ["01", "02", "06"])
        ankara = self.states[2]
        self.assertEqual(ankara["population"], 5_910_320)
        self.assertEqual(ankara["gdp"], 4000)
        self.assertEqual(ankara["scope"], "province")
        self.assertEqual(ankara["median_age"], 36.4)
        self.assertEqual(ankara["net_migration_rate"], 3.1)
        self.assertIsNone(self.states[0]["median_age"])

    def test_land_shares_without_pasture(self):
        land = self.states[0]["land"]
        self.assertNotIn("pasture", land)
        self.assertEqual(land["forest"], 0.4)
        self.assertTrue(all(0 <= v <= 1 for v in land.values()))

    def test_labels_and_ranks(self):
        self.assertTrue(all(s["label"] is not None for s in self.states))
        for key in ("food", "gold"):
            self.assertEqual(sorted(s["ranks"][key] for s in self.states), [1, 2, 3])
        self.assertIsNone(self.states[0]["energy"])  # no resources given

    def test_household_and_universities(self):
        cities, _ = run()
        states = make_states(self.world, cities, NIP, None, UNIS)
        ankara = states[2]
        self.assertEqual(ankara["household_size"], 3.0)  # the latest NIP year
        self.assertEqual(ankara["universities"], {"count": 2, "students": 130, "all_students": 150})
        self.assertEqual(states[0]["universities"], {"count": 0, "students": 0, "all_students": 0})  # none in 01
        self.assertIsNone(states[0]["household_size"])
        self.assertIsNone(self.states[2]["universities"])  # no YÖK source given

    def test_energy_from_resources(self):
        energy = {"": {"unit": "MW", "total": 0, "by_type": {"hydro": 0}, "sites": {"hydro": 0}, "note": "n"},
                  "06": {"unit": "MW", "total": 500, "by_type": {"hydro": 500}, "sites": {"hydro": 1}, "note": "n"}}
        cities, _ = run()
        states = make_states(self.world, cities, NIP, energy)
        self.assertEqual(states[2]["energy"]["total"], 500)
        self.assertEqual(states[0]["energy"]["total"], 0)
        states[0]["energy"]["total"] = 9
        self.assertEqual(states[1]["energy"]["total"], 0)  # the default row is copied, not shared


@unittest.skipUnless((WEB_DATA / "states.json").exists(), "states.json not built")
class RealStatesTest(unittest.TestCase):
    def test_81_in_world_order_with_labels(self):
        states = json.loads((WEB_DATA / "states.json").read_text())
        world = json.loads((WEB_DATA / "world.json").read_text())
        self.assertEqual([s["fips"] for s in states], [s["fips"] for s in world["states"]])
        self.assertTrue(all(s["label"] for s in states))
        self.assertEqual(sum(s["population"] for s in states), 86_092_168)

    def test_gdp_per_capita_uses_one_year(self):
        states = json.loads((WEB_DATA / "states.json").read_text())
        ankara = next(s for s in states if s["fips"] == "06")
        self.assertEqual(ankara["gdp_per_capita_year"], 2024)
        self.assertGreater(ankara["gdp_per_capita"], 600_000)  # ₺4,67 tn ÷ 2024 population, not 2025's

    def test_household_and_universities(self):
        from pipeline.core.store import load_interim
        states = {s["fips"]: s for s in json.loads((WEB_DATA / "states.json").read_text())}
        nip = load_interim("tuik_nip")["household"]["06"]
        self.assertEqual(states["06"]["household_size"], nip[max(nip, key=int)])
        self.assertGreaterEqual(states["34"]["universities"]["count"], 50)
        self.assertGreater(states["69"]["universities"]["students"], 0)  # Bayburt
        for s in states.values():
            u = s["universities"]
            self.assertLessEqual(u["students"], u["all_students"])  # örgün ⊆ all


if __name__ == "__main__":
    unittest.main()
