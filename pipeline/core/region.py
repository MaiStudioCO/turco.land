"""The map region: one place for the projection and grid parameters of the Türkiye map.

The Albers equal-area conic has standard parallels at 37° and 41° N (they bracket the country's 36–42° N) and is
centred on 39° N, 35° E (central Anatolia). BBOX is the window of the map content (lon_min, lat_min, lon_max,
lat_max); the world builder fits the projection to the provinces and BBOX together and adds MARGIN_KM on every side.
"""

ALBERS = {"lat1": 37.0, "lat2": 41.0, "lat0": 39.0, "lon0": 35.0}
BBOX = (25.5, 34.4, 45.0, 42.5)  # south edge at 34.4 N: all of Cyprus, which is never cut
HEX_RADIUS_KM = 8.0  # ≈ 166 km² per hex
MARGIN_KM = 80.0
# The data window (lon_min, lat_min, lon_max, lat_max): BBOX plus about a degree, so the margin, the Black Sea
# coast of Georgia, the Aegean islands and northern Syria/Iraq are covered by every gridded source.
WINDOW = (24.0, 33.4, 46.5, 43.5)
