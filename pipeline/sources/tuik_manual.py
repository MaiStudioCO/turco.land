"""TÜİK and YÖK tables downloaded by hand from their portals (see core/manual.py and docs/MANUAL_DATA.md).

Each source declares its files and parses them in process(); a missing file is skipped with a message naming where
to get it.
"""

from __future__ import annotations

from ..core import sdmx_csv, xls
from ..core.manual import ManualSource
from ..core.provinces import plate_for
from ..core.sdmx_csv import as_int, number, plate_of
from ..core.source import SourceInfo

VALUE, YEAR = "Gözlem Değeri", "Zaman (TIME_PERIOD)"


def _rows(src: ManualSource) -> list[dict]:
    src.require()
    return sdmx_csv.read(src.path(next(iter(src.files))))


def _vintage(src: ManualSource, year: int) -> str:
    return f"{src.info.title}, {year} (elle indirildi {src._meta().get('downloaded', '')})"

DB = "https://veriportali.tuik.gov.tr/tr/databrowser/tuik/"
TUIK = "Türkiye İstatistik Kurumu (TÜİK)"
TUIK_LICENSE = "TÜİK verileri kaynak gösterilerek kullanılabilir"


class TuikAdnksIlce(ManualSource):
    info = SourceInfo(
        id="tuik_adnks_ilce", title="İl ve ilçelere göre nüfus (ADNKS)", publisher=TUIK,
        homepage=DB + "TR,DF_ADNKS_T22,1.1", license=TUIK_LICENSE,
        description="Adrese Dayalı Nüfus Kayıt Sistemi: her ilçenin il/ilçe merkezi ve belde/köy nüfusu.",
        used_for=["İlçe nüfusları", "Nüfus yoğunluğu merceği", "İlçe merkezleri"],
    )
    files = {"DF_ADNKS_T22.csv": "İl ve İlçelere Göre İl/İlçe Merkezi, Belde/Köy Nüfusu"}

    def process(self):
        rows = _rows(self)
        year = max(int(r[YEAR]) for r in rows)
        kind = {"_T": "total", "1": "center", "2": "rural"}
        districts: dict[str, dict] = {}
        plate = None
        for r in rows:  # the file lists each province (TRxxx) before its districts (4-digit codes)
            code, label = r["IKAMET_YERI"], r["İkamet edilen yer (_T)"]
            if len(code) == 5 and code.startswith("TR"):
                plate = plate_of(code, label)
                continue
            if not (len(code) == 4 and code.isdigit()):
                continue
            if plate is None:
                raise ValueError(f"tuik_adnks_ilce: district {code} {label!r} comes before any province")
            d = districts.setdefault(code, {"plate": plate, "code": code, "label": label,
                                            "total": None, "center": None, "rural": None, "total_prev": None})
            y, v = int(r[YEAR]), as_int(number(r[VALUE]))
            k = kind.get(r["YERLESIM_YERI_TUR"])
            if y == year and k:
                d[k] = v
            elif y == year - 1 and k == "total":
                d["total_prev"] = v
        out = sorted(districts.values(), key=lambda d: (d["plate"], d["code"]))
        print(f"    {len(out)} districts, {year}")
        return {"vintage": _vintage(self, year), "_files": sorted(self.files), "year": year, "districts": out}


class TuikAdnksYas(ManualSource):
    info = SourceInfo(
        id="tuik_adnks_yas", title="İl, yaş grubu ve cinsiyete göre nüfus (ADNKS)", publisher=TUIK,
        homepage=DB + "TR,DF_ADNKS_T16,1.0", license=TUIK_LICENSE,
        description="Her ilin beşer yaşlık gruplara ve cinsiyete göre nüfusu.",
        used_for=["Yaş merceği", "Şehir halkı: yaş"],
    )
    files = {"DF_ADNKS_T16.csv": "İl, Yaş Grubu ve Cinsiyete Göre Nüfus"}

    def process(self):
        rows = _rows(self)
        years = sorted({int(r[YEAR]) for r in rows})
        latest = years[-1]
        sexes = {"_T": "T", "1": "M", "2": "F"}
        population: dict[str, dict] = {}
        national: dict[str, int | None] = {}
        age: dict[str, dict] = {}
        age_national: dict[str, dict] = {}
        for r in rows:
            plate = plate_of(r["IKAMET_YERI"], r["İkamet edilen yer"])
            is_nat = r["IKAMET_YERI"] == "_T"
            if plate is None and not is_nat:
                continue
            v, y = as_int(number(r[VALUE])), int(r[YEAR])
            if r["SEX"] == "_T" and r["YAS_GRUBU"] == "_T":
                (national if is_nat else population.setdefault(plate, {}))[str(y)] = v
            elif r["YAS_GRUBU"] != "_T" and y == latest and r["SEX"] in sexes:
                tgt = age_national if is_nat else age.setdefault(plate, {})
                tgt.setdefault(sexes[r["SEX"]], {})[r["YAS_GRUBU"]] = v
        print(f"    {len(population)} provinces, {years[0]}–{latest}")
        return {"vintage": _vintage(self, latest), "_files": sorted(self.files), "years": years,
                "population": population, "national": national, "age": age, "age_national": age_national}


class TuikKayitliIl(ManualSource):
    info = SourceInfo(
        id="tuik_kayitli_il", title="İkamet edilen ile göre nüfus kütüğüne kayıtlı olunan il", publisher=TUIK,
        homepage=DB + "TR,DF_ADNKS_T09,1.1", license=TUIK_LICENSE,
        description="Her ilde yaşayanların nüfusa kayıtlı oldukları il: bir ilin ne kadarının başka illerden geldiği.",
        used_for=["Başka ilden gelenler merceği", "Şehir halkı: nüfusa kayıtlı olunan il"],
    )
    files = {"DF_ADNKS_T09.csv": "İkamet edilen ile göre nüfus kütüğüne kayıtlı olunan il"}

    def process(self):
        rows = _rows(self)
        year = max(int(r[YEAR]) for r in rows)
        residents: dict[str, dict] = {}
        total: dict[str, int | None] = {}
        for r in rows:
            if int(r[YEAR]) != year:
                continue
            res = plate_of(r["IKAMET_YERI"], r["İkamet edilen yer"])
            if res is None:
                continue
            v = as_int(number(r[VALUE]))
            if r["NUFUS_KAYIT_IL"] == "_T":
                total[res] = v
                continue
            reg = plate_of(r["NUFUS_KAYIT_IL"], r["Nüfus kütüğüne kayıtlı olunan il"])
            if reg is not None:
                residents.setdefault(res, {})[reg] = v
        print(f"    {len(residents)} provinces of residence, {year}")
        return {"vintage": _vintage(self, year), "_files": sorted(self.files), "year": year,
                "residents": residents, "total": total}


class TuikEgitim(ManualSource):
    info = SourceInfo(
        id="tuik_egitim", title="Bitirilen eğitim durumuna ve cinsiyete göre nüfus", publisher=TUIK,
        homepage=DB + "TR,DF_ULUSAL_EGITIM_ISTATISTIK_BED_NUFUS,1.0", license=TUIK_LICENSE,
        description="Ulusal Eğitim İstatistikleri: illere göre 6 yaş üstü nüfusun bitirdiği en yüksek okul.",
        used_for=["Eğitim merceği", "Şehir halkı: eğitim"],
    )
    files = {"DF_ULUSAL_EGITIM_ISTATISTIK_BED_NUFUS.csv": "Bitirilen eğitim durumuna ve cinsiyete göre nüfus"}

    def process(self):
        rows = [r for r in _rows(self) if r["YAS_GRUP"] == "Y_GE15" and r["CINSIYET"] == "_T"]
        year = max(int(r[YEAR]) for r in rows)
        levels: dict[str, str] = {}
        provinces: dict[str, dict] = {}
        national: dict[str, int | None] = {}
        for r in rows:
            if int(r[YEAR]) != year or r["EGITIM_SEVIYESI"] == "_T":
                continue
            code = r["EGITIM_SEVIYESI"]
            levels[code] = r["Eğitim Seviyesi (_T)"]
            v = as_int(number(r[VALUE]))
            if r["REF_AREA"] == "TR":
                national[code] = v
            elif (plate := plate_of(r["REF_AREA"], r["Coğrafi Kapsam"])) is not None:
                provinces.setdefault(plate, {})[code] = v
        print(f"    {len(provinces)} provinces, {len(levels)} levels, {year}")
        return {"vintage": _vintage(self, year), "_files": sorted(self.files), "year": year, "levels": levels,
                "provinces": provinces, "national": national}


class TuikIlGsyh(ManualSource):
    info = SourceInfo(
        id="tuik_il_gsyh", title="Bölgesel gayrisafi yurt içi hasıla (cari fiyatlarla)", publisher=TUIK,
        homepage=DB + "TR,UH_BH_GSYH_CARI,1.0", license=TUIK_LICENSE,
        description="Bölgesel Hesaplar: illere (İBBS-3) ve iktisadi faaliyet kollarına (A10) göre GSYH, bin TL.",
        used_for=["Altın verimi (il GSYH)", "Faaliyet kollarına göre GSYH"],
    )
    files = {"UH_BH_GSYH_CARI.csv": "Bölgesel gayrisafi yurt içi hasıla (cari fiyatlarla), A10, İBBS-3"}

    def process(self):
        rows = [r for r in _rows(self) if r["UNIT_MEASURE"] == "TTRY"]
        years = sorted({int(r[YEAR]) for r in rows})
        provinces: dict[str, dict] = {}
        national: dict[str, dict] = {}
        for r in rows:
            v = number(r[VALUE])
            tl = None if v is None else int(round(v * 1000))
            if r["REF_AREA"] == "TR":
                tgt = national
            elif (plate := plate_of(r["REF_AREA"], r["Coğrafi Kapsam (TR)"])) is not None:
                tgt = provinces.setdefault(plate, {})
            else:
                continue
            tgt.setdefault(r[YEAR], {})[r["FAALIYET_KOD"]] = tl
        print(f"    {len(provinces)} provinces, {years[0]}–{years[-1]}")
        return {"vintage": _vintage(self, years[-1]), "_files": sorted(self.files), "years": years, "unit": "TRY",
                "provinces": provinces, "national": national}


# --- YÖK ------------------------------------------------------------------------------------------------------------

YOK_KINDS = {"DEVLET", "VAKIF", "VAKIF MYO"}
CAMPUS = {"BİRİNCİ Ö.", "İKİNCİ Ö."}  # formal (örgün) day and evening programmes; AÇIK Ö. and UZAKTAN Ö. are not
LOWER_WORDS = {"VE"}


def tr_title(s: str) -> str:
    """'ATATÜRK ÜNİVERSİTESİ' → 'Atatürk Üniversitesi' with Turkish İ/ı rules; 've' stays lower case."""
    def low(w):
        return w.replace("I", "ı").replace("İ", "i").lower()

    def word(w):
        if w in LOWER_WORDS:
            return low(w)
        head = w[0]
        return (head if head in "İI" else head.upper()) + low(w[1:])

    return " ".join(word(w) for w in s.split())


def parse_yok(rows: list[dict]) -> list[dict]:
    """YÖK report rows (one per university × öğrenim türü, then a TOPLAM row) →
    [{name, type, plate, students (all, the TOPLAM row), campus (birinci + ikinci öğretim)}]."""
    out: dict[str, dict] = {}
    for r in rows:
        kind, name = str(r.get(3) or "").strip(), str(r.get(2) or "").strip()
        if kind not in YOK_KINDS or not name:
            continue
        u = out.setdefault(name, {"name": tr_title(name), "type": kind, "plate": plate_for(str(r[4])),
                                  "students": 0, "campus": 0})
        n = int(float(r.get(20) or 0))
        level = str(r.get(5) or "").strip()
        if level == "TOPLAM":
            u["students"] = n
        elif level in CAMPUS:
            u["campus"] += n
    return list(out.values())


class YokOgrenci(ManualSource):
    info = SourceInfo(
        id="yok_ogrenci", title="Üniversitelere göre öğrenci sayıları", publisher="Yükseköğretim Kurulu (YÖK)",
        homepage="https://istatistik.yok.gov.tr/", license="Kamu verisi; kaynak gösterilerek kullanılır",
        description="Yükseköğretim Bilgi Yönetim Sistemi: her üniversitenin ön lisans, lisans ve lisansüstü öğrenci sayısı.",
        used_for=["Üniversiteler", "Simge yerler: büyük üniversiteler", "Kampüs semti"],
    )
    files = {"ogrenci_universite.xls": "Üniversite bazında öğrenci sayıları"}

    def process(self):
        self.require()
        path = self.path(next(iter(self.files)))
        unis = parse_yok(xls.rows(path, xls.sheets(path)[0]))
        print(f"    {len(unis)} universities, {sum(u['students'] for u in unis):,} students "
              f"({sum(u['campus'] for u in unis):,} in formal programmes)")
        return {"vintage": f"{self.info.title} (elle indirildi {self._meta().get('downloaded', '')})",
                "_files": sorted(self.files), "universities": unis}
