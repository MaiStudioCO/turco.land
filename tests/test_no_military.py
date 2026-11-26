"""No military layer, advisor, art or data contract."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORDS = re.compile(r"\b(military|encampment|forts?|installations?|garrison|fortress)\b", re.I)


def files():
    yield from (p for p in (ROOT / "web" / "js").rglob("*.js"))
    yield from (p for p in (ROOT / "pipeline").rglob("*.py"))
    yield ROOT / "docs" / "DATA_CONTRACTS.md"
    yield ROOT / "web" / "dev" / "gallery.js"  # dev page, shipped in the source zip


class NoMilitaryTest(unittest.TestCase):
    def test_no_military_left(self):
        bad = []
        for p in files():
            for k, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
                if WORDS.search(line):
                    bad.append(f"{p.relative_to(ROOT)}:{k}: {line.strip()[:100]}")
        self.assertEqual(bad, [], f"{len(bad)} lines:\n" + "\n".join(bad[:60]))

    def test_military_view_and_data_gone(self):
        self.assertFalse((ROOT / "web" / "js" / "ext" / "advisors" / "views" / "military.js").exists())
        self.assertFalse((ROOT / "web" / "data" / "military.json").exists())


if __name__ == "__main__":
    unittest.main()
