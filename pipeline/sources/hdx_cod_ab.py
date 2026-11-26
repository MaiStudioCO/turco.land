"""Province and district boundaries: OCHA's Common Operational Dataset (COD-AB) for Türkiye, from HGM data.

Geometry only matters here. Province names come from core/provinces.py (HDX's Turkish names are mis-cased, e.g.
"Şanliurfa"); district names are cleaned of the stray U+0307 and replaced by TKGM's spelling in the world builder.
"""

from __future__ import annotations

import json
import math
import zipfile

from ..core.geo import geojson_rings
from ..core.provinces import NAME, clean_name, plate_for
from ..core.source import Source, SourceInfo

PACKAGE = "https://data.humdata.org/api/3/action/package_show?id=cod-ab-tur"
FILE = "tur_admin_boundaries.geojson.zip"
MIN_STEP_DEG = 0.003  # ≈ 0.3 km: drop vertices closer than this to the last one kept


def thin(ring: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = [ring[0]]
    for p in ring[1:-1]:
        if math.dist(p, out[-1]) >= MIN_STEP_DEG:
            out.append(p)
    out.append(ring[-1])
    return [(round(x, 4), round(y, 4)) for x, y in out]


class HdxCodAb(Source):
    info = SourceInfo(
        id="hdx_cod_ab",
        title="Türkiye idari sınırları (COD-AB)",
        publisher="OCHA HDX (veri kaynağı: Harita Genel Müdürlüğü)",
        homepage="https://data.humdata.org/dataset/cod-ab-tur",
        license="CC BY-IGO",
        description="81 ilin ve 973 ilçenin sınırları. Her altıgen, örnek noktalarının çoğunun düştüğü ile ve ilçeye "
        "atanır. İl adları İçişleri Bakanlığı listesinden, ilçe adları TKGM'den alınır.",
        used_for=["İl ve ilçe sınırları", "Kara ve deniz ayrımı"],
    )

    def __init__(self, strict: bool = True):
        self.strict = strict  # real data must have all 81 provinces; test fixtures don't

    def fetch(self, force=False):
        if self.offline and (self.raw_dir / FILE).exists():
            return
        meta = json.loads(self.download(PACKAGE, "package_show.json", force=True).read_text(encoding="utf-8"))
        urls = [r["url"] for r in meta["result"]["resources"] if r.get("url", "").endswith("admin_boundaries.geojson.zip")]
        if not urls:
            raise RuntimeError("hdx_cod_ab: no '*admin_boundaries.geojson.zip' resource in the HDX package")
        self.download(urls[0], FILE, force=force, expect_binary=True)

    def process(self):
        with zipfile.ZipFile(self.raw_dir / FILE) as z:
            a1 = json.loads(z.read("tur_admin1.geojson"))["features"]
            a2 = json.loads(z.read("tur_admin2.geojson"))["features"]
        plate_of = {}
        provinces = []
        for f in a1:
            p = f["properties"]
            plate = plate_for(p.get("adm1_name1") or p["adm1_name"])
            plate_of[p["adm1_pcode"]] = plate
            provinces.append({"pcode": p["adm1_pcode"], "plate": plate, "name": NAME[plate], "rings": self._rings(f)})
        districts = []
        for f in a2:
            p = f["properties"]
            districts.append({
                "pcode": p["adm2_pcode"],
                "plate": plate_of[p["adm1_pcode"]],
                "name": clean_name(p.get("adm2_name1") or p["adm2_name"]),
                "rings": self._rings(f),
            })
        provinces.sort(key=lambda r: r["pcode"])
        districts.sort(key=lambda r: r["pcode"])
        if self.strict:
            if sorted(plate_of.values()) != [f"{k:02d}" for k in range(1, 82)]:
                raise RuntimeError(f"hdx_cod_ab: expected the 81 provinces, got {len(plate_of)}")
            if len(districts) != 973:
                print(f"    NOTE hdx_cod_ab: {len(districts)} districts (973 expected)")
            print(f"    {len(provinces)} provinces, {len(districts)} districts")
        return {"vintage": "COD-AB Türkiye, valid on 2022-01-01", "_files": [FILE], "provinces": provinces, "districts": districts}

    @staticmethod
    def _rings(feature) -> list:
        return [thin(r) for r in geojson_rings(feature["geometry"]) if len(r) >= 4]
