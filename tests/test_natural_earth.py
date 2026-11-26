"""Natural Earth for the Türkiye window: foreign land without names, lakes and rivers clipped to the window."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.core import region
from pipeline.sources.natural_earth import TAG, NaturalEarth


def square(lon, lat, d=0.5):
    return {"type": "Polygon", "coordinates": [[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]}


def fc(features):
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": p, "geometry": g} for p, g in features]}


class NaturalEarthTest(unittest.TestCase):
    def run_process(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("pipeline.core.source.RAW", Path(d)):
            raw = Path(d) / "natural_earth" / TAG
            raw.mkdir(parents=True)
            files = dict(zip(NaturalEarth.FILES, [
                fc([({"ADM0_A3": "TUR", "ADMIN": "Turkey"}, square(32, 39)),
                    ({"ADM0_A3": "GRC", "ADMIN": "Greece"}, square(26.2, 39.0)),
                    ({"ADM0_A3": "FRA", "ADMIN": "France"}, square(2, 47))]),
                fc([({"name": "Van"}, square(42.7, 38.5)), ({"name": "Léman"}, square(6.5, 46.4))]),
                fc([({"name": "Kızılırmak", "scalerank": 5, "featurecla": "River"},
                     {"type": "LineString", "coordinates": [[34.0, 39.0], [35.0, 40.0]]})]),
            ]))
            for name, doc in files.items():
                (raw / f"{name}.geojson").write_text(json.dumps(doc))
            return NaturalEarth().process()

    def test_uses_1_to_10m_files(self):
        self.assertTrue(all(name.startswith("ne_10m_") for name in NaturalEarth.FILES))

    def test_foreign_land_has_no_names_and_excludes_turkey(self):
        out = self.run_process()
        self.assertEqual(len(out["countries"]), 1)  # Greece; Türkiye itself and France (outside) dropped
        self.assertEqual(set(out["countries"][0]), {"rings"})

    def test_lakes_and_rivers_clipped_to_the_window(self):
        out = self.run_process()
        self.assertEqual([l["name"] for l in out["lakes"]], ["Van"])
        self.assertEqual([r["name"] for r in out["rivers"]], ["Kızılırmak"])

    def test_window_contains_the_bbox(self):
        x0, y0, x1, y1 = region.WINDOW
        b = region.BBOX
        self.assertTrue(x0 < b[0] and y0 < b[1] and x1 > b[2] and y1 > b[3])


if __name__ == "__main__":
    unittest.main()
