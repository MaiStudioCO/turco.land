"""Parsers of the hand-downloaded TÜİK tables, on tiny fixtures in their real column layout."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.core import fetch, manual
from pipeline.core.manual import ManualDataMissing
from pipeline.sources import tuik_manual as tm

T22 = ["REF_AREA", "Coğrafi Kapsam (TR)", "FREQ", "Gözlem Sıklığı (A)", "INDICATOR", "İstatistiksel Gösterge (NG_ADNKS)",
       "YERLESIM_YERI_TUR", "Yerleşim Yeri türü (_T)", "IKAMET_YERI", "İkamet edilen yer (_T)", "Zaman (TIME_PERIOD)",
       "Gözlem Değeri"]
T16 = ["REF_AREA", "Coğrafi Kapsam", "FREQ", "Gözlem Sıklığı", "INDICATOR", "İstatistiksel Gösterge", "IKAMET_YERI",
       "İkamet edilen yer", "SEX", "Cinsiyet", "YAS_GRUBU", "Yaş Grubu", "ADNKS_GOSTERGE", "ADNKS Gösterge",
       "Zaman (TIME_PERIOD)", "Gözlem Değeri"]
T09 = ["REF_AREA", "Coğrafi Kapsam", "FREQ", "Gözlem Sıklığı", "INDICATOR", "İstatistiksel Gösterge", "NUFUS_KAYIT_IL",
       "Nüfus kütüğüne kayıtlı olunan il", "IKAMET_YERI", "İkamet edilen yer", "ADNKS_GOSTERGE", "ADNKS Gösterge",
       "Zaman (TIME_PERIOD)", "Gözlem Değeri"]
EGT = ["REF_AREA", "Coğrafi Kapsam", "FREQ", "Gözlem Sıklığı", "EGITIM_SEVIYESI", "Eğitim Seviyesi (_T)", "CINSIYET",
       "Cinsiyet (DESC)", "INDICATOR", "İstatistiksel Gösterge", "DUZEY_SEVIYE", "Düzey Seviye", "YAS_GRUP", "Yaş Grubu",
       "Zaman (TIME_PERIOD)", "Gözlem Değeri"]
GSYH = ["REF_AREA", "Coğrafi Kapsam (TR)", "FREQ", "Gözlem Sıklığı (A)", "DUZEY_SEVIYE", "Düzey Seviye (0)",
        "KIRILIM_SEVIYE", "Ekonomik Faaliyet Kırılımı (A3)", "FAALIYET_KOD", "Faaliyet Kodu (A)", "UNIT_MEASURE",
        "Ölçü Birimi (TTRY)", "BAZ_YILI", "Baz Yılı (2009)", "Zaman (TIME_PERIOD)", "Gözlem Değeri"]


def t22(typ, code, label, year, v):
    return ["TR", "Türkiye", "A", "Yıllık", "NG_ADNKS", "ADNKS", typ, "-", code, label, year, v]


def t16(code, label, sex, age, year, v):
    return ["TR", "Türkiye", "A", "Yıllık", "NG_ADNKS", "ADNKS", code, label, sex, "-", age, "-", "NUFUS", "Nüfus", year, v]


def t09(reg, reg_label, res, res_label, year, v):
    return ["TR", "Türkiye", "A", "Yıllık", "NG_ADNKS", "ADNKS", reg, reg_label, res, res_label, "NUFUS", "Nüfus", year, v]


def egt(code, label, level, sex, age, year, v):
    return [code, label, "A", "Yıllık", level, "-", sex, "-", "E_BED", "-", "3", "İBBS-3", age, "-", year, v]


def gsyh(code, label, act, unit, year, v):
    return [code, label, "A", "Yıllık", "3", "İBBS-3", "A10", "A10", act, "-", unit, "-", "2009", "2009", year, v]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        for p in (mock.patch.object(manual, "MANUAL", root / "manual"), mock.patch.object(fetch, "RAW", root / "raw"),
                  mock.patch("pipeline.core.source.RAW", root / "raw"), mock.patch("builtins.print")):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)
        self.root = root

    def put(self, src, header, rows):
        d = self.root / "manual" / src.info.id
        d.mkdir(parents=True)
        name = next(iter(src.files))
        (d / "manual.json").write_text(json.dumps({"page": "x", "downloaded": "2026-11-26", "files": {name: "-"}}))
        text = "﻿" + "\n".join(";".join(r) for r in [header] + rows) + "\n"
        (d / name).write_bytes(text.encode("utf-8"))
        return src


class IlceTest(Base):
    def test_districts_attach_to_the_preceding_province(self):
        src = self.put(tm.TuikAdnksIlce(), T22, [
            t22("_T", "_T", "Toplam", "2025", "100"),
            t22("_T", "TR211", "Tekirdağ", "2025", "50"),
            t22("_T", "1596", "Tekirdağ Saray", "2025", "30"),
            t22("1", "1596", "Tekirdağ Saray", "2025", "20"),
            t22("2", "1596", "Tekirdağ Saray", "2025", "10"),
            t22("_T", "1596", "Tekirdağ Saray", "2024", "29"),
            t22("_T", "TRB21", "Van", "2025", "50"),
            t22("_T", "1597", "Saray", "2025", "40"),
        ])
        out = src.process()
        self.assertEqual(out["year"], 2025)
        d = {(x["plate"], x["label"]): x for x in out["districts"]}
        self.assertEqual(d[("59", "Tekirdağ Saray")]["total"], 30)
        self.assertEqual(d[("59", "Tekirdağ Saray")]["center"], 20)
        self.assertEqual(d[("59", "Tekirdağ Saray")]["rural"], 10)
        self.assertEqual(d[("59", "Tekirdağ Saray")]["total_prev"], 29)
        self.assertEqual(d[("65", "Saray")]["total"], 40)

    def test_a_district_before_any_province_raises(self):
        src = self.put(tm.TuikAdnksIlce(), T22, [t22("_T", "1596", "Saray", "2025", "30")])
        with self.assertRaises(ValueError):
            src.process()

    def test_missing_file(self):
        with self.assertRaises(ManualDataMissing):
            tm.TuikAdnksIlce().process()


class YasTest(Base):
    def test_population_series_and_latest_age_groups(self):
        src = self.put(tm.TuikAdnksYas(), T16, [
            t16("_T", "Toplam", "_T", "_T", "2024", "90"),
            t16("_T", "Toplam", "_T", "_T", "2025", "100"),
            t16("TR510", "Ankara", "_T", "_T", "2024", "40"),
            t16("TR510", "Ankara", "_T", "_T", "2025", ""),
            t16("TR510", "Ankara", "1", "Y0T4", "2025", "3"),
            t16("TR510", "Ankara", "_T", "Y0T4", "2025", "6"),
            t16("TR510", "Ankara", "_T", "Y0T4", "2024", "7"),
        ])
        out = src.process()
        self.assertEqual(out["years"], [2024, 2025])
        self.assertEqual(out["population"]["06"], {"2024": 40, "2025": None})
        self.assertEqual(out["national"], {"2024": 90, "2025": 100})
        self.assertEqual(out["age"]["06"]["T"]["Y0T4"], 6)
        self.assertEqual(out["age"]["06"]["M"]["Y0T4"], 3)


class KayitliTest(Base):
    def test_latest_year_matrix(self):
        src = self.put(tm.TuikKayitliIl(), T09, [
            t09("TR510", "Ankara", "TR510", "Ankara", "2024", "1"),
            t09("TR510", "Ankara", "TR510", "Ankara", "2025", "70"),
            t09("TRA21", "Kars", "TR510", "Ankara", "2025", "5"),
            t09("_T", "Toplam", "TR510", "Ankara", "2025", "100"),
        ])
        out = src.process()
        self.assertEqual(out["year"], 2025)
        self.assertEqual(out["residents"]["06"], {"06": 70, "36": 5})
        self.assertEqual(out["total"]["06"], 100)


class EgitimTest(Base):
    def test_adults_15_plus_both_sexes_latest_year(self):
        src = self.put(tm.TuikEgitim(), EGT, [
            egt("TR510", "Ankara", "516", "_T", "Y_GE15", "2025", "900"),
            egt("TR510", "Ankara", "516", "_T", "Y_GE6", "2025", "999"),
            egt("TR510", "Ankara", "516", "1", "Y_GE15", "2025", "400"),
            egt("TR510", "Ankara", "516", "_T", "Y_GE15", "2024", "800"),
            egt("TR", "Türkiye", "516", "_T", "Y_GE15", "2025", "9000"),
        ])
        out = src.process()
        self.assertEqual(out["provinces"]["06"], {"516": 900})
        self.assertEqual(out["national"], {"516": 9000})


class GsyhTest(Base):
    def test_thousand_tl_becomes_whole_tl(self):
        src = self.put(tm.TuikIlGsyh(), GSYH, [
            gsyh("TR510", "Ankara", "B1GQ", "TTRY", "2024", "2595165873,08113"),
            gsyh("TR510", "Ankara", "B1GQ", "TUSD", "2024", "79056,2"),
            gsyh("TR", "Türkiye", "B1GQ", "TTRY", "2024", "44587225440"),
        ])
        out = src.process()
        self.assertEqual(out["unit"], "TRY")
        self.assertEqual(out["provinces"]["06"]["2024"]["B1GQ"], 2595165873081)
        self.assertEqual(out["national"]["2024"]["B1GQ"], 44587225440000)


if __name__ == "__main__":
    unittest.main()
