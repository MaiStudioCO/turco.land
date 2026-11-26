"""The map region: an Albers projection fitted to Türkiye."""

import math
import unittest

from pipeline.core import region
from pipeline.core.geo import R_EARTH_KM, MapProjection


def shoelace(pts):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))) / 2


class RegionTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(region.ALBERS, {"lat1": 37.0, "lat2": 41.0, "lat0": 39.0, "lon0": 35.0})
        self.assertEqual(region.BBOX, (25.5, 34.4, 45.0, 42.5))  # south edge lowered from 35.5 so Cyprus is whole
        self.assertTrue(7.0 <= region.HEX_RADIUS_KM <= 9.0)

    def test_projection_roundtrip_ankara(self):
        p = MapProjection(0, 0, 0)
        lon, lat = p.inverse(*p(32.85, 39.93))
        self.assertAlmostEqual(lon, 32.85, places=6)
        self.assertAlmostEqual(lat, 39.93, places=6)

    def test_west_to_east_order(self):
        p = MapProjection(0, 0, 0)
        self.assertLess(p(26.56, 41.68)[0], p(32.85, 39.93)[0])  # Edirne west of Ankara
        self.assertLess(p(32.85, 39.93)[0], p(43.10, 40.60)[0])  # Ankara west of Kars

    def test_to_dict_roundtrip_keeps_albers(self):
        p = MapProjection(1.5, 2.5, 80.0)
        self.assertIn("albers", p.to_dict())
        self.assertEqual(MapProjection(**p.to_dict())(30.0, 38.0), p(30.0, 38.0))

    def test_scale_is_equal_area_near_centre(self):
        p = MapProjection(0, 0, 0)
        n = 100
        edge = (
            [(35 + k / n, 39.0) for k in range(n)]
            + [(36.0, 39 + k / n) for k in range(n)]
            + [(36 - k / n, 40.0) for k in range(n)]
            + [(35.0, 40 - k / n) for k in range(n)]
        )
        projected_area = shoelace([p(lon, lat) for lon, lat in edge])
        sphere_area = R_EARTH_KM**2 * math.radians(1) * (math.sin(math.radians(40)) - math.sin(math.radians(39)))
        self.assertLess(abs(projected_area / sphere_area - 1), 0.005)


if __name__ == "__main__":
    unittest.main()
