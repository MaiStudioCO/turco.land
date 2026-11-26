"""Şehir halkı (citizens.json): the people of each city as rows of little figures, for the City View.

Rows (each the whole province's, like the city's other figures):
* workforce — SGK 4/1-a insured persons by the **activity of their workplace** (not occupation), grouped;
* age — TÜİK ADNKS population by age group; median age from TÜİK NIP;
* education — TÜİK, adults 15+ by the highest school finished ("bilinmeyen" left out of the total);
* nativity — TÜİK, Turkish citizens by the province they are registered in (nüfusa kayıtlı olunan il);
(No commute row: TÜİK publishes no province commute table.)
Figures use largest-remainder rounding so each row's icons sum exactly to its `figures` count.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from ..core.provinces import NAME
from ..core.store import load_interim, write_web
from .economy import jobs as sgk_jobs

REQUIRES = ["cities.json", "tuik_adnks_yas", "tuik_egitim", "tuik_kayitli_il", "sgk_yillik", "tuik_nip"]
PRODUCES = ["citizens.json"]

FIGURES = {"workforce": 20, "age": 10}
SPECIALIST_HIGH, SPECIALIST_LOW, MIN_SHARE, MAX_HIGH, MAX_LOW = 1.5, 0.67, 0.01, 4, 2
AGE_BANDS = {
    "child": ["Y0T4", "Y5T9", "Y10T14"],
    "young": ["Y15T19", "Y20T24", "Y25T29"],
    "midlife": ["Y30T34", "Y35T39", "Y40T44", "Y45T49", "Y50T54", "Y55T59", "Y60T64"],
    "elder": ["Y65T69", "Y70T74", "Y75T79", "Y80T84", "Y85T89", "Y_GE90"],
}
EDU = {"none": ["11", "13"], "primary": ["2", "33", "343"], "high_school": ["45"], "university": ["516"],
       "graduate": ["52", "53"]}
WORK = {
    "farmer": ["agriculture"], "maker": ["mining", "manufacturing", "utilities"], "builder": ["construction"],
    "service": ["trade", "transport", "accommodation", "arts", "other", "household"],
    "clerk": ["finance", "real_estate", "admin", "public_admin"], "engineer": ["information", "professional"],
    "scholar": ["education"], "healer": ["health"],
}


def _g(key, label, icon, lines):
    return {"key": key, "label": label, "icon": icon, "lines": lines}


GROUPS = {
    "workforce": [
        _g("farmer", "Çiftçi ve ormancı", "c-farmer", "SGK: tarım, ormancılık, balıkçılık"),
        _g("maker", "Sanayi işçisi", "c-maker", "SGK: madencilik, imalat, enerji, su ve atık"),
        _g("builder", "İnşaatçı", "c-builder", "SGK: inşaat"),
        _g("service", "Ticaret ve hizmet", "c-service", "SGK: ticaret, ulaştırma, konaklama, kültür-sanat, diğer, ev hizmetleri"),
        _g("clerk", "Büro ve kamu", "c-clerk", "SGK: finans, gayrimenkul, idari hizmetler, kamu yönetimi"),
        _g("engineer", "Bilişim ve meslek", "c-engineer", "SGK: bilgi ve iletişim, mesleki, bilimsel ve teknik"),
        _g("scholar", "Eğitimci", "c-scholar", "SGK: eğitim (devlet okullarındaki memurlar hariç)"),
        _g("healer", "Sağlıkçı", "c-healer", "SGK: insan sağlığı ve sosyal hizmetler"),
    ],
    "age": [
        _g("child", "Çocuk (0-14)", "c-child", "TÜİK ADNKS: 0-14 yaş"),
        _g("young", "Genç (15-29)", "c-young", "TÜİK ADNKS: 15-29 yaş"),
        _g("midlife", "Orta yaş (30-64)", "c-midlife", "TÜİK ADNKS: 30-64 yaş"),
        _g("elder", "Yaşlı (65+)", "c-elder", "TÜİK ADNKS: 65 yaş ve üzeri"),
    ],
    "education": [
        _g("none", "Okul bitirmemiş", "c-none", "TÜİK: okuma yazma bilmeyen ya da bilip okul bitirmeyen"),
        _g("primary", "İlk ve ortaokul", "c-primary", "TÜİK: ilkokul, ilköğretim, ortaokul"),
        _g("high_school", "Lise", "c-high", "TÜİK: lise veya dengi meslek okulu"),
        _g("university", "Üniversite", "c-college", "TÜİK: yüksekokul veya fakülte"),
        _g("graduate", "Lisansüstü", "c-graduate", "TÜİK: yüksek lisans, doktora"),
    ],
    "nativity": [
        _g("same_province", "Bu ilin nüfusuna kayıtlı", "c-native", "TÜİK ADNKS: nüfus kütüğüne kayıtlı olunan il = ikamet ili"),
        _g("other_province", "Başka ilin nüfusuna kayıtlı", "c-migrant", "TÜİK ADNKS: başka bir ile kayıtlı"),
    ],
}
ROWS = {
    "workforce": "Sigortalı çalışanlar, iş yerinin faaliyetine göre (SGK 4/1-a; meslek değil)",
    "age": "Nüfus, yaş grubuna göre (TÜİK ADNKS)",
    "education": "15 yaş ve üzeri nüfus, bitirilen okula göre (TÜİK)",
    "nativity": "Türk vatandaşları, nüfusa kayıtlı oldukları ile göre (TÜİK ADNKS)",
}


def largest_remainder(values: dict[str, float], n: int) -> dict[str, int]:
    """Integer counts summing exactly to n, proportional to `values` (Hamilton's method); all-zero → all zeros."""
    keys = list(values)
    vals = [max(0.0, float(values[k] or 0)) for k in keys]
    total = sum(vals)
    if total <= 0 or n <= 0:
        return {k: 0 for k in keys}
    quotas = [v * n / total for v in vals]
    base = [math.floor(q) for q in quotas]
    order = sorted(range(len(keys)), key=lambda i: (-(quotas[i] - base[i]), -vals[i], i))
    for i in order[: n - sum(base)]:
        base[i] += 1
    return dict(zip(keys, base))


def _row(name: str, counts: dict[str, int | None] | None) -> dict | None:
    if not counts or any(v is None for v in counts.values()):
        return None
    total = sum(counts.values())
    if total <= 0:
        return None
    out = {"total": total, "counts": counts, "shares": {k: round(v / total, 3) for k, v in counts.items()}}
    if name in FIGURES:
        out["figures"] = largest_remainder(counts, FIGURES[name])
    return out


def _sum(src: dict | None, codes: list[str]) -> int | None:
    if not src:
        return None
    vals = [src.get(c) for c in codes]
    return None if all(v is None for v in vals) else int(sum(v or 0 for v in vals))


def workforce(job: dict | None) -> dict | None:
    if not job:
        return None
    return _row("workforce", {k: _sum(job, inds) if all(job.get(i) is not None for i in inds) else None
                              for k, inds in WORK.items()})


def age(groups: dict | None, median: float | None) -> dict | None:
    r = _row("age", {k: _sum(groups, codes) for k, codes in AGE_BANDS.items()}) if groups else None
    if r is not None:
        r["median"] = median
    return r


def education(levels: dict | None) -> dict | None:
    r = _row("education", {k: _sum(levels, codes) for k, codes in EDU.items()}) if levels else None
    if r is not None:
        r["unknown"] = levels.get("_U")
        r["university_plus"] = round((r["counts"]["university"] + r["counts"]["graduate"]) / r["total"], 4)
    return r


def nativity(plate: str, residents: dict | None, total: int | None) -> dict | None:
    if not residents or plate not in residents or not total:
        return None
    same = residents[plate]
    r = _row("nativity", {"same_province": same, "other_province": total - same})
    if r is not None:
        others = sorted(((p, n) for p, n in residents.items() if p != plate and n), key=lambda t: -t[1])[:3]
        r["origins"] = [{"plate": p, "name": NAME[p], "count": n} for p, n in others]
        r["same_province"] = r["shares"]["same_province"]
    return r


def specialists(r: dict, nat: dict) -> list[dict]:
    hi, lo = [], []
    for name in GROUPS:
        a, b = r.get(name), nat.get(name)
        if not a or not b:
            continue
        for k, n in a["counts"].items():
            s, ns = n / a["total"], b["counts"][k] / b["total"]
            if not ns or (s < MIN_SHARE and ns < MIN_SHARE):
                continue
            item = {"row": name, "key": k, "share": round(s, 3), "national": round(ns, 3), "ratio": round(s / ns, 2)}
            (hi if s / ns >= SPECIALIST_HIGH else lo if s / ns <= SPECIALIST_LOW else []).append(item)
    hi.sort(key=lambda x: -x["ratio"])
    lo.sort(key=lambda x: x["ratio"])
    return hi[:MAX_HIGH] + lo[:MAX_LOW]


def _median(nip: dict | None, plate: str) -> float | None:
    series = ((nip or {}).get("median_age") or {}).get(plate)
    return series[max(series, key=int)]["T"] if series else None


def make_citizens(cities, yas, egitim, kayitli, nip, sgk) -> dict:
    nat_res = (kayitli or {}).get("residents") or {}
    nat_same = sum(v.get(p, 0) for p, v in nat_res.items()) if nat_res else None
    nat_total = sum(((kayitli or {}).get("total") or {}).values()) if nat_res else None
    national = {
        "workforce": workforce(sgk_jobs((sgk or {}).get("national")) if sgk else None),
        "age": age((yas or {}).get("age_national", {}).get("T"), None),
        "education": education((egitim or {}).get("national")),
        "nativity": _row("nativity", {"same_province": nat_same, "other_province": nat_total - nat_same})
        if nat_same is not None and nat_total else None,
        "specialists": [],
    }
    out = {}
    for c in cities:
        if c.get("kind") != "city":
            out[c["id"]] = None
            continue
        p = c["id"]
        r = {
            "workforce": workforce(c.get("jobs")),
            "age": age(((yas or {}).get("age") or {}).get(p, {}).get("T"), _median(nip, p)),
            "education": education(((egitim or {}).get("provinces") or {}).get(p)),
            "nativity": nativity(p, ((kayitli or {}).get("residents") or {}).get(p),
                                 ((kayitli or {}).get("total") or {}).get(p)),
        }
        if all(v is None for v in r.values()):
            out[p] = None
            continue
        r["specialists"] = specialists(r, national)
        r["reliable"] = True
        out[p] = r
    year = (kayitli or {}).get("year") or (egitim or {}).get("year")
    return {
        "version": 1, "vintage": f"TÜİK ADNKS {year} · SGK 4/1-a", "year": year,
        "sources": ["tuik_adnks_yas", "tuik_egitim", "tuik_kayitli_il", "sgk_yillik", "tuik_nip"],
        "figures": FIGURES, "rows": ROWS, "groups": GROUPS,
        "rule": {"specialist_high": SPECIALIST_HIGH, "specialist_low": SPECIALIST_LOW, "min_share": MIN_SHARE,
                 "max_high": MAX_HIGH, "max_low": MAX_LOW,
                 "text": "Bir grubun payı ülke payının en az 1,5 katıysa ya da en çok 0,67'siyse öne çıkar; şehirde ve "
                         "ülkede %1'in altında kalan gruplar atlanır."},
        "national": national, "cities": out,
    }


def _load(name):
    try:
        return load_interim(name)
    except FileNotFoundError:
        print(f"    ! {name} not processed: its rows stay null")
        return None


def build() -> None:
    from ..core.paths import WEB_DATA

    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    doc = make_citizens(cities, _load("tuik_adnks_yas"), _load("tuik_egitim"), _load("tuik_kayitli_il"),
                        _load("tuik_nip"), _load("sgk_yillik"))
    print(f"    {sum(v is not None for v in doc['cities'].values())} cities with rows")
    write_web("citizens.json", doc)


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = Path(web_dir) / "citizens.json"
    if not p.exists():
        return [("NOTE", "citizens.json: missing (optional, skipped)")]
    try:
        doc = json.loads(p.read_text())
    except ValueError as exc:
        return [("FAIL", f"citizens.json: invalid JSON ({exc})")]
    out = []
    bad = lambda m: out.append(("FAIL", f"citizens.json: {m}"))  # noqa: E731
    for k in ("version", "vintage", "figures", "groups", "national", "cities"):
        if k not in (doc if isinstance(doc, dict) else {}):
            bad(f"missing key {k!r}")
    if out:
        return out
    rows = [("national", doc["national"])] + [(cid, r) for cid, r in doc["cities"].items() if r]
    for cid, r in rows:
        for name, figs in FIGURES.items():
            row = r.get(name)
            if row and sum((row.get("figures") or {}).values()) != figs:
                bad(f"{cid}: {name} figures do not sum to {figs}")
        for name in GROUPS:
            row = r.get(name)
            if row and not all(0 <= v <= 1 for v in row["shares"].values()):
                bad(f"{cid}: {name} shares outside 0..1")
    if not out:
        out.append(("PASS", f"citizens.json: {len(rows) - 1} cities with rows, figures and shares consistent"))
    return out
