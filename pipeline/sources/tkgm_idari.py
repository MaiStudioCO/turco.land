"""Official, correctly spelled province and district names from TKGM's MEGSIS service.

The endpoints are the ones behind TKGM's parcel-query map (undocumented): `ilListe` gives the 81 provinces as
GeoJSON features with `text` (name) and `id`; `ilceListe/{id}` gives a province's districts. Only the names are
used: they replace HDX's mis-cased district names in the world builder.
"""

from __future__ import annotations

import json

from ..core.provinces import plate_for
from ..core.source import Source, SourceInfo

BASE = "https://cbsapi.tkgm.gov.tr/megsiswebapi.v3/api/idariYapi"


class TkgmIdari(Source):
    info = SourceInfo(
        id="tkgm_idari",
        title="İdari yapı: il ve ilçe adları (MEGSIS)",
        publisher="Tapu ve Kadastro Genel Müdürlüğü (TKGM)",
        homepage="https://parselsorgu.tkgm.gov.tr/",
        license="Kamu verisi; kaynak gösterilerek kullanılır",
        description="İl ve ilçe adlarının resmî yazımı (ı/i, ş, ğ). Sınırlar HDX'ten, adlar buradan alınır.",
        used_for=["İlçe adları"],
    )

    def fetch(self, force=False):
        il = json.loads(self.download(f"{BASE}/ilListe", "il.json", force=force).read_text(encoding="utf-8"))
        features = il.get("features") or []
        if len(features) != 81:
            raise RuntimeError(f"tkgm_idari: ilListe returned {len(features)} provinces, expected 81")
        for f in features:
            pid = f["properties"]["id"]
            self.download(f"{BASE}/ilceListe/{pid}", f"ilce_{pid}.json", force=force)

    def process(self):
        il = json.loads((self.raw_dir / "il.json").read_text(encoding="utf-8"))
        provinces, districts, files = [], [], ["il.json"]
        for f in il["features"]:
            p = f["properties"]
            plate = plate_for(p["text"])
            provinces.append({"plate": plate, "name": p["text"], "tkgm_id": p["id"]})
            name = f"ilce_{p['id']}.json"
            files.append(name)
            features = json.loads((self.raw_dir / name).read_text(encoding="utf-8")).get("features") or []
            names = [g.get("properties", {}).get("text") for g in features]
            if not names or not all(isinstance(n, str) and n.strip() for n in names):
                raise RuntimeError(f"tkgm_idari: {p['text']} ({name}) has no district names; the MEGSIS reply changed shape")
            districts.extend({"plate": plate, "name": n} for n in names)
        provinces.sort(key=lambda r: r["plate"])
        districts.sort(key=lambda r: (r["plate"], r["name"]))
        return {"vintage": "MEGSIS idari yapı", "_files": files, "provinces": provinces, "districts": districts}
