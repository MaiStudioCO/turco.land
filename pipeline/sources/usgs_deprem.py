"""Earthquake history: USGS FDSN event catalogue (non-government source for Türkiye), M ≥ 4 since 1900 in the map
window. Only time, position, depth and magnitude are kept: USGS `place` strings (which name foreign places) are
dropped; the map derives the province itself."""

from __future__ import annotations

import csv
import io

from ..core import region
from ..core.source import Source, SourceInfo

X0, Y0, X1, Y1 = region.WINDOW
URL = ("https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime=1900-01-01&minmagnitude=4"
       f"&minlatitude={Y0}&maxlatitude={Y1}&minlongitude={X0}&maxlongitude={X1}&orderby=time-asc")
FILE = "usgs_m4_1900.csv"
LIMIT = 20_000


def parse_usgs(text: str) -> list[dict]:
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("type") not in (None, "", "earthquake") or not r.get("mag"):
            continue
        rows.append({"time": r["time"], "lat": float(r["latitude"]), "lon": float(r["longitude"]),
                     "depth": float(r["depth"]) if r.get("depth") else None, "mag": float(r["mag"]),
                     "magType": r.get("magType") or None, "id": r["id"]})
    return rows


class UsgsDeprem(Source):
    info = SourceInfo(
        id="usgs_deprem",
        title="USGS deprem kataloğu (M ≥ 4, 1900'den bugüne)",
        publisher="ABD Jeoloji Araştırmaları Kurumu (USGS), FDSN olay servisi",
        homepage="https://earthquake.usgs.gov/fdsnws/event/1/",
        license="Kamu malı (ABD hükümeti eseri)",
        description="Türkiye ve çevresindeki 4 ve üzeri büyüklükteki depremler. ABD Jeoloji Araştırmaları Kurumu verisidir, Türkiye kamu kurumu verisi değildir: AFAD'ın "
        "açık servisi yalnızca son günleri verir, geçmiş için USGS kullanılır. Büyüklük türleri karışıktır (Mw, mb, Ms).",
        used_for=["Deprem katmanı", "Deprem merceği"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        rows = parse_usgs((self.raw_dir / FILE).read_text(encoding="utf-8"))
        if len(rows) >= LIMIT:
            raise ValueError(f"usgs_deprem: {len(rows)} rows reaches the service limit of {LIMIT}; split the query")
        print(f"    {len(rows)} events, {rows[0]['time'][:4]}–{rows[-1]['time'][:4]}" if rows else "    no events")
        return {"vintage": f"USGS FDSN, {rows[-1]['time'][:10]} tarihine kadar" if rows else "USGS FDSN",
                "_files": [FILE], "events": rows}
