"""Power plants (WRI GPPD, Türkiye rows) as resources, and province energy totals."""

import json
import unittest

from pipeline.build.resources import energy_by_state, make_resources, tr_name
from pipeline.core.geo import MapProjection
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import INTERIM, WEB_DATA
from pipeline.sources.wri_gppd import parse_gppd

CSV = ("country,country_long,name,gppd_idnr,capacity_mw,latitude,longitude,primary_fuel,commissioning_year,owner\n"
       "TUR,Turkey,Afsin-Elbistan B,X1,1440,38.3466,36.9879,Coal,,EÜAŞ\n"
       "TUR,Turkey,Small Coal,X2,120,39.9,32.8,Coal,,\n"
       "TUR,Turkey,Ataturk,X3,2405,37.4826,38.3168,Hydro,1992,DSİ\n"
       "TUR,Turkey,Wind A,X4,30,38.4,26.9,Wind,,\n"
       "TUR,Turkey,Wind B,X5,30,38.4001,26.9001,Wind,,\n"
       "GRC,Greece,Far Away,X6,900,40.6,22.9,Gas,,\n"
       "TUR,Turkey,Oil One,X7,50,39.0,35.0,Oil,,\n")


class ParseTest(unittest.TestCase):
    def test_only_turkish_rows(self):
        rows = parse_gppd(CSV)
        self.assertEqual({r["name"] for r in rows}, {"Afsin-Elbistan B", "Small Coal", "Ataturk", "Wind A", "Wind B", "Oil One"})


class NameTest(unittest.TestCase):
    def test_english_suffixes_become_turkish(self):
        self.assertEqual(tr_name("Atatürk Dam", "hydro"), "Atatürk Barajı")
        self.assertEqual(tr_name("Soma power station", "coal_plant"), "Soma Termik Santrali")
        self.assertEqual(tr_name("Cenal power station", "gas_plant"), "Cenal Santrali")
        self.assertEqual(tr_name("Afşin Elbistan Termik Santrali", "coal_plant"), "Afşin Elbistan Termik Santrali")


@unittest.skipUnless((WEB_DATA / "world.json").exists() and (INTERIM / "_world.json").exists(), "needs world")
class ResourcesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = json.loads((WEB_DATA / "world.json").read_text())
        cls.proj = MapProjection(**json.loads((INTERIM / "_world.json").read_text())["data"]["projection"])
        cls.grid = HexGrid(**cls.world["grid"])

    def test_thresholds_clusters_and_types(self):
        out = make_resources(parse_gppd(CSV), self.world, self.grid, self.proj, cities=[])
        names = {(i["type"], i["name"]) for i in out["items"]}
        self.assertIn(("coal_plant", "Afsin-Elbistan B"), names)
        self.assertIn(("hydro", "Ataturk"), names)
        afsin = next(i for i in out["items"] if i["name"] == "Afsin-Elbistan B")
        self.assertEqual(afsin["state"], "46")  # Kahramanmaraş
        self.assertNotIn(("coal_plant", "Small Coal"), names)  # below 300 MW
        self.assertTrue(all(i["type"] != "oil" for i in out["items"]))
        wind = [i for i in out["items"] if i["type"] == "wind"]
        self.assertEqual(len(wind), 1)  # two 30 MW farms in one hex: 60 MW ≥ 50 MW cluster
        self.assertEqual(wind[0]["value"], 60)
        self.assertIn("2021", out["summary"]["note"])

    def test_point_abroad_snaps_within_one_hex_or_is_dropped(self):
        near = "TUR,Turkey,Coast,X8,900,41.25,29.10,Gas,,\n"  # Black Sea, one hex off İstanbul
        far = "TUR,Turkey,Lost,X9,900,43.30,34.00,Gas,,\n"  # mid Black Sea
        head = CSV.splitlines()[0] + "\n"
        out = make_resources(parse_gppd(head + near + far), self.world, self.grid, self.proj, cities=[])
        names = [i["name"] for i in out["items"]]
        self.assertNotIn("Lost", names)
        self.assertIn("Coast", names)
        for it in out["items"]:
            self.assertGreaterEqual(self.world["owner"][it["cell"]], 0)
            self.assertEqual(self.grid.cell_at(it["x"], it["y"]), it["cell"])

    def test_energy_totals(self):
        out = make_resources(parse_gppd(CSV), self.world, self.grid, self.proj, cities=[])
        e = energy_by_state(out)
        for plate, rec in e.items():
            self.assertEqual(rec["total"], sum(rec["by_type"].values()))
            self.assertEqual(rec["unit"], "MW")




class NameDistrictTest(unittest.TestCase):
    def test_a_unique_district_in_the_name_wins_over_a_neighbouring_coordinate(self):
        from pipeline.build.resources import name_district
        counties = [{"geoid": "TUR041006", "name": "Gebze"}, {"geoid": "TUR010002", "name": "Bandırma"},
                    {"geoid": "TUR018005", "name": "Kurşunlu"}, {"geoid": "TUR054001", "name": "Adapazarı"}]
        self.assertEqual(name_district("Enka Gebze Doğalgaz Santrali", "54", counties), 0)
        self.assertIsNone(name_district("Bandırma Kurşunlu", "10", counties))  # Bandırma is in its own il: stays
        self.assertIsNone(name_district("Adapazarı Santrali", "54", counties))  # already in the named district's il


@unittest.skipUnless((WEB_DATA / "resources.json").exists(), "resources.json not built")
class RealPlacementTest(unittest.TestCase):
    def test_named_plants_sit_in_their_named_province(self):
        items = {it["name"]: it for it in json.loads((WEB_DATA / "resources.json").read_text())["items"]}
        self.assertEqual(items["Enka Gebze Doğalgaz Santrali"]["state"], "41")  # WRI's point is Adapazarı's
        self.assertEqual(items["Bandırma Kurşunlu"]["state"], "10")

if __name__ == "__main__":
    unittest.main()
