"""World Heritage sites in Türkiye: UNESCO's open data API (dataset whc001). Not a Turkish government source; the
Turkish names are added by build/wonders.py from a hand table."""

from __future__ import annotations

import json

from ..core.source import Source, SourceInfo

URL = ("https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/records?where=iso_codes%3D%22TR%22"
       "&order_by=date_inscribed&limit=100")
FILE = "whc001_tr.json"


def _obj(v):
    return json.loads(v) if isinstance(v, str) else v


def parse_whc(doc: dict) -> list[dict]:
    """API response → [{id, name_en, category, year, lon, lat, points}]; raises if a page was cut short."""
    results = doc.get("results") or []
    if doc.get("total_count") != len(results):
        raise ValueError(f"unesco_whc: {doc.get('total_count')} sites listed but {len(results)} returned")
    out = []
    for r in results:
        g = _obj(r["geo_point_2d"])
        comps = _obj(r.get("components_list")) or []
        out.append({"id": str(r["id_no"]), "name_en": r["name_en"], "category": r["category"],
                    "year": int(r["date_inscribed"]), "lon": g["lon"], "lat": g["lat"],
                    "points": [[c["longitude"], c["latitude"]] for c in comps
                               if c.get("longitude") is not None and c.get("latitude") is not None]})
    return out


class UnescoWhc(Source):
    info = SourceInfo(
        id="unesco_whc",
        title="UNESCO Dünya Mirası Listesi (Türkiye)",
        publisher="UNESCO Dünya Mirası Merkezi",
        homepage="https://data.unesco.org/explore/dataset/whc001/",
        license="CC BY-SA 3.0 IGO",
        description="Türkiye'deki Dünya Mirası alanları, listeye giriş yılı, türü ve koordinatları. Kamu kurumu "
        "verisi değildir; alan adlarının Türkçeleri bu projede eklenmiştir.",
        used_for=["Simge yerler: UNESCO Dünya Mirası alanları"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        sites = parse_whc(json.loads((self.raw_dir / FILE).read_text(encoding="utf-8")))
        print(f"    {len(sites)} sites, {sites[0]['year']}–{sites[-1]['year']}")
        return {"vintage": f"UNESCO Dünya Mirası Listesi, {max(s['year'] for s in sites)}", "_files": [FILE],
                "sites": sites}
