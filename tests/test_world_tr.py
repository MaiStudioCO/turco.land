"""The Türkiye world builder: helpers, and known places checked against the built world.json (skipped if absent)."""

import json
import unittest
from collections import Counter
from pathlib import Path

from pipeline.build.world import (
    FOREIGN, HILLS, LAKE, LAND, MOUNTAINS, PEAKS, FLAT, district_cells, district_names, dominant_cover, fit_extent,
    rep_point,
    river_name,
)
from pipeline.core.geo import MapProjection
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import INTERIM, WEB_DATA


class HelpersTest(unittest.TestCase):
    def test_dominant_cover_from_worldcover_counts(self):
        self.assertEqual(dominant_cover(Counter({40: 60, 30: 40}), 100), 7)  # cropland
        self.assertEqual(dominant_cover(Counter({50: 35, 40: 65}), 100), 9)  # urban: built-up ≥ 30%
        self.assertEqual(dominant_cover(Counter({10: 50, 30: 50}), 100), 3)  # tie: forest listed first
        self.assertEqual(dominant_cover(Counter({30: 30, 100: 30, 20: 40}), 100), 5)  # moss counts as grassland
        self.assertEqual(dominant_cover(Counter(), 0), 0)

    def test_river_names_are_turkish_and_foreign_rivers_unnamed(self):
        self.assertEqual(river_name("Kiz?lirmak"), "Kızılırmak")
        self.assertEqual(river_name("Euphrates"), "Fırat")
        self.assertEqual(river_name("Al Furat"), "Fırat")
        self.assertEqual(river_name("Tigris"), "Dicle")
        self.assertEqual(river_name("Byk Menderes"), "Büyük Menderes")
        self.assertEqual(river_name("Evros"), "Meriç")
        self.assertIsNone(river_name("Kuban"))
        self.assertIsNone(river_name(None))

    def test_district_names_prefer_tkgm_spelling(self):
        hdx = [{"plate": "01", "name": "Kozan"}, {"plate": "02", "name": "Adiyaman"},
               {"plate": "08", "name": "Kemalpaşa"}, {"plate": "34", "name": "Kadiköy"}, {"plate": "34", "name": "Nowhere"}]
        tkgm = [{"plate": "01", "name": "Kozan"}, {"plate": "02", "name": "Merkez"},
                {"plate": "08", "name": "Kemalpaşa (Artvin)"}, {"plate": "34", "name": "Kadıköy"}]
        names, unmatched = district_names(hdx, tkgm)
        self.assertEqual(names, ["Kozan", "Merkez", "Kemalpaşa", "Kadıköy", "Nowhere"])
        self.assertEqual(unmatched, [("34", "Nowhere")])

    def test_rep_point_is_the_centroid_of_the_largest_ring(self):
        big = [(0, 0), (4, 0), (4, 2), (0, 2), (0, 0)]
        small = [(10, 10), (10.1, 10), (10.1, 10.1), (10, 10)]
        self.assertEqual(rep_point([small, big]), (2.0, 1.0))

    def test_district_cells_fall_back_to_the_nearest_land_cell_of_the_province(self):
        g = HexGrid(1.0, 4, 1)  # four cells in a row
        owner = [0, -1, 0, 1]  # cell 1 is water; province 0 owns cells 0 and 2, province 1 cell 3
        centers = [g.center(c, 0) for c in range(4)]
        points = [centers[0], centers[1], centers[3], (centers[1][0] + 0.2, centers[1][1])]
        plates = ["01", "01", "01", "02"]
        cells = district_cells(points, plates, g, owner, ["01", "02"])
        self.assertEqual(cells[0], 0)          # on its own land cell
        self.assertIn(cells[1], (0, 2))        # point at sea: nearest cell of its province
        self.assertEqual(cells[2], 2)          # point in the other province's cell: nearest of its own
        self.assertEqual(cells[3], 3)          # province 02's only cell
        self.assertEqual(district_cells([centers[0]], ["03"], g, owner, ["01", "02"]), [-1])  # province without land

    def test_fit_extent_covers_the_region_bbox_as_well_as_the_provinces(self):
        from pipeline.core import region
        probe = MapProjection(0, 0, 0)
        ankara = [[(32.0, 39.0), (33.0, 39.0), (33.0, 40.0), (32.0, 40.0)]]
        min_x, min_y, max_x, max_y = fit_extent([ankara], region.BBOX, probe)
        for lon, lat in [(33.04, 34.68), (33.63, 34.92), (25.6, 42.4), (44.9, 35.6)]:  # Limassol, Larnaca, corners
            x, y = probe._albers(lon, lat)
            self.assertTrue(min_x <= x <= max_x and min_y <= y <= max_y, (lon, lat))

    def test_region_bbox_holds_all_of_cyprus(self):
        from pipeline.core import region
        self.assertLessEqual(region.BBOX[1], 34.5)  # Cyprus reaches 34.56 N (Cape Gata)
        self.assertLess(region.WINDOW[1], region.BBOX[1])

    def test_district_cells_prefer_the_districts_own_hexes(self):
        g = HexGrid(1.0, 4, 1)
        owner = [0, 0, 0, 0]
        county = [0, 1, 1, 2]           # district 1 owns cells 1 and 2
        samples = [[0] * 7, [1] * 7, [1] * 7, [2, 2, 2, 2, 2, 2, 3]]  # district 3 only appears in cell 3's samples
        centers = [g.center(c, 0) for c in range(4)]
        points = [centers[0], centers[0], centers[2], centers[0]]  # district 1's point sits in district 0's cell
        cells = district_cells(points, ["01"] * 4, g, owner, ["01"], county, samples)
        self.assertEqual(cells[1], 1)   # its own nearest hex, not the neighbour's under the point
        self.assertEqual(cells[0], 0)
        self.assertEqual(cells[2], 3)
        self.assertEqual(cells[3], 3)   # owns no hex, but is sampled in cell 3


WORLD = WEB_DATA / "world.json"


@unittest.skipUnless(WORLD.exists() and (INTERIM / "_world.json").exists(), "world.json not built")
class KnownPlacesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = json.loads(WORLD.read_text())
        interim = json.loads((INTERIM / "_world.json").read_text())
        cls.proj = MapProjection(**interim["data"]["projection"])
        cls.grid = HexGrid(**cls.w["grid"])
        cls.plate = [s["fips"] for s in cls.w["states"]]

    def cell(self, lon, lat):
        i = self.grid.cell_at(*self.proj(lon, lat))
        self.assertGreaterEqual(i, 0, (lon, lat))
        return i

    def owner_plate(self, lon, lat):
        o = self.w["owner"][self.cell(lon, lat)]
        return self.plate[o] if o >= 0 else o

    def test_provinces(self):
        self.assertEqual(self.owner_plate(32.85, 39.93), "06")  # Ankara
        self.assertEqual(self.owner_plate(28.91, 41.07), "34")  # Gaziosmanpaşa, European İstanbul (Fatih's hex is centred at sea)
        self.assertEqual(self.owner_plate(29.02, 41.02), "34")  # Üsküdar, Asian İstanbul
        self.assertEqual(self.owner_plate(25.85, 40.18), "17")  # Gökçeada, Çanakkale

    def test_lakes_and_sea(self):
        self.assertEqual(self.w["water"][self.cell(33.40, 38.75)], LAKE)  # Tuz Gölü
        self.assertEqual(self.w["water"][self.cell(42.90, 38.60)], LAKE)  # Van Gölü
        self.assertNotEqual(self.w["water"][self.cell(28.00, 40.70)], LAND)  # Marmara Denizi

    def test_foreign_land(self):
        for lon, lat in [(26.30, 39.20), (26.80, 37.73), (28.00, 36.20), (33.36, 35.18), (41.64, 41.64),
                         (33.04, 34.68), (33.63, 34.92), (32.42, 34.77)]:
            with self.subTest(lon=lon, lat=lat):  # Lesbos, Samos, Rhodes, Nicosia, Batumi, Limassol, Larnaca, Paphos
                self.assertEqual(self.w["owner"][self.cell(lon, lat)], FOREIGN)

    def test_relief(self):
        r = self.w["relief"]
        self.assertEqual(r[self.cell(44.30, 39.70)], PEAKS)  # Ağrı Dağı
        self.assertIn(r[self.cell(41.15, 40.84)], (MOUNTAINS, PEAKS))  # Kaçkar
        self.assertIn(r[self.cell(35.45, 38.53)], (MOUNTAINS, PEAKS))  # Erciyes
        self.assertEqual(r[self.cell(33.00, 37.75)], FLAT)  # Konya Ovası
        self.assertEqual(r[self.cell(39.03, 36.86)], FLAT)  # Harran Ovası

    def test_owned_districts_point_at_their_own_hexes(self):
        it = json.loads((INTERIM / "_world.json").read_text())["data"]
        owned = set(self.w["county"])
        wrong = [k for k, c in enumerate(it["district_cell"]) if k in owned and self.w["county"][c] != k]
        self.assertEqual(wrong, [])

    def test_world_records_district_names_not_found_in_tkgm(self):
        it = json.loads((INTERIM / "_world.json").read_text())["data"]
        self.assertEqual(it["names_unmatched"], [])

    def test_world_json_carries_the_projection(self):
        p = self.w["projection"]
        self.assertEqual(p["albers"], {"lat1": 37.0, "lat2": 41.0, "lat0": 39.0, "lon0": 35.0})
        self.assertEqual(MapProjection(**p)(32.85, 39.93), self.proj(32.85, 39.93))

    def test_land_hex_count(self):
        n = sum(1 for o in self.w["owner"] if o >= 0)
        self.assertTrue(4000 <= n <= 5500, n)

    def test_no_foreign_names(self):
        self.assertEqual(len(self.w["states"]), 81)
        self.assertNotIn("countries", self.w)


if __name__ == "__main__":
    unittest.main()
