"""Industries (SGK divisions), GDP industries (TÜİK A10) and the five yields."""

import unittest

from pipeline.build.economy import (
    ECON_KEYS, GDP_INDUSTRIES, INDUSTRIES, YIELDS, economy, gdp_profile, jobs,
)

SGK_DIVISIONS = (
    [f"{d:02d}" for d in [*range(1, 4), *range(5, 10), *range(10, 34), *range(35, 40), *range(41, 44), 46, 47,
                          *range(49, 54), 55, 56, *range(58, 67), *range(68, 76), *range(77, 83), *range(84, 89),
                          *range(90, 100)]]
    + ["EK9"]
)


class IndustriesTest(unittest.TestCase):
    def test_every_division_maps_to_exactly_one_industry(self):
        owners = {code: [k for k, (codes, _) in INDUSTRIES.items() if code in codes] for code in SGK_DIVISIONS}
        self.assertEqual({c: o for c, o in owners.items() if len(o) != 1}, {})

    def test_yield_industries_exist_and_labels_are_turkish(self):
        self.assertEqual([y["key"] for y in YIELDS], ["food", "production", "gold", "science", "culture"])
        self.assertEqual([y["label"] for y in YIELDS], ["Gıda", "Üretim", "Altın", "Bilim", "Kültür"])
        for y in YIELDS:
            self.assertTrue(set(y["industries"]) <= set(INDUSTRIES), y["key"])
        self.assertEqual(next(y for y in YIELDS if y["key"] == "gold")["unit"], "try")
        for y in YIELDS:
            if y["unit"] == "workers":
                self.assertIn("4/1-b", y["description"])


class JobsTest(unittest.TestCase):
    def test_sums_divisions_and_keeps_unknown_as_none(self):
        full = {c: 0 for codes, _ in INDUSTRIES.values() for c in codes}
        out = jobs({**full, "01": 5, "02": 1, "10": 7, "EK9": 2})
        self.assertEqual(out["agriculture"], 6)
        self.assertEqual(out["manufacturing"], 7)
        self.assertEqual(out["household"], 2)
        self.assertEqual(jobs(None), {k: None for k in INDUSTRIES})

    def test_a_missing_or_null_division_makes_the_industry_unknown(self):
        self.assertIsNone(jobs({"01": 5, "02": None, "03": 1})["agriculture"])
        self.assertIsNone(jobs({"01": 5, "03": 1})["agriculture"])  # 02 not reported: not a complete sum


class GdpTest(unittest.TestCase):
    CODES = {"A": 10, "BTE": 50, "C": 40, "F": 8, "GTI": 30, "J": 4, "K": 6, "L": 12, "M_N": 9, "OTQ": 15, "RTU": 3,
             "B1G": 147, "D21X31": 20, "B1GQ": 167}

    def test_profile(self):
        gdp, by = gdp_profile(self.CODES)
        self.assertEqual(gdp, 167)
        self.assertEqual(by["industry"], 10)  # BTE − C
        self.assertEqual(by["manufacturing"], 40)
        self.assertEqual(set(by), set(GDP_INDUSTRIES))
        self.assertEqual(sum(by.values()) + self.CODES["D21X31"], gdp)

    def test_missing(self):
        self.assertEqual(gdp_profile(None), (None, {k: None for k in GDP_INDUSTRIES}))


class EconomyTest(unittest.TestCase):
    def test_all_keys_and_yields(self):
        full = {c: 0 for codes, _ in INDUSTRIES.values() for c in codes}
        e = economy(1000, {**full, "01": 5, "10": 7, "41": 3, "62": 4, "85": 2, "90": 1, "55": 6}, GdpTest.CODES, 2024)
        self.assertEqual(set(ECON_KEYS) - set(e), set())
        self.assertEqual(e["population"], 1000)
        self.assertEqual(e["gdp"], 167)
        self.assertEqual(e["gdp_year"], 2024)
        self.assertEqual(e["yields"]["gold"], 167)
        self.assertEqual(e["yields"]["food"], 5)
        self.assertIsNone(e["median_income"])
        self.assertEqual(e["yields"]["production"], 10)
        self.assertIsNone(economy(1, {"01": 5}, None, None)["yields"]["production"])  # nothing reported → unknown

    def test_without_inputs(self):
        e = economy(None, None, None, None)
        self.assertTrue(all(v is None for v in e["yields"].values()))
        self.assertIsNone(e["employed"])


if __name__ == "__main__":
    unittest.main()
