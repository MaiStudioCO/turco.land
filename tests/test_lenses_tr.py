"""Türkiye lenses (lenses.json): district density from HDX areas, province lenses, earthquake counts."""

import json
import math
import unittest

from pipeline.build.lenses import district_area_km2, gdp_per_capita, province_values, quake_counts
from pipeline.core.geo import MapProjection
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import INTERIM, WEB_DATA

PROJ = {"min_x": -900.0, "max_y": 500.0, "margin": 80.0}


class AreaTest(unittest.TestCase):
    def test_one_degree_box_matches_the_sphere(self):
        proj = MapProjection(**PROJ)
        box = [[[35.0, 38.5], [36.0, 38.5], [36.0, 39.5], [35.0, 39.5]]]
        r = 6371.0088
        sphere = r * r * math.radians(1.0) * (math.sin(math.radians(39.5)) - math.sin(math.radians(38.5)))
        self.assertAlmostEqual(district_area_km2(box, proj) / sphere, 1.0, delta=0.01)

    def test_holes_subtract(self):
        proj = MapProjection(**PROJ)
        outer = [[35.0, 38.5], [36.0, 38.5], [36.0, 39.5], [35.0, 39.5]]
        hole = [[35.25, 38.75], [35.75, 38.75], [35.75, 39.25], [35.25, 39.25]]
        self.assertLess(district_area_km2([outer, hole], proj), district_area_km2([outer], proj) * 0.8)


class ProvinceTest(unittest.TestCase):
    def test_constant_over_a_province_and_null_stays_null(self):
        owner = [0, 0, 1, -1, 1, 2]
        out = province_values(owner, ["06", "34", "81"], {"06": 36.4, "34": 34.1})
        self.assertEqual(out, [36.4, 36.4, 34.1, None, 34.1, None])

    def test_gdp_per_capita_uses_one_year(self):
        gsyh = {"06": {"2023": {"B1GQ": 900}, "2024": {"B1GQ": 1000}}}
        pop = {"06": {"2024": 10, "2025": 20}}
        values, year = gdp_per_capita(gsyh, pop)
        self.assertEqual(year, 2024)
        self.assertEqual(values["06"], 100)


class QuakeTest(unittest.TestCase):
    def test_counts_within_radius(self):
        grid = HexGrid(radius=8.0, cols=6, rows=6)
        owner = [0] * grid.size
        c = grid.index(2, 2)
        x, y = grid.center(2, 2)
        events = [(x + 10, y, 5.4), (x - 30, y + 20, 6.1), (x + 10, y, 4.9), (x + 70, y, 7.0)]
        counts = quake_counts(events, grid, owner, radius_km=50, min_mag=5)
        self.assertEqual(counts[c], 2)


@unittest.skipUnless((WEB_DATA / "lenses.json").exists(), "lenses.json not built")
class RealLensesTest(unittest.TestCase):
    def test_gdp_pc_note_names_the_population_it_divides_by(self):
        by = {l["id"]: l for l in json.loads((WEB_DATA / "lenses.json").read_text())["lenses"]}
        self.assertIn("31 Aralık", by["gdp_pc"]["note"])  # ADNKS year-end population
        self.assertIn("yıllık ortalama", by["gdp_pc"]["note"])  # TÜİK's own figure uses the annual average

    def test_quake_lens_unit_reads_after_a_count(self):
        by = {l["id"]: l for l in json.loads((WEB_DATA / "lenses.json").read_text())["lenses"]}
        self.assertTrue(by["earthquakes"]["unit"].startswith("deprem"), by["earthquakes"]["unit"])  # "12 deprem (…)"

    def test_university_lens_names_the_ages_it_counts(self):
        by = {l["id"]: l for l in json.loads((WEB_DATA / "lenses.json").read_text())["lenses"]}
        self.assertIn("15 yaş", by["university"]["description"])  # citizens.json education is the 15+ population

    def test_density_darkest_in_the_big_cities(self):
        doc = json.loads((WEB_DATA / "lenses.json").read_text())
        world = json.loads((WEB_DATA / "world.json").read_text())
        by = {l["id"]: l for l in doc["lenses"]}
        self.assertEqual(by["density"]["unit"], "kişi / km²")
        self.assertEqual({g["id"] for g in doc["groups"]}, {"nufus", "refah", "bilgi", "cografya", "deprem"})
        dens = by["density"]["values"]
        plates = [s["fips"] for s in world["states"]]
        mean = {}
        for i, o in enumerate(world["owner"]):
            if o >= 0 and dens[i] is not None:
                mean.setdefault(plates[o], []).append(dens[i])
        top = sorted(mean, key=lambda p: -sum(mean[p]) / len(mean[p]))[:4]
        self.assertIn("34", top)
        self.assertIn("41", top)


if __name__ == "__main__":
    unittest.main()
