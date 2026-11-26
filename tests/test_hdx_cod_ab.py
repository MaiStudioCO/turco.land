"""HDX COD-AB boundaries and TKGM names, processed from tiny fixtures."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from pipeline.core import store
from pipeline.sources.hdx_cod_ab import FILE, HdxCodAb
from pipeline.sources.tkgm_idari import TkgmIdari

SQUARE = [[[30.0, 38.0], [30.1, 38.0], [30.1, 38.1], [30.0, 38.1], [30.0, 38.0]]]


def feature(props, coords=SQUARE, kind="Polygon"):
    return {"type": "Feature", "properties": props, "geometry": {"type": kind, "coordinates": coords}}


def adm1(pcode, name, name1):
    return feature({"adm1_pcode": pcode, "adm1_name": name, "adm1_name1": name1})


def adm2(pcode, name1, p1):
    return feature({"adm2_pcode": pcode, "adm2_name": name1, "adm2_name1": name1, "adm1_pcode": p1})


def write_zip(path: Path, a1: list, a2: list):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("tur_admin1.geojson", json.dumps({"type": "FeatureCollection", "features": a1}))
        z.writestr("tur_admin2.geojson", json.dumps({"type": "FeatureCollection", "features": a2}))


class HdxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raw = Path(self.tmp.name)
        (self.raw / "hdx_cod_ab").mkdir()
        self.patch = mock.patch("pipeline.core.source.RAW", self.raw)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def process(self, a1, a2):
        write_zip(self.raw / "hdx_cod_ab" / FILE, a1, a2)
        return HdxCodAb(strict=False).process()

    def test_provinces_get_plates_from_names_and_official_names(self):
        out = self.process(
            [adm1("TUR063", "Sanliurfa", "Şanli̇urfa"), adm1("TUR006", "Ankara", "Ankara")],
            [adm2("TUR006001", "Akyurt", "TUR006"), adm2("TUR063002", "Hali̇li̇ye", "TUR063")],
        )
        self.assertEqual([(p["pcode"], p["plate"], p["name"]) for p in out["provinces"]],
                         [("TUR006", "06", "Ankara"), ("TUR063", "63", "Şanlıurfa")])
        self.assertEqual([(d["pcode"], d["plate"]) for d in out["districts"]], [("TUR006001", "06"), ("TUR063002", "63")])

    def test_district_names_lose_the_combining_dot(self):
        out = self.process([adm1("TUR006", "Ankara", "Ankara")], [adm2("TUR006009", "Çanki̇ri̇", "TUR006")])
        self.assertNotIn("̇", out["districts"][0]["name"])

    def test_rings_are_lon_lat_and_multipolygons_flatten(self):
        multi = [SQUARE, [[[31.0, 39.0], [31.1, 39.0], [31.1, 39.1], [31.0, 39.0]]]]
        out = self.process([feature({"adm1_pcode": "TUR006", "adm1_name": "Ankara", "adm1_name1": "Ankara"}, multi, "MultiPolygon")], [])
        self.assertEqual(len(out["provinces"][0]["rings"]), 2)
        lon, lat = out["provinces"][0]["rings"][0][0]
        self.assertTrue(25 < lon < 45 and 35 < lat < 43)

    def test_turkish_names_survive_a_json_roundtrip(self):
        out = self.process([adm1("TUR063", "Sanliurfa", "Şanliurfa")], [])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(store, "INTERIM", Path(d)):
            store.save_interim("x", out)
            self.assertEqual(store.load_interim("x")["provinces"][0]["name"], "Şanlıurfa")


class TkgmTest(unittest.TestCase):
    def test_process_pairs_districts_with_their_province(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("pipeline.core.source.RAW", Path(d)):
            raw = Path(d) / "tkgm_idari"
            raw.mkdir()
            (raw / "il.json").write_text(json.dumps({"features": [feature({"text": "Adana", "id": 23})]}))
            (raw / "ilce_23.json").write_text(json.dumps({"features": [feature({"text": "Aladağ", "id": 104}),
                                                                        feature({"text": "Çukurova", "id": 6113})]}))
            out = TkgmIdari().process()
        self.assertEqual(out["districts"], [{"plate": "01", "name": "Aladağ"}, {"plate": "01", "name": "Çukurova"}])
        self.assertEqual(out["provinces"], [{"plate": "01", "name": "Adana", "tkgm_id": 23}])

    def test_process_rejects_a_province_without_districts(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("pipeline.core.source.RAW", Path(d)):
            raw = Path(d) / "tkgm_idari"
            raw.mkdir()
            (raw / "il.json").write_text(json.dumps({"features": [feature({"text": "Adana", "id": 23})]}))
            (raw / "ilce_23.json").write_text(json.dumps({"features": []}))
            with self.assertRaisesRegex(RuntimeError, "Adana"):
                TkgmIdari().process()


if __name__ == "__main__":
    unittest.main()
