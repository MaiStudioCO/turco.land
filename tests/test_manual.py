"""Manual sources: files downloaded by hand in a browser, recorded with the same provenance as scripted ones."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline.core import fetch, manual
from pipeline.core.manual import ManualDataMissing, ManualSource
from pipeline.core.source import SourceInfo

PAGE = "https://veriportali.tuik.gov.tr/tr/press/53899"


class Demo(ManualSource):
    info = SourceInfo(id="demo_manual", title="Demo", publisher="TÜİK", homepage=PAGE, license="-", description="-")
    files = {"ilce_nufus.xls": "ADNKS 2025 ilçe nüfusları"}


class ManualSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.manual_dir, self.raw = root / "manual", root / "raw"
        for p in (mock.patch.object(manual, "MANUAL", self.manual_dir), mock.patch.object(fetch, "RAW", self.raw),
                  mock.patch("pipeline.core.source.RAW", self.raw), mock.patch("builtins.print")):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def put(self, with_file=True):
        d = self.manual_dir / "demo_manual"
        d.mkdir(parents=True)
        (d / "manual.json").write_text(json.dumps({"page": PAGE, "downloaded": "2026-11-26",
                                                   "files": {"ilce_nufus.xls": "ADNKS 2025 ilçe nüfusları"}}))
        if with_file:
            (d / "ilce_nufus.xls").write_bytes(b"\xd0\xcf\x11\xe0 fake xls")

    def test_fetch_records_the_page_and_checksum(self):
        self.put()
        Demo().fetch()
        entry = fetch.read_manifest("demo_manual")["ilce_nufus.xls"]
        self.assertEqual(entry["url"], PAGE)
        self.assertTrue(entry["manual"])
        self.assertEqual(entry["sha256"], hashlib.sha256(b"\xd0\xcf\x11\xe0 fake xls").hexdigest())
        self.assertEqual(entry["retrieved"], "2026-11-26")

    def test_path_points_into_the_manual_folder(self):
        self.put()
        self.assertEqual(Demo().path("ilce_nufus.xls"), self.manual_dir / "demo_manual" / "ilce_nufus.xls")

    def test_missing_file_names_the_page_and_the_expected_path(self):
        self.put(with_file=False)
        src = Demo()
        src.fetch()  # does not raise: `pipeline all` goes on with the other sources
        with self.assertRaises(ManualDataMissing) as cm:
            src.process()
        msg = str(cm.exception)
        self.assertIn(PAGE, msg)
        self.assertIn("data/manual/demo_manual/ilce_nufus.xls", msg)

    def test_missing_folder_uses_the_homepage(self):
        with self.assertRaises(ManualDataMissing) as cm:
            Demo().process()
        self.assertIn(PAGE, str(cm.exception))

    def test_default_process_lists_the_files(self):
        self.put()
        out = Demo().process()
        self.assertEqual(out["_files"], ["ilce_nufus.xls"])


if __name__ == "__main__":
    unittest.main()
