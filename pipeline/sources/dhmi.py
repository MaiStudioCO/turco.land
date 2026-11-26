"""DHMİ airport statistics (Devlet Hava Meydanları İşletmesi): passengers, cargo and movements per airport.

The statistics page lists the current year; other years come back after an ASP.NET postback of the year selector.
Each year has cumulative monthly files; the full year is the last one ("… ARALIK SONU"), checked on the YOLCU sheet.
"""

from __future__ import annotations

import html
import re
import urllib.parse

from ..core import xlsx
from ..core.places_tr import airport_key
from ..core.provinces import tr_key
from ..core.source import Source, SourceInfo

PAGE = "https://www.dhmi.gov.tr/Sayfalar/Istatistikler.aspx"
YEAR = 2025
FILE = f"dhmi_{YEAR}_tumu.xlsx"
FOOTERS = ("DHMİ TOPLAMI", "TÜRKİYE GENELİ", "DHMİ DİREKT", "DİĞER DİREKT", "OVERFLIGHT", "(*)")


def find_full_year(page: str) -> str:
    links = re.findall(r'href="(https://www\.dhmi\.gov\.tr/Lists/Istatislikler/Attachments/(\d+)/[^"]+\.xlsx)"', page)
    if not links:
        raise ValueError("dhmi: no 'Tümünü İndir' workbook on the page")
    url = html.unescape(max(links, key=lambda t: int(t[1]))[0])
    return urllib.parse.quote(urllib.parse.unquote(url), safe=":/?&=")


def _num(v):
    return None if v is None or v == "" else (round(v, 3) if isinstance(v, float) and not v.is_integer() else int(v))


def _table(rows: list[dict], col: int) -> dict[str, tuple]:
    """tr_key(airport name) → (raw name, row): sheets spell some names differently ('Şanlıurfa Gap' / 'GAP')."""
    out = {}
    for r in rows[3:]:
        name = r.get(1)
        if not isinstance(name, str) or not name.strip() or name.strip().startswith(FOOTERS) or name.strip().startswith("("):
            continue
        out[tr_key(airport_key(name))] = (name, r)
    return out


def parse_dhmi(sheets: dict[str, list[dict]], year: int) -> dict:
    yolcu = sheets["YOLCU"]
    if f"{year} ARALIK SONU" not in str(yolcu[1].get(5, "")):
        raise ValueError(f"dhmi: not the full-year file (YOLCU E2 = {yolcu[1].get(5)!r}, want '{year} ARALIK SONU')")
    national = next((r.get(7) for r in yolcu if str(r.get(1, "")).strip() == "TÜRKİYE GENELİ"), None)
    pax, cargo, freight, moves = (_table(sheets[s], 0) for s in ("YOLCU", "KARGO", "YÜK", "TÜM UÇAK"))
    for title, t in (("KARGO", cargo), ("YÜK", freight), ("TÜM UÇAK", moves)):
        extra = [raw for k, (raw, _) in t.items() if k not in pax and raw.strip() not in ("DHMİ TOPLAMI", "TÜRKİYE GENELİ")]
        if extra:
            raise ValueError(f"dhmi: {title} lists airports YOLCU does not (spelling drift?): {extra}")
    airports = []
    for key, (raw, r) in pax.items():
        airports.append({
            "name": airport_key(raw), "private": "(*)" in raw,
            "passengers": _num(r.get(7)), "passengers_prev": _num(r.get(4)),
            "domestic": _num(r.get(5)), "international": _num(r.get(6)),
            "cargo_t": _num(cargo.get(key, (None, {}))[1].get(7)),
            "freight_t": _num(freight.get(key, (None, {}))[1].get(7)),
            "movements": _num(moves.get(key, (None, {}))[1].get(7)),
        })
    return {"year": year, "airports": airports, "national_passengers": _num(national)}


class Dhmi(Source):
    info = SourceInfo(
        id="dhmi",
        title=f"Havalimanı istatistikleri {YEAR}",
        publisher="Devlet Hava Meydanları İşletmesi (DHMİ)",
        homepage=PAGE,
        license="Kamu verisi; kaynak gösterilerek kullanılır",
        description="Havalimanlarına göre yolcu (gelen-giden), kargo, yük (bagaj+kargo+posta) ve uçak trafiği, yıl sonu "
        "toplamları. (*) işaretli havalimanları özel işletmecilidir.",
        used_for=["Havalimanları", "Ulaşım"],
    )

    def fetch(self, force=False):
        if self.offline and (self.raw_dir / FILE).exists():
            return
        page = self.download(PAGE, "page.html", force=True).read_text(encoding="utf-8", errors="replace")
        form = {html.unescape(n): html.unescape(v) for n, v in
                re.findall(r'<input[^>]+type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', page)}
        sel = html.unescape(re.search(r'<select name="([^"]+)" id="ddlyil"', page).group(1))
        form.update({"__EVENTTARGET": sel, "__EVENTARGUMENT": "", sel: str(YEAR)})
        year_page = self.download_post(PAGE, f"page_{YEAR}.html", form, force=True).read_text(encoding="utf-8", errors="replace")
        self.download(find_full_year(year_page), FILE, force=force, expect_binary=True)

    def process(self):
        path = self.raw_dir / FILE
        sheets = {s.strip(): xlsx.rows(path, s) for s in xlsx.sheets(path)}
        out = parse_dhmi(sheets, YEAR)
        print(f"    {len(out['airports'])} airports, {YEAR} passengers {out['national_passengers']:,}")
        return {"vintage": f"DHMİ {YEAR} yıl sonu", "_files": [FILE], **out}
