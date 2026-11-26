"""Roads, rail, airports and ports on the Türkiye hex map."""

import json
import unittest

from pipeline.build.infrastructure import coastal_cell, hub_of, links_of, road_class, route_name, sample_cells
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import WEB_DATA


class HelpersTest(unittest.TestCase):
    def test_a_straight_line_is_a_chain_of_neighbour_links(self):
        g = HexGrid(5.0, 10, 1)
        pts = [g.center(0, 0), g.center(6, 0)]
        runs = sample_cells(g, pts)
        links = [l for run in runs for l in links_of(g, run)]
        self.assertEqual(links, [(k, k + 1) for k in range(6)])

    def test_classes_and_names(self):
        self.assertEqual(road_class({"expressway": 1, "type": "Major Highway", "scalerank": 3}), 0)
        self.assertEqual(road_class({"expressway": 0, "type": "Road", "scalerank": 6}), 1)
        self.assertIsNone(road_class({"expressway": 0, "type": "Road", "scalerank": 8}))
        self.assertEqual(route_name({"local": "500", "label": "E87"}), "D-500")
        self.assertEqual(route_name({"local": "O-4", "label": None}), "O-4")
        self.assertEqual(route_name({"local": None, "label": "E80"}), "E80")
        self.assertEqual(route_name({"local": "3", "expressway": 1}), "O-3")  # O-roads have 1–2 digits, D-roads 3
        self.assertEqual(route_name({"local": "3", "expressway": 0}), "O-3")
        self.assertEqual(route_name({"local": "32", "expressway": 1, "label": "E881"}), "O-32")

    def test_hub_classes(self):
        self.assertEqual([hub_of(n) for n in (84_000_000, 3_000_000, 600_000, 100_000)], ["L", "M", "S", "N"])

    def test_coastal_cell_prefers_a_land_cell_next_to_the_sea(self):
        g = HexGrid(5.0, 4, 1)
        water = [0, 0, 0, 1]  # cell 3 is sea
        self.assertEqual(coastal_cell([0, 1, 2], 0, water, g), 2)
        self.assertEqual(coastal_cell([0, 1], 0, water, g), 0)  # no own cell on the coast: the urban cell


@unittest.skipUnless((WEB_DATA / "infrastructure.json").exists(), "infrastructure.json not built")
class RealTest(unittest.TestCase):
    def test_counts_and_ranks(self):
        d = json.loads((WEB_DATA / "infrastructure.json").read_text())
        self.assertGreaterEqual(len(d["roads"]), 900)
        self.assertEqual(d["airports"][0]["name"], "İstanbul")
        self.assertEqual(d["ports"][0]["name"], "Aliağa")
        self.assertTrue(all(a["passengers"] > 0 for a in d["airports"]))
        w = json.loads((WEB_DATA / "world.json").read_text())
        self.assertTrue(all(w["owner"][s["cell"]] >= 0 for s in d["airports"] + d["ports"]))


if __name__ == "__main__":
    unittest.main()
