"""The 81-province table and Turkish-aware name matching."""

import unittest

from pipeline.core.provinces import PROVINCES, plate_for, tr_key


class ProvincesTest(unittest.TestCase):
    def test_81_provinces_with_every_plate_once(self):
        self.assertEqual(len(PROVINCES), 81)
        self.assertEqual([p for p, _ in PROVINCES], [f"{k:02d}" for k in range(1, 82)])

    def test_known_entries(self):
        table = dict(PROVINCES)
        self.assertEqual(table["01"], "Adana")
        self.assertEqual(table["06"], "Ankara")
        self.assertEqual(table["34"], "İstanbul")
        self.assertEqual(table["63"], "Şanlıurfa")
        self.assertEqual(table["81"], "Düzce")

    def test_names_fold_uniquely(self):
        self.assertEqual(len({tr_key(n) for _, n in PROVINCES}), 81)

    def test_tr_key_turkish_case(self):
        self.assertEqual(tr_key("İSTANBUL"), "istanbul")
        self.assertEqual(tr_key("İstanbul"), "istanbul")
        self.assertEqual(tr_key("Istanbul"), "istanbul")
        self.assertEqual(tr_key("ISPARTA"), tr_key("Isparta"))
        self.assertEqual(tr_key("IĞDIR"), tr_key("Iğdır"))
        self.assertEqual(tr_key("AFYONKARAHİSAR"), tr_key("Afyonkarahisar"))

    def test_tr_key_strips_combining_dot_and_punctuation(self):
        self.assertEqual(tr_key("Afyonkarahi̇sar"), "afyonkarahisar")
        self.assertEqual(tr_key("Gazi̇ Osmanpaşa"), tr_key("Gaziosmanpaşa"))
        self.assertEqual(tr_key("K.Maraş"), "kmaras")

    def test_plate_for_alternates(self):
        self.assertEqual(plate_for("AFYON"), "03")
        self.assertEqual(plate_for("Kahramanmaraş"), "46")
        self.assertEqual(plate_for("K.Maraş"), "46")
        self.assertEqual(plate_for("Içel"), "33")
        self.assertEqual(plate_for("Mersi̇n"), "33")
        self.assertEqual(plate_for("Şanliurfa"), "63")
        self.assertEqual(plate_for("Hakkâri"), "30")

    def test_plate_for_unknown_names_the_input(self):
        with self.assertRaises(KeyError) as cm:
            plate_for("Atlantis")
        self.assertIn("Atlantis", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
