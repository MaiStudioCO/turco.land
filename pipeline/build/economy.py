"""The game concepts → real data, in one place.

Jobs are SGK 4/1-a compulsory insured persons by the workplace's province and NACE Rev. 2.1 division (SGK
yearbook, TABLO-1.11). GDP is TÜİK's provincial GDP at current prices by A10 activity. Each yield is defined once
here and exported to nation.json, so the UI and the Almanak describe exactly what was computed.
"""

from __future__ import annotations

ECON_KEYS = ["population", "employed", "yields", "jobs", "median_income", "median_rent", "home_value",
             "unemployment", "rent_burden", "gdp", "gdp_year", "growth", "growth_years"]


def _codes(*spans) -> list[str]:
    out = []
    for s in spans:
        if isinstance(s, tuple):
            out += [f"{d:02d}" for d in range(s[0], s[1] + 1)]
        else:
            out.append(s if isinstance(s, str) else f"{s:02d}")
    return out


# key → (SGK division codes, label). NACE Rev. 2.1 divisions as SGK publishes them (no 45: motor trade moved to 46/47).
INDUSTRIES: dict[str, tuple[list[str], str]] = {
    "agriculture": (_codes((1, 3)), "Tarım, ormancılık ve balıkçılık"),
    "mining": (_codes((5, 9)), "Madencilik ve taş ocakçılığı"),
    "manufacturing": (_codes((10, 33)), "İmalat"),
    "utilities": (_codes((35, 39)), "Elektrik, gaz, su ve atık"),
    "construction": (_codes((41, 43)), "İnşaat"),
    "trade": (_codes(46, 47), "Toptan ve perakende ticaret"),
    "transport": (_codes((49, 53)), "Ulaştırma ve depolama"),
    "accommodation": (_codes(55, 56), "Konaklama ve yiyecek hizmetleri"),
    "information": (_codes((58, 63)), "Bilgi ve iletişim"),
    "finance": (_codes((64, 66)), "Finans ve sigorta"),
    "real_estate": (_codes(68), "Gayrimenkul"),
    "professional": (_codes((69, 75)), "Mesleki, bilimsel ve teknik faaliyetler"),
    "admin": (_codes((77, 82)), "İdari ve destek hizmetleri"),
    "public_admin": (_codes(84), "Kamu yönetimi"),
    "education": (_codes(85), "Eğitim"),
    "health": (_codes((86, 88)), "İnsan sağlığı ve sosyal hizmetler"),
    "arts": (_codes((90, 93)), "Kültür, sanat ve eğlence"),
    "other": (_codes((94, 96), 99), "Diğer hizmetler"),
    "household": (_codes(97, 98, "EK9"), "Ev hizmetleri"),
}

# key → (TÜİK A10 code, label); "industry" is BTE − C (mining, energy, water and waste).
GDP_INDUSTRIES: dict[str, tuple[str, str]] = {
    "agriculture": ("A", "Tarım, ormancılık ve balıkçılık"),
    "industry": ("BTE-C", "Madencilik, enerji, su ve atık"),
    "manufacturing": ("C", "İmalat sanayi"),
    "construction": ("F", "İnşaat"),
    "trade_transport": ("GTI", "Ticaret, ulaştırma, konaklama ve yiyecek hizmetleri"),
    "information": ("J", "Bilgi ve iletişim"),
    "finance": ("K", "Finans ve sigorta"),
    "real_estate": ("L", "Gayrimenkul"),
    "professional": ("M_N", "Mesleki, bilimsel, idari ve destek hizmetleri"),
    "public": ("OTQ", "Kamu yönetimi, eğitim, sağlık ve sosyal hizmetler"),
    "other": ("RTU", "Kültür, sanat, eğlence ve diğer hizmetler"),
}
GDP_TOTAL, TAXES = "B1GQ", "D21X31"

SGK_CAVEAT = (" Sayılar SGK 4/1-a zorunlu sigortalılarıdır ve iş yerinin bulunduğu ile yazılır; kendi hesabına "
              "çalışanlar (4/1-b, çiftçilerin çoğu dâhil) ve memurlar (4/1-c) faaliyete göre yayımlanmadığı için yoktur.")

YIELDS = [
    {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Gıda", "color": "#7fbf3f", "unit": "workers",
     "industries": ["agriculture"],
     "description": "Tarım, ormancılık ve balıkçılıkta sigortalı çalışanlar." + SGK_CAVEAT
     + " Çiftçilerin çoğu 4/1-b kapsamında olduğundan Gıda, tarımın gerçek büyüklüğünün çok altında kalır."},
    {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Üretim", "color": "#d9823b",
     "unit": "workers", "industries": ["mining", "manufacturing", "utilities", "construction"],
     "description": "Madencilik, imalat, enerji, su ve atık ile inşaatta sigortalı çalışanlar." + SGK_CAVEAT},
    {"key": "gold", "icon": "y-gold", "emoji": "💰", "label": "Altın", "color": "#f2c94c", "unit": "try",
     "industries": [],
     "description": "İl düzeyinde gayrisafi yurt içi hasıla (GSYH), cari fiyatlarla Türk lirası (TÜİK Bölgesel "
     "Hesaplar). Bir yılda üretilen değerdir; servet ya da nakit stoku değildir."},
    {"key": "science", "icon": "y-science", "emoji": "🔬", "label": "Bilim", "color": "#4fa3e0", "unit": "workers",
     "industries": ["information", "professional", "education"],
     "description": "Bilgi ve iletişim, mesleki, bilimsel ve teknik faaliyetler ve eğitimde sigortalı çalışanlar."
     + SGK_CAVEAT + " Devlet okullarındaki öğretmenler memur (4/1-c) olduğundan sayılmaz."},
    {"key": "culture", "icon": "y-culture", "emoji": "🎭", "label": "Kültür", "color": "#b07ce0", "unit": "workers",
     "industries": ["arts", "accommodation"],
     "description": "Kültür, sanat ve eğlence ile konaklama ve yiyecek hizmetlerinde sigortalı çalışanlar." + SGK_CAVEAT},
]


def jobs(sgk_province: dict | None) -> dict[str, int | None]:
    """Insured persons per industry: the sum of all its divisions, null when any of them is not reported or null
    (a sum that leaves out an unknown part is not shown as complete)."""
    out: dict[str, int | None] = {}
    for key, (codes, _) in INDUSTRIES.items():
        vals = [sgk_province.get(c) for c in codes] if sgk_province else [None]
        out[key] = None if any(v is None for v in vals) else int(sum(vals))
    return out


def gdp_profile(codes: dict | None) -> tuple[int | None, dict[str, int | None]]:
    if not codes:
        return None, {k: None for k in GDP_INDUSTRIES}
    by: dict[str, int | None] = {}
    for key, (code, _) in GDP_INDUSTRIES.items():
        if code == "BTE-C":
            bte, c = codes.get("BTE"), codes.get("C")
            by[key] = None if bte is None or c is None else bte - c
        else:
            by[key] = codes.get(code)
    return codes.get(GDP_TOTAL), by


def _sum(vals) -> int | None:
    vals = list(vals)
    return None if not vals or any(v is None for v in vals) else int(sum(vals))


def economy(population: int | None, sgk_province: dict | None, gdp_codes: dict | None, gdp_year: int | None) -> dict:
    """Every ECON_KEYS field for one province (or the nation). No province data exists for incomes, rents, home values
    or unemployment: those are null."""
    j = jobs(sgk_province)
    gdp, gdp_by = gdp_profile(gdp_codes)
    yields = {}
    for y in YIELDS:
        yields[y["key"]] = gdp if y["unit"] == "try" else _sum(j[k] for k in y["industries"])
    employed = _sum(v for v in (sgk_province or {}).values()) if sgk_province else None
    return {
        "population": population, "employed": employed, "yields": yields, "jobs": j,
        "median_income": None, "median_rent": None, "home_value": None, "unemployment": None, "rent_burden": None,
        "gdp": gdp, "gdp_year": gdp_year if gdp is not None else None, "growth": None, "growth_years": None,
        "gdp_by_industry": gdp_by,
    }
