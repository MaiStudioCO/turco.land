"""National parks: Doğa Koruma ve Milli Parklar Genel Müdürlüğü (DKMP) protected-area statistics, 2025 table.

The table lists each province (or group of provinces, 'Kastamonu+Çankırı') as a subtotal row followed by its parks:
national code, name, area (ha), declaration date (an Excel serial) and a point. The two coordinate columns are
labelled latitude then longitude but mostly hold longitude then latitude, and some rows are swapped or wrong, so each
point is tested against the park's province polygons (HDX): (J, K) as (lon, lat) if it falls inside, else (K, J);
failing both, a point within NEAR_KM of the province edge is accepted the same way (the HDX coastline is generalised,
so coastal parks can sit just offshore); else the park is kept without a position.
"""

from __future__ import annotations

import datetime as dt
import math
import re

from ..core import xlsx
from ..core.geo import Shape
from ..core.provinces import plate_for
from ..core.source import Source, SourceInfo
from ..core.store import load_interim

URL = ("https://www.tarimorman.gov.tr/DKMP/Belgeler/dkmp%20resmi%20istatistik/resmiistatistikler/"
       "korunanalanistatistikleri/2025/Milli_Park_2025.xlsx")
FILE = "Milli_Park_2025.xlsx"
SHEET = "Milli Parklar"
COL_CODE, COL_NAME, COL_HA, COL_DATE, COL_J, COL_K = 3, 5, 7, 8, 10, 11
NEAR_KM = 5.0


def excel_date(serial: float) -> str:
    return (dt.date(1899, 12, 30) + dt.timedelta(days=int(serial))).isoformat()


def park_name(raw: str) -> str:
    """'Troya Tarihi MP' → 'Troya Tarihi Milli Parkı'; 'X TMP (3)' → 'X Tarihi Milli Parkı' (footnote mark dropped)."""
    s = re.sub(r"\s*\(\d+\)\s*$", "", raw.strip())
    s = re.sub(r"\s+TMP$", " Tarihi Milli Parkı", s)
    return re.sub(r"\s+MP$", " Milli Parkı", s)


def _num(v) -> float | None:
    try:
        return float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None


def edge_km(shapes: list[Shape], lon: float, lat: float) -> float:
    """Approximate distance (km) from lon/lat to the nearest edge of the shapes."""
    kx, ky = 111.32 * math.cos(math.radians(lat)), 110.57
    best = math.inf
    for s in shapes:
        for r in s.rings:
            for (ax, ay), (bx, by) in zip(r, r[1:] + r[:1]):
                dx, dy = (bx - ax) * kx, (by - ay) * ky
                px, py = (lon - ax) * kx, (lat - ay) * ky
                t = max(0.0, min(1.0, (px * dx + py * dy) / ((dx * dx + dy * dy) or 1)))
                best = min(best, math.hypot(px - t * dx, py - t * dy))
    return best


def parse_parks(rows: list[dict], shapes: dict[str, list[Shape]]) -> list[dict]:
    """Sheet rows → [{code, name, plates, ha, declared, lon, lat}]; shapes: plate → province Shapes in lon/lat."""
    out, plates = [], None
    for r in rows:
        code = str(r.get(1) or "").strip()
        if code.startswith("TR") and r.get(2):
            plates = None if code == "TR" else [plate_for(n.strip()) for n in str(r[2]).split("+")]
            continue
        if not r.get(COL_NAME) or r.get(COL_CODE) is None or _num(r.get(COL_HA)) is None:
            continue
        if plates is None:
            raise ValueError(f"dkmp_milli_park: park {r[COL_NAME]!r} comes before any province")
        j, k = _num(r.get(COL_J)), _num(r.get(COL_K))
        lon = lat = None
        if j is not None and k is not None:
            own = [s for p in plates for s in shapes.get(p, [])]
            others = [s for p, ss in shapes.items() if p not in plates for s in ss]
            # Near its own edge counts only off every province's land (a generalised coast), never inside a neighbour.
            tests = [lambda x, y: any(s.contains(x, y) for s in own),
                     lambda x, y: -90 <= y <= 90 and edge_km(own, x, y) <= NEAR_KM and not any(s.contains(x, y) for s in others)]
            for ok in tests:
                if ok(j, k):
                    lon, lat = j, k
                elif ok(k, j):
                    lon, lat = k, j
                if lon is not None:
                    break
        d = _num(r.get(COL_DATE))
        out.append({"code": str(r[COL_CODE]).strip(), "name": park_name(str(r[COL_NAME])), "plates": list(plates),
                    "ha": round(_num(r[COL_HA])), "declared": excel_date(d) if d else None, "lon": lon, "lat": lat})
    return out


def province_shapes() -> dict[str, list[Shape]]:
    """plate → [Shape] of the HDX province rings (lon/lat)."""
    return {p["plate"]: [Shape([[tuple(pt) for pt in ring] for ring in p["rings"]])]
            for p in load_interim("hdx_cod_ab")["provinces"]}


class DkmpMilliPark(Source):
    info = SourceInfo(
        id="dkmp_milli_park",
        title="Millî parklar, 1958-2025",
        publisher="Tarım ve Orman Bakanlığı, Doğa Koruma ve Milli Parklar Genel Müdürlüğü (DKMP)",
        homepage="https://www.tarimorman.gov.tr/DKMP/Menu/31/Resmi-Istatistikler",
        license="Kamu verisi; kaynak gösterilerek kullanılır",
        description="Her millî parkın ili, alanı (hektar), ilan tarihi ve koordinatı. Ziyaretçi sayısı yayımlanmaz. "
        "Koordinat sütunları kimi satırlarda yer değiştirmiştir; her nokta parkın il sınırıyla sınanır, uymayanlar "
        "haritaya konmaz.",
        used_for=["Simge yerler: millî parklar"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        parks = parse_parks(xlsx.rows(self.raw_dir / FILE, SHEET), province_shapes())
        unplaced = [p["name"] for p in parks if p["lon"] is None]
        print(f"    {len(parks)} parks, {sum(p['ha'] for p in parks):,} ha; unplaced: {unplaced}")
        return {"vintage": "DKMP millî park istatistikleri, 2025", "_files": [FILE], "parks": parks,
                "unplaced": unplaced}
