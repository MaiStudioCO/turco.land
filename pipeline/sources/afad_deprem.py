"""Recent earthquakes: AFAD Deprem Dairesi event service (government). The open service returns only about the last
ten days, so it supplies the 'recent' list; history comes from USGS. Country and place names are dropped."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from ..core.source import Source, SourceInfo

FILE = "afad_recent.json"
DAYS = 10


def parse_afad(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        try:
            out.append({"time": r["date"], "lat": float(r["latitude"]), "lon": float(r["longitude"]),
                        "depth": float(r["depth"]) if r.get("depth") else None, "mag": float(r["magnitude"]),
                        "magType": r.get("type") or None, "id": f"afad-{r['eventID']}"})
        except (KeyError, TypeError, ValueError):
            continue
    return out


class AfadDeprem(Source):
    info = SourceInfo(
        id="afad_deprem",
        title="AFAD son depremler",
        publisher="Afet ve Acil Durum Yönetimi Başkanlığı (AFAD), Deprem Dairesi",
        homepage="https://deprem.afad.gov.tr/",
        license="Kamu verisi; kaynak gösterilerek kullanılır",
        description="AFAD'ın açık deprem servisinden son on günün 3 ve üzeri büyüklükteki depremleri.",
        used_for=["Deprem katmanı: son depremler"],
    )

    def fetch(self, force=False):
        if self.offline and (self.raw_dir / FILE).exists():
            return
        end = datetime.now(timezone(timedelta(hours=3))).replace(microsecond=0, tzinfo=None)
        start = end - timedelta(days=DAYS)
        url = (f"https://deprem.afad.gov.tr/apiv2/event/filter?start={start.isoformat()}&end={end.isoformat()}"
               "&minmag=3&format=json&orderby=timedesc")
        self.download(url, FILE, force=True)

    def process(self):
        rows = parse_afad(json.loads((self.raw_dir / FILE).read_text(encoding="utf-8")))
        print(f"    {len(rows)} recent events")
        return {"vintage": f"AFAD, son {DAYS} gün", "_files": [FILE], "events": rows}
