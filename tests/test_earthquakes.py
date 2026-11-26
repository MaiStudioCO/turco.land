"""Earthquakes: USGS history and AFAD recent events, kept near Türkiye, with Turkish names for the notable ones."""

import json
import unittest

from pipeline.build.earthquakes import make_earthquakes, nearest_turkish
from pipeline.core.geo import MapProjection
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import INTERIM, WEB_DATA
from pipeline.sources.afad_deprem import parse_afad
from pipeline.sources.usgs_deprem import parse_usgs

USGS_CSV = ("time,latitude,longitude,depth,mag,magType,nst,gap,dmin,rms,net,id,updated,place,type\n"
            '1999-08-17T00:01:39.070Z,40.748,29.864,17,7.6,mw,,,,,us,usp0009d4z,2020,"Izmit, Turkey",earthquake\n'
            '2023-02-06T01:17:34.342Z,37.226,37.014,10,7.8,mww,,,,,us,us6000jllz,2023,"Pazarcik earthquake, Turkey",earthquake\n'
            '2023-02-06T10:24:48.810Z,38.011,37.196,7.4,7.5,mww,,,,,us,us6000jlqa,2023,"Elbistan earthquake, Turkey",earthquake\n'
            '2020-01-01T00:00:00.000Z,39.100,22.000,10,5.0,mb,,,,,us,usfar,2020,"Greece",earthquake\n')


class SourceLabelTest(unittest.TestCase):
    def test_usgs_is_labelled_a_foreign_public_source(self):
        from pipeline.sources.usgs_deprem import UsgsDeprem
        self.assertIn("Türkiye kamu kurumu verisi değildir", UsgsDeprem.info.description)


@unittest.skipUnless((WEB_DATA / "world.json").exists() and (INTERIM / "_world.json").exists(), "needs world")
class EarthquakesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.world = json.loads((WEB_DATA / "world.json").read_text())
        cls.proj = MapProjection(**json.loads((INTERIM / "_world.json").read_text())["data"]["projection"])
        cls.grid = HexGrid(**cls.world["grid"])

    def run_make(self, usgs, afad=()):
        return make_earthquakes(usgs, list(afad), self.world, self.grid, self.proj)

    def test_usgs_rows_drop_place(self):
        rows = parse_usgs(USGS_CSV)
        self.assertEqual(len(rows), 4)
        self.assertNotIn("place", rows[0])
        self.assertEqual(rows[0]["mag"], 7.6)

    def test_far_foreign_events_dropped_near_sea_events_kept(self):
        out = self.run_make(parse_usgs(USGS_CSV))
        self.assertEqual(len(out["events"]["rows"]), 3)  # the Greek mainland event is > 50 km from Türkiye
        samos = {"time": "2020-10-30T11:51:27Z", "lat": 37.90, "lon": 26.79, "depth": 21, "mag": 7.0, "magType": "mww", "id": "x"}
        kept = self.run_make([samos])
        self.assertEqual(len(kept["events"]["rows"]), 1)
        self.assertEqual(kept["events"]["rows"][0][-1], "35")  # nearest Turkish land: İzmir

    def test_epicentres_on_foreign_land_are_dropped(self):
        # 1930 Salmas: epicentre in Iran, within 50 km of Van; it must not be filed or named as a Van earthquake
        salmas = {"time": "1930-05-06T22:34:00Z", "lat": 38.15, "lon": 44.70, "depth": 15, "mag": 7.1,
                  "magType": "mw", "id": "salmas"}
        x, y = self.proj(salmas["lon"], salmas["lat"])
        self.assertEqual(self.world["owner"][self.grid.cell_at(x, y)], -2)  # foreign land in world.json
        out = self.run_make([salmas], [{**salmas, "time": "2026-11-20T00:00:00Z"}])
        self.assertEqual(out["events"]["rows"], [])
        self.assertEqual(out["notable"], [])
        self.assertEqual(out["recent"], [])

    def test_notable_names(self):
        out = self.run_make(parse_usgs(USGS_CSV))
        names = {n["date"]: [] for n in out["notable"]}
        for n in out["notable"]:
            names[n["date"]].append(n["name"])
        self.assertIn("1999 Gölcük (Marmara) depremi", names["1999-08-17"])
        self.assertEqual(sorted(names["2023-02-06"]), ["2023 Kahramanmaraş depremi (Elbistan)",
                                                         "2023 Kahramanmaraş depremi (Pazarcık)"])

    def test_no_foreign_strings(self):
        out = self.run_make(parse_usgs(USGS_CSV))
        text = json.dumps(out, ensure_ascii=False)
        for word in ("Greece", "Turkey", "Izmit", "earthquake"):
            self.assertNotIn(word, text)

    def test_afad_recent(self):
        rows = parse_afad([{"eventID": "1", "latitude": "38.384", "longitude": "38.94467", "depth": "12", "type": "ML",
                            "magnitude": "3.1", "country": "Türkiye", "province": "Elazığ", "date": "2026-11-25T21:05:28"},
                           {"eventID": "2", "latitude": "33.5", "longitude": "36.3", "depth": "10", "type": "ML",
                            "magnitude": "4.0", "country": "Suriye", "province": "Hatay", "date": "2026-11-24T10:00:00"}])
        out = self.run_make([], rows)
        self.assertEqual(len(out["recent"]), 1)  # the Syrian event is far from Turkish land
        self.assertEqual(out["recent"][0]["state"], "23")
        self.assertNotIn("Suriye", json.dumps(out, ensure_ascii=False))

    def test_nearest_turkish(self):
        cell = self.grid.cell_at(*self.proj(32.85, 39.93))
        self.assertEqual(nearest_turkish(cell, self.world["owner"], self.grid, 50.0), cell)




@unittest.skipUnless((WEB_DATA / "earthquakes.json").exists(), "earthquakes.json not built")
class RealProvinceTest(unittest.TestCase):
    def test_land_epicentre_takes_the_province_it_lies_in(self):
        from pipeline.sources.dkmp_milli_park import province_shapes
        shapes = province_shapes()
        usgs = {e["id"]: e for e in json.loads((INTERIM / "usgs_deprem.json").read_text())["data"]["events"]}
        eq = json.loads((WEB_DATA / "earthquakes.json").read_text())
        checked = 0
        for q in eq["notable"]:
            ev = usgs[q["id"]]
            inside = [p for p, ss in shapes.items() if any(s.contains(ev["lon"], ev["lat"]) for s in ss)]
            if inside:  # on land: the boundary decides, not the hex (the 1939 Erzincan epicentre lies in Gümüşhane)
                self.assertEqual(q["state"], inside[0], q["name"])
                checked += 1
        self.assertGreater(checked, 15)

if __name__ == "__main__":
    unittest.main()
