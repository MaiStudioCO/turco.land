"""Simge yerler (wonders.json): UNESCO sites, national parks (DKMP), universities (YÖK)."""

import json
import unittest

from pipeline.build.wonders import UNESCO_TR, make_wonders
from pipeline.core.geo import MapProjection, Shape
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import INTERIM, WEB_DATA
from pipeline.sources.dkmp_milli_park import excel_date, park_name, parse_parks
from pipeline.sources.tuik_manual import parse_yok
from pipeline.sources.unesco_whc import parse_whc


def square(x0, y0, x1, y1):
    return Shape([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]])


# Toy provinces in lon/lat: Bolu (14) a square around 31.5E 40.7N; Kastamonu (37) and Çankırı (18) side by side.
SHAPES = {"14": [square(31, 40.3, 32, 41)], "37": [square(33, 41, 34, 42)], "18": [square(33, 40, 34, 41)]}
ROWS = [
    {1: "TR", 2: "Türkiye-Turkey", 6: 3.0, 7: 3000.0},
    {1: "TR424", 2: "Bolu", 6: 2.0, 7: 2000.0},
    {3: "02.0050", 4: "I", 5: "Abant Gölü MP", 6: 1.0, 7: 1262.0, 8: 38416.0, 10: "40.60890", 11: "31.279666"},
    {3: "02.0022", 4: "I", 5: "Yanlış Yer MP (3)", 6: 1.0, 7: 800.0, 8: 33980.0, 10: "34.617343", 11: "40.022496"},
    {1: "TR821+TR822", 2: "Kastamonu+Çankırı", 6: 1.0, 7: 1118.0},
    {3: "02.0016", 4: "I", 5: "Ilgaz Dağı MP", 6: 1.0, 7: 1117.7, 8: 27913.0, 10: "33.732707", 11: "41.06712"},
]


class DkmpTest(unittest.TestCase):
    def setUp(self):
        self.parks = {p["code"]: p for p in parse_parks(ROWS, SHAPES)}

    def test_excel_serial(self):
        self.assertEqual(excel_date(38416), "2005-03-05")

    def test_swapped_coordinates_are_corrected_by_the_province(self):
        p = self.parks["02.0050"]
        self.assertEqual((p["lon"], p["lat"]), (31.279666, 40.6089))
        self.assertEqual(p["plates"], ["14"])
        self.assertEqual(p["declared"], "2005-03-05")

    def test_point_in_no_listed_province_is_dropped(self):
        p = self.parks["02.0022"]
        self.assertIsNone(p["lon"])
        self.assertIsNone(p["lat"])
        self.assertEqual(p["name"], "Yanlış Yer Milli Parkı")  # footnote mark dropped

    def test_two_province_subtotal(self):
        p = self.parks["02.0016"]
        self.assertEqual(p["plates"], ["37", "18"])
        self.assertEqual((p["lon"], p["lat"]), (33.732707, 41.06712))

    def test_point_just_off_a_generalised_coast_is_kept(self):
        rows = [{1: "TR424", 2: "Bolu", 6: 2.0, 7: 2.0},
                {3: "near", 5: "Kıyı MP", 7: 1.0, 10: "32.02", 11: "40.5"},  # ~1.7 km east of the edge
                {3: "far", 5: "Uzak MP", 7: 1.0, 10: "32.12", 11: "40.5"}]  # ~10 km out
        parks = {p["code"]: p for p in parse_parks(rows, SHAPES)}
        self.assertEqual((parks["near"]["lon"], parks["near"]["lat"]), (32.02, 40.5))
        self.assertIsNone(parks["far"]["lon"])

    def test_point_inside_a_neighbour_is_not_near_enough(self):
        # Kastamonu (37) and Çankırı (18) share the 41°N edge: a Çankırı park listed with a point just inside Kastamonu
        # is within 5 km of its own edge but on another province's land, so it is rejected; a point in the sea is not.
        rows = [{1: "TR822", 2: "Çankırı", 6: 2.0, 7: 2.0},
                {3: "neighbour", 5: "Komşu MP", 7: 1.0, 10: "33.5", 11: "41.02"},  # ~2 km inside Kastamonu
                {3: "sea", 5: "Kıyı MP", 7: 1.0, 10: "34.02", 11: "40.5"}]  # ~1.7 km east of Çankırı, no province
        parks = {p["code"]: p for p in parse_parks(rows, SHAPES)}
        self.assertIsNone(parks["neighbour"]["lon"])
        self.assertEqual((parks["sea"]["lon"], parks["sea"]["lat"]), (34.02, 40.5))

    def test_names(self):
        self.assertEqual(park_name("Troya Tarihi MP"), "Troya Tarihi Milli Parkı")
        self.assertEqual(park_name("Sakarya Meydan Muharebesi TMP (3)"), "Sakarya Meydan Muharebesi Tarihi Milli Parkı")
        self.assertEqual(park_name("Gala Gölü MP "), "Gala Gölü Milli Parkı")


class YokTest(unittest.TestCase):
    def test_campus_students_leave_out_open_and_distance(self):
        rows = [{2: "Üniversite Adı", 3: "Tür", 4: "İl", 5: "Öğrenim Türü"},
                {2: "ATATÜRK ÜNİVERSİTESİ", 3: "DEVLET", 4: "ERZURUM", 5: "BİRİNCİ Ö.", 20: "50000"},
                {2: "ATATÜRK ÜNİVERSİTESİ", 3: "DEVLET", 4: "ERZURUM", 5: "İKİNCİ Ö.", 20: "8000"},
                {2: "ATATÜRK ÜNİVERSİTESİ", 3: "DEVLET", 4: "ERZURUM", 5: "AÇIK Ö.", 20: "400000"},
                {2: "ATATÜRK ÜNİVERSİTESİ", 3: "DEVLET", 4: "ERZURUM", 5: "UZAKTAN Ö.", 20: "1000"},
                {2: "ATATÜRK ÜNİVERSİTESİ", 3: "DEVLET", 4: "ERZURUM", 5: "TOPLAM", 20: "459000"},
                {2: "İSTANBUL MEDİPOL ÜNİVERSİTESİ", 3: "VAKIF", 4: "İSTANBUL", 5: "BİRİNCİ Ö.", 20: "49066"},
                {2: "İSTANBUL MEDİPOL ÜNİVERSİTESİ", 3: "VAKIF", 4: "İSTANBUL", 5: "TOPLAM", 20: "49066"},
                {2: "TOPLAM", 20: "508066"}]
        out = {u["name"]: u for u in parse_yok(rows)}
        self.assertEqual(out["Atatürk Üniversitesi"], {"name": "Atatürk Üniversitesi", "type": "DEVLET", "plate": "25",
                                                       "students": 459000, "campus": 58000})
        self.assertEqual(out["İstanbul Medipol Üniversitesi"]["plate"], "34")
        self.assertEqual(len(out), 2)


WHC = {"total_count": 1, "results": [{
    "id_no": "357", "name_en": "Göreme National Park and the Rock Sites of Cappadocia", "category": "Mixed",
    "date_inscribed": "1985", "geo_point_2d": {"lon": 34.8989, "lat": 38.5251},
    "components_list": json.dumps([{"latitude": 38.5947, "longitude": 34.9988}, {"latitude": 38.5736, "longitude": 34.9982}])}]}


class UnescoTest(unittest.TestCase):
    def test_parse(self):
        (s,) = parse_whc(WHC)
        self.assertEqual(s["id"], "357")
        self.assertEqual(s["year"], 1985)
        self.assertEqual(s["points"], [[34.9988, 38.5947], [34.9982, 38.5736]])
        self.assertEqual((s["lon"], s["lat"]), (34.8989, 38.5251))

    def test_count_mismatch_raises(self):
        with self.assertRaises(ValueError):
            parse_whc({"total_count": 2, "results": WHC["results"]})

    @unittest.skipUnless((INTERIM / "unesco_whc.json").exists(), "unesco_whc not processed")
    def test_every_site_has_a_turkish_name(self):
        sites = json.loads((INTERIM / "unesco_whc.json").read_text())["data"]["sites"]
        self.assertEqual(len(sites), 22)
        self.assertEqual({s["id"] for s in sites} - set(UNESCO_TR), set())


@unittest.skipUnless((WEB_DATA / "world.json").exists() and (WEB_DATA / "cities.json").exists()
                     and (INTERIM / "_world.json").exists(), "needs world and cities")
class WondersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = json.loads((WEB_DATA / "world.json").read_text())
        cls.cities = json.loads((WEB_DATA / "cities.json").read_text())
        cls.proj = MapProjection(**json.loads((INTERIM / "_world.json").read_text())["data"]["projection"])
        cls.grid = HexGrid(**cls.world["grid"])
        unesco = [{"id": "356", "name_en": "Historic Areas of Istanbul", "category": "Cultural", "year": 1985,
                   "lon": 28.9566, "lat": 41.0174, "points": [[28.9566, 41.0174]]},
                  {"id": "357", "name_en": "Göreme", "category": "Mixed", "year": 1985, "lon": 34.8989, "lat": 38.5251,
                   "points": [[34.9988, 38.5947]]}]
        parks = [{"code": "a", "name": "Uludağ Milli Parkı", "plates": ["16"], "ha": 10978, "declared": "1961-09-20",
                  "lon": 29.126747, "lat": 40.127419},
                 {"code": "b", "name": "Yerinde Yok Milli Parkı", "plates": ["06"], "ha": 99999, "declared": None,
                  "lon": None, "lat": None},
                 {"code": "c", "name": "Kuş Cenneti Milli Parkı", "plates": ["10"], "ha": 17058, "declared": "1959-07-27",
                  "lon": 27.953749, "lat": 40.200654}]
        unis = [{"name": f"Üniversite {k}", "type": "DEVLET", "plate": "34", "students": 50000 - k, "campus": 40000 - k}
                for k in range(4)]
        cls.doc = make_wonders(unesco, parks, unis, cls.world, cls.grid, cls.proj, cls.cities)

    def test_turkish_names_and_rules(self):
        w = {x["id"]: x for x in self.doc["wonders"]}
        self.assertEqual(w["unesco-356"]["name"], "İstanbul'un Tarihi Alanları")
        self.assertEqual(w["unesco-357"]["kind"], "landmark")
        self.assertEqual(w["unesco-357"]["metrics"]["category"], "Karma")
        self.assertEqual(w["unesco-356"]["state"], "34")
        self.assertNotIn("park-b", w)  # unplaced park left out, and named in its rule
        park_rule = next(r for r in self.doc["rules"] if r["id"] == "national_park")
        self.assertIn("Yerinde Yok", park_rule["text"])
        self.assertEqual(w["park-a"]["kind"], "natural")
        self.assertEqual(w["park-a"]["metrics"], {"ha": 10978, "declared": "1961-09-20"})
        self.assertEqual({r["id"] for r in self.doc["rules"]}, {"unesco", "national_park", "university"})

    def test_university_ids_are_name_slugs(self):
        ids = [x["id"] for x in self.doc["wonders"] if x["rule"] == "university"]
        self.assertIn("univ-universite-0", ids)
        unis = [{"name": "Selçuk Üniversitesi", "type": "DEVLET", "plate": "42", "students": 9, "campus": 9},
                {"name": "Ankara Hacı Bayram Veli Üniversitesi", "type": "DEVLET", "plate": "06", "students": 5, "campus": 5}]
        first = make_wonders([], [], unis, self.world, self.grid, self.proj, self.cities)
        bigger = [{"name": "Yeni Üniversite", "type": "VAKIF", "plate": "34", "students": 99, "campus": 99}] + unis
        second = make_wonders([], [], bigger, self.world, self.grid, self.proj, self.cities)
        id_of = lambda doc, name: next(x["id"] for x in doc["wonders"] if x["name"] == name)
        self.assertEqual(id_of(first, "Selçuk Üniversitesi"), "univ-selcuk-universitesi")
        self.assertEqual(id_of(first, "Ankara Hacı Bayram Veli Üniversitesi"), "univ-ankara-haci-bayram-veli-universitesi")
        self.assertEqual(id_of(second, "Selçuk Üniversitesi"), "univ-selcuk-universitesi")  # stable when ranks move

    def test_ranks_within_each_rule(self):
        by = {}
        for x in self.doc["wonders"]:
            by.setdefault(x["rule"], []).append(x["rank"])
        for rule, ranks in by.items():
            self.assertEqual(sorted(ranks), list(range(1, len(ranks) + 1)), rule)
        parks = sorted((x for x in self.doc["wonders"] if x["rule"] == "national_park"), key=lambda x: x["rank"])
        self.assertEqual([p["name"] for p in parks], ["Kuş Cenneti Milli Parkı", "Uludağ Milli Parkı"])

    def test_no_two_wonders_share_a_cell(self):
        cells = [x["cell"] for x in self.doc["wonders"]]
        self.assertEqual(len(cells), len(set(cells)))
        for x in self.doc["wonders"]:
            self.assertGreaterEqual(self.world["owner"][x["cell"]], 0)
            self.assertEqual(self.grid.cell_at(x["x"], x["y"]), x["cell"])
        self.assertEqual(sum(x["rule"] == "university" for x in self.doc["wonders"]), 4)  # four in İstanbul, spread




@unittest.skipUnless((WEB_DATA / "wonders.json").exists(), "wonders.json not built")
class RealUniversitiesTest(unittest.TestCase):
    def test_the_twenty_largest_universities_each_on_its_own_hex(self):
        w = json.loads((WEB_DATA / "wonders.json").read_text())["wonders"]
        unis = sorted((x for x in w if x["rule"] == "university"), key=lambda x: x["rank"])
        self.assertEqual(len(unis), 20)
        students = [u["metrics"]["students"] for u in unis]
        self.assertEqual(students, sorted(students, reverse=True))
        self.assertEqual(len({x["cell"] for x in w}), len(w))

if __name__ == "__main__":
    unittest.main()
