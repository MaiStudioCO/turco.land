"""Semts and city badges (districts.json) from SGK 4/1-a jobs by NACE division."""

import json
import unittest

from pipeline.build.districts import MAX_PER_CITY, lq, make_districts
from pipeline.core.paths import WEB_DATA

DIVS = ["01", "05", "13", "24", "29", "35", "50", "51", "52", "55", "56", "62", "64", "84", "85", "90", "47"]


def province(**jobs):
    base = dict.fromkeys(DIVS, 100)
    base.update({k.lstrip("d"): v for k, v in jobs.items()})
    return base


def sgk():
    prov = {
        "06": province(d84=3000, d62=2000, d64=1500),
        "16": province(d29=4000),  # most of Bursa's jobs in motor vehicles
        "35": province(d50=900, d52=1500, d55=600),
        "41": province(d50=900, d52=1500),  # the same port jobs, no port mapped
        "09": province(d47=10_000),  # an ordinary mixed economy: nothing extreme
        "34": province(d47=200_000),  # a large mixed economy, so the others stand out
    }
    totals = {p: sum(v.values()) for p, v in prov.items()}
    national = {d: sum(p[d] for p in prov.values()) for d in DIVS}
    return {"year": 2025, "divisions": {d: f"Bölüm {d}" for d in DIVS}, "provinces": prov, "national": national,
            "totals": totals, "other_schemes": {}}


CITIES = [{"id": p, "kind": "city", "name": n, "population": pop, "capital": p == "06"}
          for p, n, pop in [("06", "Ankara", 5_900_000), ("16", "Bursa", 3_200_000), ("35", "İzmir", 4_500_000),
                            ("41", "Kocaeli", 2_100_000), ("09", "Aydın", 1_200_000)]] + [
    {"id": "TUR035015", "kind": "town", "name": "Ödemiş", "population": 130_000, "capital": False}]


class LqTest(unittest.TestCase):
    def test_arithmetic(self):
        self.assertAlmostEqual(lq(40, 100, 10, 1000), 40.0)
        self.assertIsNone(lq(None, 100, 10, 1000))
        self.assertIsNone(lq(5, 0, 10, 1000))


class DistrictsTest(unittest.TestCase):
    def setUp(self):
        self.doc = make_districts(sgk(), [], CITIES, ports={"35"}, airports={"06", "35"})
        self.c = self.doc["cities"]

    def test_motor_city(self):
        self.assertEqual(self.c["16"]["badge"]["label"], "Otomotiv şehri")
        self.assertEqual(self.c["16"]["districts"][0]["id"], "industrial_zone")

    def test_capital(self):
        self.assertEqual(self.c["06"]["badge"]["label"], "Başkent")

    def test_harbor_needs_a_port(self):
        self.assertIn("harbor", [d["id"] for d in self.c["35"]["districts"]])
        self.assertNotIn("harbor", [d["id"] for d in self.c["41"]["districts"]])

    def test_at_most_four_strongest_first(self):
        for cid, row in self.c.items():
            ds = row["districts"]
            self.assertLessEqual(len(ds), MAX_PER_CITY)
            self.assertEqual([d["strength"] for d in ds], sorted((d["strength"] for d in ds), reverse=True), cid)

    def test_towns_get_no_entry(self):
        self.assertNotIn("TUR035015", self.c)
        self.assertEqual(set(self.c), {"06", "16", "35", "41", "09"})

    def test_catalog_uses_nace_divisions(self):
        cat = {d["id"]: d for d in self.doc["catalog"]}
        self.assertEqual(cat["campus"]["divisions"], ["72", "85", "62", "63"])
        self.assertNotIn("naics", cat["campus"])
        self.assertNotIn("own", cat["campus"])
        self.assertEqual(cat["industrial_zone"]["name"], "Sanayi bölgesi")
        self.assertTrue(all("division" in t for t in self.c["16"]["top"]))

    def test_university_city(self):
        unis = [{"name": "Adnan Menderes Üniversitesi", "type": "DEVLET", "plate": "09", "students": 200_000,
                 "campus": 190_000}]
        doc = make_districts(sgk(), unis, CITIES, ports=set(), airports=set())
        self.assertEqual(doc["cities"]["09"]["badge"]["label"], "Üniversite şehri")
        self.assertEqual(doc["cities"]["06"]["badge"]["label"], "Başkent")  # the capital still wins

    def test_an_extreme_speciality_outranks_the_university_city(self):
        data = sgk()
        data["provinces"]["78"] = province(d24=1500)  # steel: a speciality inside a broad industrial zone
        data["totals"]["78"] = sum(data["provinces"]["78"].values())
        data["national"] = {d: sum(p[d] for p in data["provinces"].values()) for d in DIVS}
        cities = CITIES + [{"id": "78", "kind": "city", "name": "Karabük", "population": 250_000, "capital": False}]
        unis = [{"name": "Karabük Üniversitesi", "type": "DEVLET", "plate": "78", "students": 50_000, "campus": 48_000}]
        doc = make_districts(data, unis, cities, ports=set(), airports=set())
        self.assertEqual(doc["cities"]["78"]["badge"]["label"], "Çelik şehri")


@unittest.skipUnless((WEB_DATA / "districts.json").exists(), "districts.json not built")
class RealDistrictsTest(unittest.TestCase):
    def test_spot_checks(self):
        c = json.loads((WEB_DATA / "districts.json").read_text())["cities"]
        self.assertEqual(c["06"]["badge"]["label"], "Başkent")
        self.assertEqual(c["16"]["badge"]["label"], "Otomotiv şehri")
        self.assertEqual(c["67"]["badge"]["label"], "Kömür şehri")
        self.assertEqual(c["07"]["badge"]["label"], "Turizm şehri")




@unittest.skipUnless((WEB_DATA / "districts.json").exists(), "districts.json not built")
class RealDistrictsTest(unittest.TestCase):
    def test_no_leftover_keys(self):
        doc = json.loads((WEB_DATA / "districts.json").read_text())
        self.assertTrue(all("national_emp" in d and "us_emp" not in d for d in doc["industries"].values()))
        self.assertTrue(all("counties" not in c for c in doc["cities"].values()))

    def test_badge_text_suffix_follows_the_number(self):
        badge = json.loads((WEB_DATA / "districts.json").read_text())["cities"]["69"]["badge"]  # Bayburt
        self.assertIn("%17'si", badge["text"])  # "yüzde on yedisi", not %17'i

if __name__ == "__main__":
    unittest.main()
