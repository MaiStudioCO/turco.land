"""SGK İstatistik Yıllığı (Sosyal Güvenlik Kurumu): insured workers by province and economic activity.

The yearbook page links one zip per year; Bölüm 1 (Sigortalı ve İş Yeri İstatistikleri) holds:

* TABLO-1.11: work places and compulsory insured persons under 4/1-a by NACE Rev. 2.1 division (rows, two-digit
  codes) and province (column pairs: İş yeri, Sigortalı), plus the Ek-9 household-service row and the total. Only
  4/1-a has an activity breakdown: self-employed (4/1-b, incl. most farmers) and civil servants (4/1-c) do not.
* TABLO-1.7: active insured by province and scheme (4/1-a, 4/1-b with its agricultural part, 4/1-c), used only to say
  how much the activity breakdown leaves out.

Counts are by the workplace's province. The yearbook does not state whether they are December or yearly averages.
"""

from __future__ import annotations

import html
import re
import tempfile
import zipfile
from pathlib import Path

from ..core import xlsx
from ..core.provinces import plate_for
from ..core.source import Source, SourceInfo

PAGE = "https://www.sgk.gov.tr/istatistik/yillik/fcd5e59b-6af9-4d90-a451-ee7500eb1cb4"
YEAR = 2025
ZIP = f"sgk_yillik_{YEAR}.zip"


def find_zip_link(page_html: str, year: int) -> str:
    for href, text in re.findall(r'<a[^>]+href="(/download/downloadfile\?[^"]+)"[^>]*>(.*?)</a>', page_html, re.S):
        if f"{year} yılı istatistik bilgisi" in html.unescape(re.sub(r"<[^>]+>", "", text)):
            return "https://www.sgk.gov.tr" + html.unescape(href)
    raise ValueError(f"sgk_yillik: no link for the {year} yearbook on {PAGE}")


def _int(v) -> int | None:
    return None if v is None or v == "" else int(round(float(v)))


def _text(row: dict, col: int) -> str:
    v = row.get(col)
    if isinstance(v, float) and v.is_integer():
        return f"{int(v):02d}"  # codes stored as numbers ('10' → 10.0)
    return v.strip() if isinstance(v, str) else ""


class SgkYillik(Source):
    info = SourceInfo(
        id="sgk_yillik",
        title=f"SGK İstatistik Yıllığı {YEAR}: sigortalılar ve iş yerleri",
        publisher="Sosyal Güvenlik Kurumu (SGK)",
        homepage=PAGE,
        license="Kamu verisi; kaynak gösterilerek kullanılır",
        description="4/1-a kapsamındaki zorunlu sigortalıların iş yerinin bulunduğu ile ve faaliyet grubuna (NACE Rev. 2.1) "
        "göre dağılımı. Kendi hesabına çalışanlar (4/1-b, çiftçilerin çoğu dâhil) ve memurlar (4/1-c) faaliyete göre "
        "yayımlanmadığı için sayılmaz.",
        used_for=["Gıda, Üretim, Bilim ve Kültür verimleri", "Sektörlere göre çalışanlar", "Şehir halkı: işler"],
    )

    def fetch(self, force=False):
        if self.offline and (self.raw_dir / ZIP).exists():
            return
        page = self.download(PAGE, "yillik.html", force=True).read_text(encoding="utf-8", errors="replace")
        self.download(find_zip_link(page, YEAR), ZIP, force=force, expect_binary=True)

    def _book(self, tmpdir: Path) -> Path:
        with zipfile.ZipFile(self.raw_dir / ZIP) as z:
            members = [i for i in z.infolist() if "BÖLÜM 1 " in i.filename or "BÖLÜM 1 " in i.filename]
            if not members:  # old zips without the UTF-8 flag: names decoded as cp437
                members = [i for i in z.infolist()
                           if "BÖLÜM 1 " in i.filename.encode("cp437", "replace").decode("utf-8", "replace")]
            if not members:
                raise ValueError(f"sgk_yillik: no 'BÖLÜM 1' workbook in {ZIP}")
            path = tmpdir / "bolum1.xlsx"
            path.write_bytes(z.read(members[0]))
            return path

    def process(self):
        with tempfile.TemporaryDirectory() as d:
            book = self._book(Path(d))
            t111 = xlsx.rows(book, "TABLO-1.11")
            t17 = xlsx.rows(book, "TABLO-1.7")
        out = self._t111(t111)
        out["other_schemes"] = self._t17(t17)
        out["vintage"] = f"SGK İstatistik Yıllığı {YEAR}"
        out["_files"] = [ZIP]
        print(f"    {len(out['provinces'])} provinces, {len(out['divisions'])} divisions; "
              f"4/1-a total {sum(out['totals'].values()):,}")
        return out

    @staticmethod
    def _t111(rows: list[dict]) -> dict:
        head = next(i for i, r in enumerate(rows) if _text(r, 1).startswith("Faaliyet kodu"))
        cols = {}
        for col, name in rows[head].items():
            if col >= 3 and col % 2 == 1 and isinstance(name, str) and not name.strip().startswith("Genel"):
                cols[col] = plate_for(name.strip())  # KeyError names a header that is not a province
        if len(cols) != len(set(cols.values())):
            raise ValueError("sgk_yillik: a province appears twice in TABLO-1.11")
        divisions: dict[str, str] = {}
        provinces: dict[str, dict] = {p: {} for p in cols.values()}
        totals: dict[str, int | None] = {}
        for r in rows[head + 1:]:
            code, label = _text(r, 1), _text(r, 2)
            if re.fullmatch(r"\d\d", code):
                key = code
                divisions[key] = label
            elif code.startswith("Ek-9") or label.startswith("Ek-9"):
                key = "EK9"
                divisions[key] = (code or label).split("  ")[0].strip()
            elif code.startswith("Toplam") or label.startswith("Toplam"):
                totals = {p: _int(r.get(c + 1)) for c, p in cols.items()}
                break
            else:
                continue
            for c, p in cols.items():
                provinces[p][key] = _int(r.get(c + 1))
        for c, p in cols.items():
            parts = [v for v in provinces[p].values() if v is not None]
            if totals.get(p) is not None and sum(parts) != totals[p]:
                raise ValueError(f"sgk_yillik: {rows[head][c].strip()} divisions sum to {sum(parts)}, "
                                 f"the table's total is {totals[p]}")
        national = {k: sum(provinces[p].get(k) or 0 for p in provinces) for k in divisions}
        return {"year": YEAR, "divisions": divisions, "provinces": provinces, "national": national, "totals": totals}

    @staticmethod
    def _t17(rows: list[dict]) -> dict:
        head = next(i for i, r in enumerate(rows) if _text(r, 1).startswith("İl kodu"))
        h = rows[head]
        found = {k: next((c for c, v in h.items() if isinstance(v, str) and v.strip().startswith(t)), None)
                 for k, t in (("4a", "4/1-a"), ("4b", "4/1-b"), ("4c", "4/1-c"))}
        tarim = next((c for r in rows[head + 1:head + 3] for c, v in r.items()
                      if isinstance(v, str) and v.startswith("Tarım zorunlu")), None)
        if None in found.values() or tarim is None:
            raise ValueError(f"sgk_yillik: TABLO-1.7 header changed ({found}, tarım {tarim})")
        out = {}
        for r in rows[head + 1:]:
            code = _text(r, 1)
            if not re.fullmatch(r"\d\d", code):
                continue
            plate = plate_for(_text(r, 2))
            out[plate] = {"4a": _int(r.get(found["4a"])), "4b": _int(r.get(found["4b"])),
                          "4b_tarim": _int(r.get(tarim)), "4c": _int(r.get(found["4c"]))}
        return out
