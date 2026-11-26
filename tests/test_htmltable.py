"""htmltable: the first <table> of an HTML fragment as rows of cell text."""

import unittest

from pipeline.core.htmltable import parse


class HtmlTableTest(unittest.TestCase):
    def test_header_and_body_with_entities(self):
        html = ('<div><table id="t"><thead><tr><th>Yıl</th><th> Düzey </th></tr></thead>'
                "<tbody><tr><td>2025</td><td>&#x130;ZM&#x130;R</td></tr></tbody></table><table><tr><td>x</td></tr></table></div>")
        self.assertEqual(parse(html), [["Yıl", "Düzey"], ["2025", "İZMİR"]])

    def test_no_table(self):
        self.assertEqual(parse("<p>none</p>"), [])


if __name__ == "__main__":
    unittest.main()
