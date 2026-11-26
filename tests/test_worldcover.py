"""WorldCover: resampling COG squares onto the lon/lat lattice; missing squares are no-data."""

import unittest

from pipeline.core.tiff import Cog
from pipeline.sources.worldcover import CHAR, NO_DATA, choose_level, sample_window, square_origin, squares_for
from test_tiff import make_tiff

TOP_FOREST_BOTTOM_CROP = [[10 if y < 4 else 40 for _ in range(8)] for y in range(8)]
OVERVIEW = [[10 if y < 2 else 40 for _ in range(4)] for y in range(4)]


def cog():
    blob = make_tiff([(TOP_FOREST_BOTTOM_CROP, 4), (OVERVIEW, 4)])
    return Cog(lambda start, length: blob[start : start + length])


class WorldCoverTest(unittest.TestCase):
    def test_square_origin(self):
        self.assertEqual(square_origin("N39E030"), (30, 39))
        self.assertEqual(square_origin("S03W012"), (-12, -3))

    def test_squares_for_window_uses_overlap_not_corners(self):
        grid = [("N39E030", (30, 39)), ("N36E021", (21, 36)), ("N42E045", (45, 42))]
        self.assertEqual(squares_for(grid, (32.0, 40.0, 33.5, 40.5)), ["N39E030"])
        self.assertEqual(squares_for(grid, (23.5, 37.0, 24.5, 38.0)), ["N36E021"])  # no corner of 21–24E inside

    def test_choose_level_is_the_coarsest_within_the_limit(self):
        c = cog()  # 8 px and 4 px across 3°: 41.6 km and 83.3 km pixels
        self.assertEqual(choose_level(c, max_pixel_m=50_000), 0)
        self.assertEqual(choose_level(c, max_pixel_m=100_000), 1)
        with self.assertRaises(ValueError):
            choose_level(c, max_pixel_m=10_000)

    def test_present_and_absent_squares(self):
        rows, legend, counts = sample_window((30.0, 39.0, 36.0, 42.0), 0.75, {"N39E030": cog(), "N39E033": None},
                                             max_pixel_m=50_000)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0], CHAR[10] * 4 + NO_DATA * 4)
        self.assertEqual(rows[3], CHAR[40] * 4 + NO_DATA * 4)
        self.assertEqual(legend[NO_DATA], 0)
        self.assertEqual(legend[CHAR[40]], 40)
        self.assertEqual(counts[0], 16)

    def test_values_outside_the_legend_become_no_data_and_are_counted(self):
        blob = make_tiff([([[7] * 8 for _ in range(8)], 4)])
        c = Cog(lambda s, n: blob[s : s + n])
        rows, _, counts = sample_window((30.0, 39.0, 33.0, 42.0), 1.5, {"N39E030": c}, max_pixel_m=50_000)
        self.assertEqual(set("".join(rows)), {NO_DATA})
        self.assertEqual(counts["unknown"], 4)


if __name__ == "__main__":
    unittest.main()
