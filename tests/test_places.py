"""Provincial capitals, matching TÜİK districts to the map's districts, metro districts and towns."""

import json
import unittest

from pipeline.build.places import METRO_RULE, TOWN_RULE, built_up_area, match_tuik_districts, metro_districts, towns, urban_cells
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import INTERIM, WEB_DATA
from pipeline.core.provinces import CAPITAL, METROPOLITAN, PROVINCES, tr_key


def counties(*pairs):
    return [{"geoid": f"G{k}", "name": n} for k, (_, n) in enumerate(pairs)], [p for p, _ in pairs]


class TablesTest(unittest.TestCase):
    def test_every_province_has_a_capital_and_30_are_metropolitan(self):
        self.assertEqual(sorted(CAPITAL), [p for p, _ in PROVINCES])
        self.assertEqual(len(METROPOLITAN), 30)
        self.assertTrue(all(CAPITAL[p] == "Merkez" for p, _ in PROVINCES if p not in METROPOLITAN))
        self.assertTrue(all(CAPITAL[p] != "Merkez" for p in METROPOLITAN))


class CapitalsVerifiedTest(unittest.TestCase):
    def test_governor_office_districts(self):
        # Checked on each valilik's contact page (2026-11-26); Denizli's page gives no district (15 Mayıs Mah. is in
        # Pamukkale).
        self.assertEqual(CAPITAL["27"], "Şehitkamil")
        self.assertEqual(CAPITAL["46"], "Onikişubat")
        self.assertEqual(CAPITAL["20"], "Pamukkale")
        self.assertEqual(CAPITAL["21"], "Yenişehir")


class MatchTest(unittest.TestCase):
    def test_province_prefixes_and_merkez(self):
        world, plates = counties(("59", "Saray"), ("65", "Saray"), ("22", "Merkez"), ("22", "Keşan"))
        tuik = [{"plate": "59", "code": "1596", "label": "Tekirdağ Saray"},
                {"plate": "65", "code": "1597", "label": "Saray"},
                {"plate": "22", "code": "1111", "label": "Edirne Merkez"},
                {"plate": "22", "code": "1112", "label": "Keşan"},
                {"plate": "22", "code": "9999", "label": "Atlantis"}]
        found, unmatched = match_tuik_districts(tuik, world, plates)
        self.assertEqual(found, {"1596": 0, "1597": 1, "1111": 2, "1112": 3})
        self.assertEqual([u["label"] for u in unmatched], ["Atlantis"])


class MetroTest(unittest.TestCase):
    def test_built_up_area_is_the_connected_built_up_hexes_of_the_province(self):
        g = HexGrid(5.0, 7, 1)
        owner = [0, 0, 0, 0, 0, 1, 1]
        developed = [40, 15, 3, 20, 30, 50, 50]  # cell 2 breaks the run; 5-6 are another province
        self.assertEqual(built_up_area(0, 0, owner, developed, g, threshold=10), {0, 1})
        self.assertEqual(built_up_area(4, 0, owner, developed, g, threshold=10), {3, 4})

    def test_metro_districts_touch_the_built_up_area(self):
        touch = {0: {0}, 1: {1}, 2: {3}, 3: {1}}  # district → hexes whose samples include it
        centers = {0: 500_000, 1: 150_000, 2: 150_000, 3: 40_000}
        metro = metro_districts(0, centers, [0, 1, 2, 3], {0, 1}, touch, urban_cell=[0, 1, 3, 1], min_center=100_000)
        self.assertEqual(metro, {0, 1})  # 2 lies outside the area, 3 is too small

    def test_towns_are_single_districts_outside_every_metro(self):
        self.assertEqual(towns({0: 500_000, 1: 150_000, 2: 300_000, 3: 40_000}, [{0, 1}], min_center=100_000), [2])

    def test_rule_texts_format_only_the_numbers(self):
        self.assertIn("100.000", TOWN_RULE)
        self.assertNotIn(") ile. ", METRO_RULE)
        self.assertNotIn("Uzaklık.", METRO_RULE)
        self.assertIn("büyükşehir", TOWN_RULE)

    def test_urban_cell_is_the_most_built_up_own_hex(self):
        county = [0, 0, 0, 1]
        developed = [5, 40, 10, 0]
        self.assertEqual(urban_cells(county, developed, district_cell=[2, 3], n=2), [1, 3])
        self.assertEqual(urban_cells([0, 0], [0, 0], district_cell=[1, 0], n=2), [1, 0])  # no own built-up: fallback


@unittest.skipUnless((WEB_DATA / "world.json").exists() and (INTERIM / "tuik_adnks_ilce.json").exists()
                     and (INTERIM / "_world.json").exists(), "needs built data")
class RealDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pipeline.build.places import metro_and_towns
        cls.w = json.loads((WEB_DATA / "world.json").read_text())
        cls.plates = [s["fips"] for s in cls.w["states"]]
        cls.res = metro_and_towns()

    def test_capitals_exist_among_the_provinces_districts(self):
        names = {}
        world_plate = json.loads((INTERIM / "_world.json").read_text())["data"]["counties"]
        for c, pc in zip(self.w["counties"], world_plate):
            names.setdefault(pc[3:6], set()).add(tr_key(c["name"]))
        for plate, cap in CAPITAL.items():
            self.assertIn(tr_key(cap), names[str(int(plate)).zfill(3)], plate)

    def test_missing_district_file_gives_capital_only_metros_and_no_towns(self):
        from unittest import mock
        from pipeline.build import places
        real = places.load_interim

        def fake(name):
            if name == "tuik_adnks_ilce":
                raise FileNotFoundError(name)
            return real(name)

        with mock.patch.object(places, "load_interim", fake), mock.patch("builtins.print"):
            res = places.metro_and_towns()
        self.assertEqual(res["towns"], [])
        self.assertTrue(all(len(m) == 1 for m in res["metro"].values()))
        self.assertEqual(res["centers"], {})

    def test_all_districts_match(self):
        self.assertEqual(self.res["unmatched"], [])
        self.assertEqual(len(self.res["matched"]), 973)

    def test_istanbul_metro_and_towns(self):
        name = {k: c["name"] for k, c in enumerate(self.w["counties"])}
        self.assertGreaterEqual(len(self.res["metro"]["34"]), 30)
        town_names = {(self.w["counties"][k]["name"], self.res["plate_of"][k]) for k in self.res["towns"]}
        for town in [("Alanya", "07"), ("İskenderun", "31"), ("Bergama", "35"), ("Gebze", "41"), ("İnegöl", "16")]:
            self.assertIn(town, town_names)
        mersin = {self.w["counties"][k]["name"] for k in self.res["metro"]["33"]}
        self.assertIn("Tarsus", mersin)  # one continuous built-up coast with Mersin
        core = {"Esenyurt", "Pendik", "Tuzla", "Beylikdüzü", "Kartal", "Ümraniye", "Sultanbeyli", "Başakşehir", "Üsküdar",
                "Arnavutköy", "Çekmeköy", "Sancaktepe", "Sarıyer"}
        metro_names = {self.w["counties"][k]["name"] for k in self.res["metro"]["34"]}
        self.assertEqual(core - metro_names, set())
        self.assertFalse(any(p == "34" for _, p in town_names))  # no İstanbul district is a town
        antalya = {self.w["counties"][k]["name"] for k in self.res["metro"]["07"]}
        self.assertIn("Konyaaltı", antalya)
        self.assertTrue(all(name[k] != "Merkez" for k in self.res["towns"]))
        ankara = {self.w["counties"][k]["name"] for k in self.res["metro"]["06"]}
        self.assertTrue({"Keçiören", "Yenimahalle", "Mamak", "Etimesgut", "Sincan"} <= ankara)


if __name__ == "__main__":
    unittest.main()
