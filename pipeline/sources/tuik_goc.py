"""Inter-province migration (TÜİK Nüfus İstatistikleri Portalı, illerarası göç): people moving between each pair of
provinces in the latest year. The portal's table endpoint returns every year, newest first, with no year filter: the
first 81 × 80 rows are the latest year, checked row by row."""

from __future__ import annotations

import json

from ..core.source import Source, SourceInfo

URL = "https://nip.tuik.gov.tr/Home/IlYilIcGocIllerArasiForTable"
ROWS = 81 * 80
FILE = "iller_arasi_goc.json"


def parse_flows(rows: list[dict]) -> dict:
    years = {r["Yil"] for r in rows}
    if len(years) != 1:
        raise ValueError(f"tuik_goc: expected one year, the page holds {sorted(years)}")
    flows = [{"to": f"{int(r['AlanIlKodu']):02d}", "from": f"{int(r['VerenIlKodu']):02d}", "people": int(r["AldigiGoc"])}
             for r in rows if r["AlanIlKodu"] != r["VerenIlKodu"]]
    seen: set[tuple[str, str]] = set()
    for f in flows:  # one row per (to, from): a repeat means the page was paged or joined wrongly
        key = (f["to"], f["from"])
        if key in seen:
            raise ValueError(f"tuik_goc: more than one row for {f['from']} → {f['to']}")
        seen.add(key)
    return {"year": years.pop(), "flows": flows}


class TuikGoc(Source):
    info = SourceInfo(
        id="tuik_goc",
        title="İller arası göç",
        publisher="Türkiye İstatistik Kurumu (TÜİK), Nüfus İstatistikleri Portalı",
        homepage="https://nip.tuik.gov.tr/",
        license="TÜİK verileri kaynak gösterilerek kullanılabilir",
        description="Her il çifti için bir yılda bir ilden ötekine taşınan kişi sayısı (ADNKS adres değişikliklerinden).",
        used_for=["Göç akışları"],
    )

    def fetch(self, force=False):
        self.download_post(URL, FILE, {"draw": "1", "start": "0", "length": str(ROWS), "search[value]": "",
                                       "alanIlAdi": "Hepsi", "verenIlAdi": "Hepsi"}, force=force)

    def process(self):
        rows = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))["data"]
        out = parse_flows(rows)
        print(f"    {len(out['flows'])} province pairs, {out['year']}, {sum(f['people'] for f in out['flows']):,} people")
        return {"vintage": f"TÜİK iller arası göç {out['year']}", "_files": [FILE], **out}
