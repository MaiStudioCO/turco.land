"""UAB port statistics (Ulaştırma ve Altyapı Bakanlığı, Denizcilik İstatistikleri): cargo handled per harbour-master
area (liman başkanlığı), tonnes, full year. The areas are jurisdictions, not single port facilities."""

from __future__ import annotations

import html
import re

from ..core import xls
from ..core.source import Source, SourceInfo

YEAR = 2025
PAGE = f"https://denizcilikistatistikleri.uab.gov.tr/istatistikler/yuk-istatistikleri-{YEAR}/"
FILE = f"uab_liman_{YEAR}.xls"
SHEET = "Liman Bşk."


def find_full_year_link(page: str, year: int) -> str:
    for href, title in re.findall(r'<a[^>]+href="([^"]+)"[^>]*title="([^"]+)"', page):
        t = html.unescape(title)
        if "Liman Başkanlıkları Bazında Yük Elleçleme" in t and f"Ocak-Aralık / {year}" in t:
            return "https://denizcilikistatistikleri.uab.gov.tr" + html.unescape(href)
    raise ValueError(f"uab_limanlar: no 'Ocak-Aralık / {year}' file on {PAGE}")


def parse_ports(rows: list[dict]) -> list[dict]:
    """Rows of the 'Liman Bşk.' sheet → ports; columns N-P international, Q cabotage, R transit, S total."""
    out, total = [], None
    for r in rows:
        name = r.get(1)
        if not isinstance(name, str) or not isinstance(r.get(19), float):
            continue
        name = name.strip()
        if name.startswith("Toplam"):
            total = round(r[19])
            break
        out.append({"name": name, "tons": round(r[19]), "international": round(r.get(16, 0.0)),
                    "cabotage": round(r.get(17, 0.0)), "transit": round(r.get(18, 0.0))})
    if total is None:
        raise ValueError("uab_limanlar: no 'Toplam / Total' row")
    if abs(sum(p["tons"] for p in out) - total) > len(out):
        raise ValueError(f"uab_limanlar: ports sum to {sum(p['tons'] for p in out):,}, Toplam row says {total:,}")
    return out


class UabLimanlar(Source):
    info = SourceInfo(
        id="uab_limanlar",
        title=f"Liman başkanlıkları bazında yük elleçleme {YEAR}",
        publisher="Ulaştırma ve Altyapı Bakanlığı (UAB), Denizcilik İstatistikleri",
        homepage=PAGE,
        license="Kamu verisi; kaynak gösterilerek kullanılır",
        description="Liman başkanlıklarının yetki alanlarında elleçlenen yük (ton): yurt dışı, kabotaj ve transit. "
        "Bir liman başkanlığı tek bir liman değil, bir kıyı bölgesidir.",
        used_for=["Limanlar", "Ulaşım"],
    )

    def fetch(self, force=False):
        if self.offline and (self.raw_dir / FILE).exists():
            return
        page = self.download(PAGE, "page.html", force=True).read_text(encoding="utf-8", errors="replace")
        self.download(find_full_year_link(page, YEAR), FILE, force=force, expect_binary=True)

    def process(self):
        ports = parse_ports(xls.rows(self.raw_dir / FILE, SHEET))
        print(f"    {len(ports)} harbour-master areas, {sum(p['tons'] for p in ports):,} t")
        return {"vintage": f"UAB {YEAR} Ocak-Aralık", "_files": [FILE], "year": YEAR, "ports": ports}
