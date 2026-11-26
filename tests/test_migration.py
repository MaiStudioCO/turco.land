"""Inter-province migration (TÜİK NIP) and the göç yolları in trade.json."""

import json
import unittest

from pipeline.build.trade import make_routes, national_people, shortest_path
from pipeline.core.paths import INTERIM, WEB_DATA
from pipeline.core.hexgrid import HexGrid
from pipeline.sources.tuik_goc import parse_flows


def row(year, to, frm, n):
    return {"Yil": year, "AlanIlKodu": to, "VerenIlKodu": frm, "AldigiGoc": n, "AlanIlAdi": "X", "VerenIlAdi": "Y"}


class FlowsTest(unittest.TestCase):
    def test_one_year_and_plate_codes(self):
        out = parse_flows([row(2025, 6, 34, 5000), row(2025, 34, 6, 3000)])
        self.assertEqual(out["year"], 2025)
        self.assertEqual(out["flows"], [{"to": "06", "from": "34", "people": 5000}, {"to": "34", "from": "06", "people": 3000}])

    def test_a_repeated_pair_raises(self):
        with self.assertRaisesRegex(ValueError, "34.*06|06.*34"):
            parse_flows([row(2025, 6, 34, 5000), row(2025, 6, 34, 4999)])

    def test_mixed_years_raise(self):
        with self.assertRaisesRegex(ValueError, "2024"):
            parse_flows([row(2025, 6, 34, 1), row(2024, 34, 6, 1)])


class RoutesTest(unittest.TestCase):
    def setUp(self):
        self.g = HexGrid(5.0, 40, 1)  # cells 8.66 km apart in a row
        self.owner = [0] * 40
        self.anchor = {"01": 0, "02": 30, "03": 2}

    def test_both_directions_summed_ranked_and_near_pairs_skipped(self):
        flows = [{"to": "01", "from": "02", "people": 500}, {"to": "02", "from": "01", "people": 300},
                 {"to": "01", "from": "03", "people": 9000}]  # 01-03 is 17 km apart: skipped
        routes = make_routes(flows, self.anchor, self.g, self.owner, {}, top_n=40, min_km=150)
        self.assertEqual(len(routes), 1)
        r = routes[0]
        self.assertEqual((r["a"], r["b"], r["people"], r["a_to_b"], r["b_to_a"], r["rank"]), ("01", "02", 800, 300, 500, 1))
        self.assertEqual(r["path"][0], 0)
        self.assertEqual(r["path"][-1], 30)

    def test_national_people_skips_moves_within_an_il(self):
        flows = [{"to": "01", "from": "02", "people": 500}, {"to": "02", "from": "01", "people": 300},
                 {"to": "01", "from": "01", "people": 99}]
        self.assertEqual(national_people(flows), 800)

    def test_path_is_a_chain_of_neighbours(self):
        path = shortest_path(self.g, self.owner, {}, 0, 6)
        self.assertEqual(path, list(range(7)))




@unittest.skipUnless((WEB_DATA / "trade.json").exists() and (INTERIM / "tuik_goc.json").exists(), "trade.json not built")
class RealTradeTest(unittest.TestCase):
    def test_national_total_is_every_move_between_iller(self):
        trade = json.loads((WEB_DATA / "trade.json").read_text())
        flows = json.loads((INTERIM / "tuik_goc.json").read_text())["data"]["flows"]
        self.assertEqual(trade["national"]["people"], sum(f["people"] for f in flows if f["to"] != f["from"]))
        self.assertGreater(trade["national"]["people"], 1_000_000)

if __name__ == "__main__":
    unittest.main()
