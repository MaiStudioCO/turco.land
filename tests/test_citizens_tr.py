"""Şehir halkı (citizens.json): workforce by workplace activity, age, education and registration province."""

import json
import unittest

from pipeline.build.citizens import FIGURES, GROUPS, largest_remainder, make_citizens
from pipeline.core.paths import WEB_DATA

AGES = ["Y0T4", "Y5T9", "Y10T14", "Y15T19", "Y20T24", "Y25T29", "Y30T34", "Y35T39", "Y40T44", "Y45T49", "Y50T54",
        "Y55T59", "Y60T64", "Y65T69", "Y70T74", "Y75T79", "Y80T84", "Y85T89", "Y_GE90"]
JOBS = {"agriculture": 10, "mining": 1, "manufacturing": 50, "utilities": 2, "construction": 7, "trade": 20,
        "transport": 5, "accommodation": 6, "information": 4, "finance": 3, "real_estate": 1, "professional": 5,
        "admin": 8, "public_admin": 2, "education": 3, "health": 4, "arts": 1, "other": 1, "household": 0}
CITIES = [{"id": "06", "kind": "city", "jobs": JOBS}, {"id": "02", "kind": "city", "jobs": JOBS},
          {"id": "TUR001001", "kind": "town", "jobs": {k: None for k in JOBS}}]
YAS = {"age": {"06": {"T": {a: 10 for a in AGES}}}, "age_national": {"T": {a: 100 for a in AGES}}}
EGT = {"provinces": {"06": {"11": 5, "13": 5, "2": 20, "33": 10, "343": 5, "45": 30, "516": 20, "52": 4, "53": 1,
                            "_U": 9}},
       "national": {"11": 50, "13": 50, "2": 300, "33": 100, "343": 50, "45": 250, "516": 150, "52": 30, "53": 5,
                    "_U": 10}}
KAY = {"residents": {"06": {"06": 60, "19": 15, "18": 10, "66": 8, "34": 7}}, "total": {"06": 100}}
NIP = {"median_age": {"06": {"2025": {"T": 36.4, "M": 35.1, "F": 37.6}}}}
SGK = {"national": {"01": 100, "10": 500, "41": 70, "85": 30, "86": 40, "46": 200}}


def build(**over):
    args = dict(cities=CITIES, yas=YAS, egitim=EGT, kayitli=KAY, nip=NIP, sgk=SGK)
    args.update(over)
    return make_citizens(**args)


class CitizensTest(unittest.TestCase):
    def test_largest_remainder_keeps_the_sum(self):
        self.assertEqual(sum(largest_remainder({"a": 1, "b": 1, "c": 1}, 20).values()), 20)
        self.assertEqual(largest_remainder({"a": 0, "b": 0}, 5), {"a": 0, "b": 0})

    def test_workforce_and_age_figures(self):
        r = build()["cities"]["06"]
        self.assertEqual(sum(r["workforce"]["figures"].values()), FIGURES["workforce"])
        self.assertEqual(sum(r["age"]["figures"].values()), FIGURES["age"])
        self.assertEqual(r["workforce"]["counts"]["maker"], 53)
        self.assertEqual(r["age"]["counts"], {"child": 30, "young": 30, "midlife": 70, "elder": 60})
        self.assertEqual(r["age"]["median"], 36.4)

    def test_education_excludes_unknown(self):
        e = build()["cities"]["06"]["education"]
        self.assertEqual(e["total"], 100)
        self.assertEqual(e["unknown"], 9)
        self.assertEqual(e["counts"]["graduate"], 5)
        self.assertEqual(e["university_plus"], 0.25)

    def test_nativity_and_origins(self):
        n = build()["cities"]["06"]["nativity"]
        self.assertEqual(n["counts"], {"same_province": 60, "other_province": 40})
        self.assertEqual([o["plate"] for o in n["origins"]], ["19", "18", "66"])
        self.assertEqual(n["origins"][0]["name"], "Çorum")

    def test_missing_rows_are_null_and_towns_null(self):
        doc = build(egitim=None)
        self.assertIsNone(doc["cities"]["06"]["education"])
        self.assertIsNone(doc["cities"]["TUR001001"])
        self.assertNotIn("commute", doc["cities"]["06"])  # no Turkish commute data: no row at all
        self.assertNotIn("commute", doc["groups"])
        self.assertNotIn("commute", doc["rows"])
        self.assertIsNone(doc["cities"]["02"]["age"])  # no age data for plate 02

    def test_groups_are_turkish_and_complete(self):
        doc = build()
        self.assertEqual(set(doc["groups"]), set(GROUPS))
        self.assertEqual(doc["groups"]["workforce"][0]["label"], "Çiftçi ve ormancı")
        self.assertTrue(all(g["label"] and g["lines"] for gs in doc["groups"].values() for g in gs))


@unittest.skipUnless((WEB_DATA / "citizens.json").exists(), "citizens.json not built")
class RealCitizensTest(unittest.TestCase):
    def test_every_city_present(self):
        doc = json.loads((WEB_DATA / "citizens.json").read_text())
        cities = json.loads((WEB_DATA / "cities.json").read_text())
        self.assertEqual(set(doc["cities"]), {c["id"] for c in cities})
        self.assertIsNotNone(doc["cities"]["34"]["workforce"])


if __name__ == "__main__":
    unittest.main()
