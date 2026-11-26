"""Power plants: WRI Global Power Plant Database v1.3 (2021), the Türkiye rows only.

Not a Turkish government source: EPDK publishes licences without coordinates. WRI's 2021 release lists about half of
Türkiye's installed capacity (the large plants and many renewables), which is what the map shows.
"""

from __future__ import annotations

import csv
import io
import zipfile

from ..core.source import Source, SourceInfo

URL = "https://wri-dataportal-prod.s3.amazonaws.com/manual/global_power_plant_database_v_1_3.zip"
FILE = "global_power_plant_database_v_1_3.zip"
CSV_NAME = "global_power_plant_database.csv"
COUNTRY = "TUR"


def parse_gppd(text: str) -> list[dict]:
    """CSV text → [{name, fuel, mw, lat, lon, year, owner}] for Türkiye rows."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("country") != COUNTRY or not r.get("capacity_mw"):
            continue
        year = r.get("commissioning_year") or ""
        out.append({"name": r["name"].strip(), "fuel": r["primary_fuel"].strip(), "mw": float(r["capacity_mw"]),
                    "lat": float(r["latitude"]), "lon": float(r["longitude"]),
                    "year": int(float(year)) if year else None, "owner": (r.get("owner") or "").strip() or None})
    return out


class WriGppd(Source):
    info = SourceInfo(
        id="wri_gppd",
        title="Global Power Plant Database v1.3 (Türkiye santralleri)",
        publisher="World Resources Institute (WRI)",
        homepage="https://datasets.wri.org/dataset/globalpowerplantdatabase",
        license="CC BY 4.0",
        description="Santrallerin konumu, yakıtı ve kurulu gücü (MW). Kamu kurumu verisi değildir: EPDK lisans "
        "listesinde koordinat yoktur. 2021 sürümü Türkiye'nin kurulu gücünün yaklaşık yarısını kapsar.",
        used_for=["Kaynaklar (santraller)", "İl enerji özeti"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            text = z.read(CSV_NAME).decode("utf-8")
        plants = parse_gppd(text)
        mw = sum(p["mw"] for p in plants)
        print(f"    {len(plants)} Türkiye plants, {mw:,.0f} MW")
        return {"vintage": "WRI GPPD v1.3 (2021)", "_files": [FILE], "plants": plants}
