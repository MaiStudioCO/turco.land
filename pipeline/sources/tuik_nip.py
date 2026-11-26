"""TÜİK Nüfus İstatistikleri Portalı (nip.tuik.gov.tr): province indicators the portal serves as HTML tables.

The portal's pages fetch their tables with `POST /Home/GetInformation` (status=1 → table, value=Hepsi → every
province, all years). Used here: median age (OrtancaYas), in-country migration with the net migration rate
(UlkeIciGoc) and average household size (OrtalamaHanehalkiBuyuklugu). Province names come upper case (ADANA, AĞRI) and, for old years, with former names in brackets
(ŞANLIURFA (URFA)); provinces that no longer exist (Şebinkarahisar) are skipped.
"""

from __future__ import annotations

from ..core.htmltable import parse
from ..core.provinces import plate_for
from ..core.source import Source, SourceInfo

URL = "https://nip.tuik.gov.tr/Home/GetInformation"
TABLES = {
    "OrtancaYas": ["Yıl", "Düzey", "Toplam", "Erkek", "Kadın"],
    "UlkeIciGoc": ["Yıl", "Düzey", "Aldığı Göç", "Verdiği Göç", "Net Göç", "Net Göç Hızı"],
    "OrtalamaHanehalkiBuyuklugu": ["Yıl", "Düzey", "Ortalama Hanehalkı Büyüklüğü(Kişi Sayısı)"],
}


def nip_number(s: str) -> float | int | None:
    """NIP numbers: '.' thousands, ',' decimals ('2.283.609', '34,5', '-6.279')."""
    s = (s or "").strip().replace(".", "")
    if not s:
        return None
    return float(s.replace(",", ".")) if "," in s else int(s)


def _plate(name: str) -> str | None:
    try:
        return plate_for(name.split(" (")[0])
    except KeyError:
        return None


class TuikNip(Source):
    info = SourceInfo(
        id="tuik_nip",
        title="Nüfus İstatistikleri Portalı: ortanca yaş, iç göç ve hanehalkı büyüklüğü",
        publisher="Türkiye İstatistik Kurumu (TÜİK)",
        homepage="https://nip.tuik.gov.tr/",
        license="TÜİK verileri kaynak gösterilerek kullanılabilir",
        description="İllere göre ortanca yaş (ADNKS), ülke içi göç (aldığı, verdiği, net göç ve net göç hızı, binde) "
        "ve ortalama hanehalkı büyüklüğü.",
        used_for=["Ortanca yaş", "Net göç hızı", "Hanehalkı merceği"],
    )

    def fetch(self, force=False):
        for name in TABLES:
            self.download_post(URL, f"{name}.html", {"status": "1", "name": name, "value": "Hepsi"}, force=force)

    def _table(self, name: str) -> list[list[str]]:
        rows = parse((self.raw_dir / f"{name}.html").read_text(encoding="utf-8"))
        if not rows or rows[0] != TABLES[name]:
            raise ValueError(f"tuik_nip {name}: expected header {TABLES[name]}, found {rows[0] if rows else None}")
        return rows[1:]

    def process(self):
        skipped = set()
        median: dict[str, dict] = {}
        for year, place, t, m, f in self._table("OrtancaYas"):
            plate = _plate(place)
            if plate is None:
                skipped.add(place)
                continue
            median.setdefault(plate, {})[year] = {"T": nip_number(t), "M": nip_number(m), "F": nip_number(f)}
        migration: dict[str, dict] = {}
        for year, place, gin, gout, net, rate in self._table("UlkeIciGoc"):
            plate = _plate(place)
            if plate is None:
                skipped.add(place)
                continue
            migration.setdefault(plate, {})[year] = {
                "in": nip_number(gin), "out": nip_number(gout), "net": nip_number(net), "rate": nip_number(rate)}
        household: dict[str, dict] = {}
        for year, place, size in self._table("OrtalamaHanehalkiBuyuklugu"):
            plate = _plate(place)
            if plate is None:
                skipped.add(place)
                continue
            household.setdefault(plate, {})[year] = nip_number(size)
        latest = max((y for p in median.values() for y in p), default=None)
        print(f"    median age: {len(median)} provinces (latest {latest}); migration: {len(migration)}; "
              f"skipped former provinces: {sorted(skipped)}")
        return {"vintage": f"TÜİK NIP, {latest}", "_files": [f"{n}.html" for n in TABLES],
                "median_age": median, "migration": migration, "household": household}
