"""Hand tables placing DHMİ airports and UAB harbour-master areas in the map's districts."""

import json
import unittest

from pipeline.core.paths import INTERIM, WEB_DATA
from pipeline.core.places_tr import AIRPORT_DISTRICT, PORT_DISTRICT, airport_key
from pipeline.core.provinces import tr_key


@unittest.skipUnless((WEB_DATA / "world.json").exists() and (INTERIM / "_world.json").exists(), "needs world")
class TablesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w = json.loads((WEB_DATA / "world.json").read_text())
        pcodes = json.loads((INTERIM / "_world.json").read_text())["data"]["counties"]
        cls.names = {(f"{int(p[3:6]):02d}", tr_key(c["name"])) for c, p in zip(w["counties"], pcodes)}

    def test_every_district_exists(self):
        for table in (AIRPORT_DISTRICT, PORT_DISTRICT):
            for name, (plate, district) in table.items():
                self.assertIn((plate, tr_key(district)), self.names, name)

    def test_every_source_name_is_in_the_tables(self):
        for src, table, key in (("dhmi", AIRPORT_DISTRICT, "airports"), ("uab_limanlar", PORT_DISTRICT, "ports")):
            path = INTERIM / f"{src}.json"
            if not path.exists():
                continue
            for row in json.loads(path.read_text())["data"][key]:
                self.assertIn(airport_key(row["name"]) if src == "dhmi" else row["name"], table, row["name"])


if __name__ == "__main__":
    unittest.main()
