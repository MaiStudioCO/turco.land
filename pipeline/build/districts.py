"""Semts and city badges (districts.json): each province's industry specialisation (SGK 4/1-a insured employees by
NACE Rev. 2 division) as strategy-game districts, picked by location quotient.

Location quotient (LQ) = (province jobs in the semt's divisions ÷ province jobs) ÷ (the same ratio for Türkiye).
SGK's division table counts 4/1-a employees only: civil servants (4/1-c) and the self-employed and farmers (4/1-b) are
not in it, which the rule text says. SGK publishes provinces, not districts, so the semts belong to the province's
city (cities.json kind "city"); towns get no entry and `counties` is empty.

The rule (published in the file as `rule`):
* A semt **appears** when the LQ of its divisions is at least MIN_LQ with at least MIN_JOBS jobs or MIN_SHARE of the
  province's jobs ("broad"), or when one of its specialities (`sub`, a division or a group like 13+14) has an LQ of at
  least SPECIALTY_LQ with at least SPECIALTY_JOBS jobs or SPECIALTY_SHARE of the province's jobs, never under
  MIN_JOBS ("specialty").
* Semts are ranked by jobs above the national norm (emp − emp / LQ); up to MAX_PER_CITY are kept. Liman needs a port
  and Havalimanı an airport in infrastructure.json.
* The badge: Başkent for Ankara; else the strongest semt (or agriculture, 01–03) whose LQ, or its speciality's, is
  ≥ BADGE_LQ with ≥ BADGE_SHARE of the jobs; else Üniversite şehri when YÖK formal students number at least
  COLLEGE_SHARE of the province's people; else the strongest semt. Labelled by its speciality when that passes
  SPECIALTY_LQ.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..core.metin import ek
from ..core.paths import WEB_DATA
from ..core.store import load_interim, load_interim_payload, write_web

REQUIRES = ["sgk_yillik", "yok_ogrenci", "cities.json", "infrastructure.json"]
PRODUCES = ["districts.json"]

MIN_LQ = 1.25
MIN_JOBS = 500
MIN_SHARE = 0.01
SPECIALTY_LQ = 3.0
SPECIALTY_JOBS = 5000
SPECIALTY_SHARE = 0.005
MAX_PER_CITY = 4
TOP_INDUSTRIES = 8
BADGE_LQ = 4.0
BADGE_SHARE = 0.03
COLLEGE_SHARE = 0.15
AGRICULTURE = ["01", "02", "03"]


def _f(x: float, nd: int = 1) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


RULE_TEXT = (
    f"Bir semt, kapsadığı NACE bölümlerinin uzmanlaşma katsayısı (ilin bu bölümlerdeki 4/1-a kapsamındaki çalışan payının Türkiye payına "
    f"oranı) en az {_f(MIN_LQ, 2)} ve çalışan sayısı en az {MIN_JOBS} ya da ildeki 4/1-a kapsamındaki çalışanların {ek(f'%{MIN_SHARE * 100:.0f}', 'i')} "
    f"olduğunda görünür; ya da uzmanlık alanlarından birinin katsayısı en az {_f(SPECIALTY_LQ)} olup en az "
    f"{SPECIALTY_JOBS:,} çalışanı ya da 4/1-a kapsamındaki çalışanların binde {ek(f'{SPECIALTY_SHARE * 1000:.0f}', 'i')} olduğunda (en az {MIN_JOBS} "
    f"çalışanla). Semtler ulusal ortalamanın üstündeki çalışan sayısına göre sıralanır; il başına en çok "
    f"{MAX_PER_CITY}. Liman için haritada bir liman, Havalimanı için bir havalimanı gerekir. Şehir rozeti: Ankara için "
    f"Başkent; yoksa kendisinin ya da uzmanlık alanının katsayısı en az {_f(BADGE_LQ)} ve 4/1-a kapsamındaki çalışan payı en az "
    f"%{BADGE_SHARE * 100:.0f} olan en güçlü semt (ya da tarım); o da yoksa YÖK örgün öğretim öğrencileri il nüfusunun en az "
    f"{ek(f'%{COLLEGE_SHARE * 100:.0f}', 'i')} ise Üniversite şehri; o da yoksa en güçlü semt. Veriler SGK 4/1-a sigortalı çalışanlarıdır: memurlar (4/1-c), esnaf ve çiftçiler "
    f"(4/1-b) bu tabloda yoktur; tarım ve kamu yönetimi bu yüzden eksik görünür. Rozetler resmî unvan değildir."
).replace(f"{SPECIALTY_JOBS:,}", f"{SPECIALTY_JOBS:,}".replace(",", "."))


def _d(id, name, color, divisions, sub, badge, labels, description, caveat=None):
    return {"id": id, "name": name, "icon": "d-" + id.replace("_", "-"), "color": color, "divisions": divisions,
            "sub": sub, "badge": {"id": badge[0], "label": badge[1], "labels": labels},
            "description": description, "caveat": caveat}


MINING = ["05", "06", "07", "08", "09"]
MANUFACTURING = [f"{d:02d}" for d in range(10, 34)]

CATALOG = [
    _d("campus", "Kampüs", "#4a7bd0", ["72", "85", "62", "63"],
       {"72": "Ar-Ge", "85": "Eğitim", "62": "Yazılım", "63": "Bilgi hizmetleri"},
       ("scientific", "Bilim şehri"),
       {"72": "Bilim şehri", "85": "Bilim şehri", "62": "Teknoloji şehri", "63": "Teknoloji şehri"},
       "Bilim ve teknoloji: araştırma ve geliştirme, eğitim, yazılım ve bilgi hizmetleri.",
       "Devlet okullarındaki öğretmenler memur (4/1-c) olduğu için sayılmaz."),
    _d("commercial_hub", "Çarşı", "#d0a23a", ["64", "65", "66", "68", "70"],
       {"64": "Bankacılık", "65": "Sigorta", "68": "Gayrimenkul"},
       ("commercial", "Finans şehri"), {"64": "Finans şehri", "65": "Finans şehri", "68": "Finans şehri"},
       "Finans, sigorta, gayrimenkul ve şirket yönetimi."),
    _d("industrial_zone", "Sanayi bölgesi", "#c2643a", MINING + MANUFACTURING,
       {"29": "Otomotiv", "24": "Ana metal", "13+14": "Tekstil ve giyim", "05": "Kömür madenciliği",
        "07+08": "Maden ocakları", "19": "Rafineri"},
       ("industrial", "Sanayi şehri"),
       {"29": "Otomotiv şehri", "24": "Çelik şehri", "13+14": "Tekstil şehri", "05": "Kömür şehri",
        "07+08": "Maden şehri", "19": "Rafineri şehri"},
       "İmalat sanayisi ile madencilik ve taş ocakçılığı."),
    _d("harbor", "Liman", "#2f8fb0", ["50", "52"],
       {"50": "Deniz taşımacılığı", "52": "Depolama ve taşımacılık hizmetleri"},
       ("maritime", "Liman şehri"), {"50": "Liman şehri", "52": "Liman şehri"},
       "Su yolu taşımacılığı, depolama ve taşımacılığı destekleyen hizmetler (liman işletmeleri dâhil).",
       "Yalnızca haritada limanı olan illerde."),
    _d("theater_square", "Sanat meydanı", "#a15bc4", ["90", "91", "59", "60"],
       {"90": "Sanat ve eğlence", "91": "Müze, kütüphane ve arşivler", "59": "Film ve müzik", "60": "Yayıncılık"},
       ("cultural", "Sanat şehri"),
       {"90": "Sanat şehri", "91": "Sanat şehri", "59": "Medya şehri", "60": "Medya şehri"},
       "Kültür ve medya: sahne sanatları, müzeler, film ve müzik yapımı, radyo ve televizyon."),
    _d("entertainment_complex", "Eğlence ve turizm", "#d0508a", ["55", "56", "79", "93"],
       {"55": "Konaklama", "79": "Seyahat acenteleri", "93": "Spor ve eğlence"},
       ("entertainment", "Turizm şehri"), {"55": "Turizm şehri", "79": "Turizm şehri", "93": "Turizm şehri"},
       "Konaklama, yiyecek ve içecek hizmetleri, seyahat acenteleri, spor ve eğlence."),
    _d("aerodrome", "Havalimanı", "#6a8fb8", ["51"], {"51": "Havayolu taşımacılığı"},
       ("aviation", "Havacılık şehri"), {"51": "Havacılık şehri"},
       "Havayolu taşımacılığı.", "Yalnızca haritada havalimanı olan illerde."),
    _d("government_plaza", "Yönetim meydanı", "#8a9a5b", ["84"], {"84": "Kamu yönetimi"},
       ("governmental", "Kamu şehri"), {"84": "Kamu şehri"},
       "Kamu yönetimi ve zorunlu sosyal güvenlik.",
       "Memurlar (4/1-c) SGK'nın bölüm tablosunda yoktur; yalnızca 4/1-a ile çalışan kamu personeli sayılır."),
    _d("aqueduct", "Su kemeri ve baraj", "#3aa0a0", ["35", "36"], {"35": "Elektrik ve gaz", "36": "Su"},
       ("utility", "Enerji şehri"), {"35": "Enerji şehri", "36": "Enerji şehri"},
       "Elektrik, gaz ve su: üretim, iletim ve dağıtım."),
]
BY_ID = {d["id"]: d for d in CATALOG}
IDS = [d["id"] for d in CATALOG]


def _r(x, nd=3):
    return None if x is None else round(x, nd)


def lq(emp, total, nat_emp, nat_total):
    if emp is None or not total or not nat_emp or not nat_total:
        return None
    return (emp / total) / (nat_emp / nat_total)


def excess(emp, q) -> float:
    """Jobs above the national norm: emp − emp / LQ (0 when LQ ≤ 1)."""
    return emp * (1 - 1 / q) if emp and q and q > 1 else 0.0


class Jobs:
    """Province and national jobs for division lists ('13+14' style keys split on '+')."""

    def __init__(self, sgk: dict):
        self.prov, self.nat = sgk["provinces"], sgk["national"]
        self.nat_total = sum(sgk["totals"].values())

    @staticmethod
    def codes(key_or_list) -> list[str]:
        return key_or_list.split("+") if isinstance(key_or_list, str) else list(key_or_list)

    def emp(self, plate: str, codes) -> int:
        row = self.prov.get(plate) or {}
        return sum(row.get(c, 0) or 0 for c in self.codes(codes))

    def national(self, codes) -> int:
        return sum(self.nat.get(c, 0) or 0 for c in self.codes(codes))

    def lq(self, plate: str, codes, total: int):
        return lq(self.emp(plate, codes), total, self.national(codes), self.nat_total)


def evaluate(j: Jobs, plate: str, total: int, port: bool, airport: bool) -> list[dict]:
    """Every semt that passes the rule for one province, strongest first (at most MAX_PER_CITY)."""
    out = []
    for d in CATALOG:
        if (d["id"] == "harbor" and not port) or (d["id"] == "aerodrome" and not airport):
            continue
        emp = j.emp(plate, d["divisions"])
        dlq = j.lq(plate, d["divisions"], total)
        share = emp / total
        broad = dlq is not None and dlq >= MIN_LQ and (emp >= MIN_JOBS or share >= MIN_SHARE)
        subs = []
        for key in d["sub"]:
            s_emp = j.emp(plate, key)
            if s_emp < MIN_JOBS:
                continue
            slq = j.lq(plate, key, total)
            if slq is not None and slq > 1:
                subs.append((key, slq, s_emp, excess(s_emp, slq)))
        special = [x for x in subs if x[1] >= SPECIALTY_LQ
                   and (x[2] >= SPECIALTY_JOBS or x[2] >= SPECIALTY_SHARE * total)]
        best_sub = max(special or subs, key=lambda x: x[3], default=None)
        if not (broad or special):
            continue
        strength = max(excess(emp, dlq) if broad else 0, best_sub[3] if special else 0)
        out.append({"id": d["id"], "lq": _r(dlq, 2), "emp": emp, "share": _r(share, 4), "avg_pay": None,
                    "sub": best_sub[0] if best_sub else None, "sub_lq": _r(best_sub[1], 2) if best_sub else None,
                    "sub_emp": best_sub[2] if best_sub else None, "sub_lower_bound": False if best_sub else None,
                    "via": "broad" if broad else "specialty", "strength": round(strength),
                    "suppressed": 0, "lower_bound": False})
    out.sort(key=lambda r: -r["strength"])
    return out[:MAX_PER_CITY]


def _times(x: float) -> str:
    return f"ulusal istihdam payının {_f(x)} katı"


def badge_for(best: dict) -> dict:
    d = BY_ID[best["id"]]
    sub = best["sub"]
    use_sub = sub is not None and best["sub_lq"] is not None and best["sub_lq"] >= SPECIALTY_LQ
    label = d["badge"]["labels"].get(sub, d["badge"]["label"]) if use_sub else d["badge"]["label"]
    text = f"{d['sub'][sub]}: {_times(best['sub_lq'])}" if use_sub else f"{d['name']}: {_times(best['lq'])}"
    return {"id": d["badge"]["id"], "label": label, "district": d["id"], "text": text, "basis": "sgk"}


def _extreme(d: dict, total: int) -> bool:
    """A semt so specialised it names the city: its own LQ, or its speciality's, ≥ BADGE_LQ with ≥ BADGE_SHARE of
    the province's jobs (Karabük's steel sits inside an industrial zone that is only 1.3× as a whole)."""
    whole = d["lq"] is not None and d["lq"] >= BADGE_LQ and (d["share"] or 0) >= BADGE_SHARE
    sub = d["sub_lq"] is not None and d["sub_lq"] >= BADGE_LQ and (d["sub_emp"] or 0) >= BADGE_SHARE * total
    return whole or sub


def city_badge(dists: list[dict], agri: dict | None, capital: bool, college: dict | None, total: int) -> dict | None:
    """Başkent; else an extreme semt or agriculture (the strongest); else Üniversite şehri; else the strongest semt."""
    if capital:
        return {"id": "governmental", "label": "Başkent", "district":
                "government_plaza" if any(d["id"] == "government_plaza" for d in dists) else None,
                "text": "Türkiye'nin başkenti", "basis": "capital"}
    best = max((d for d in dists if _extreme(d, total)), key=lambda d: d["strength"], default=None)
    if agri and (best is None or agri["strength"] > best["strength"]):
        return {"id": "agricultural", "label": "Tarım şehri", "district": None, "basis": "sgk",
                "text": f"Tarım (01–03): {_times(agri['lq'])}. Çiftçilerin çoğu 4/1-b ile sigortalı olduğu için "
                        "bu tabloda yoktur; sayılan tarım işçileridir."}
    if best is None and college:
        return college
    if best is None and dists:
        best = dists[0]
    return badge_for(best) if best else None


def make_districts(sgk: dict, unis: list[dict], cities: list[dict], ports: set[str], airports: set[str]) -> dict:
    """ports / airports: plates with a mapped port / airport (infrastructure.json)."""
    j = Jobs(sgk)
    students: dict[str, list] = {}
    for u in unis:
        students.setdefault(u["plate"], []).append(u)
    detail = sorted(sgk["divisions"])
    out: dict[str, dict] = {}
    for c in cities:
        if c.get("kind") != "city":
            continue
        plate = c["id"]
        total = sgk["totals"].get(plate)
        if not total:
            out[plate] = None
            continue
        top = []
        for code in detail:
            emp = j.emp(plate, [code])
            q = j.lq(plate, [code], total)
            if emp >= MIN_JOBS and q is not None:
                top.append({"division": code, "emp": emp, "lq": _r(q, 2), "avg_pay": None, "oty_pct": None,
                            "suppressed": 0, "lower_bound": False})
        top.sort(key=lambda r: -r["lq"])
        dists = evaluate(j, plate, total, plate in ports, plate in airports)
        a_emp = j.emp(plate, AGRICULTURE)
        a_lq = j.lq(plate, AGRICULTURE, total)
        agri = ({"lq": a_lq, "strength": excess(a_emp, a_lq)} if a_lq is not None and a_lq >= BADGE_LQ
                and a_emp / total >= BADGE_SHARE else None)
        college = None
        us = students.get(plate) or []
        enrolled = sum(u["campus"] for u in us)
        if c.get("population") and enrolled >= COLLEGE_SHARE * c["population"]:
            names = ", ".join(u["name"] for u in sorted(us, key=lambda u: -u["campus"])[:2])
            share = ek(f"%{enrolled / c['population'] * 100:.0f}", "i")
            college = {"id": "scientific", "label": "Üniversite şehri",
                       "district": "campus" if any(d["id"] == "campus" for d in dists) else None, "basis": "yok",
                       "text": f"{names}: örgün öğretim öğrencisi sayısı il nüfusunun {share} "
                               "kadar (YÖK)."}
        out[plate] = {"emp": total, "avg_pay": None, "top": top[:TOP_INDUSTRIES],
                      "districts": dists, "badge": city_badge(dists, agri, bool(c.get("capital")), college, total)}
    industries = {code: {"title": t, "national_emp": j.national([code])} for code, t in sgk["divisions"].items()}
    return {"version": 1, "year": sgk["year"], "sources": ["sgk_yillik", "yok_ogrenci"],
            "rule": {"min_lq": MIN_LQ, "min_jobs": MIN_JOBS, "min_share": MIN_SHARE, "specialty_lq": SPECIALTY_LQ,
                     "specialty_jobs": SPECIALTY_JOBS, "specialty_share": SPECIALTY_SHARE,
                     "max_per_city": MAX_PER_CITY, "harbor_needs_port": True, "badge_lq": BADGE_LQ,
                     "badge_share": BADGE_SHARE, "college_share": COLLEGE_SHARE, "text": RULE_TEXT,
                     "county_note": "SGK il altında bölüm verisi yayımlamaz: ilçe düzeyinde semt yoktur."},
            "catalog": [dict(d, divisions=list(d["divisions"])) for d in CATALOG],
            "industries": industries, "national": {"emp": j.nat_total, "avg_pay": None},
            "cities": out, "counties": {}}


def build() -> None:
    payload = load_interim_payload("sgk_yillik")
    cities = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    infra = json.loads((WEB_DATA / "infrastructure.json").read_text(encoding="utf-8"))
    ports = {p["state"] for p in infra.get("ports") or [] if p.get("state")}
    airports = {a["state"] for a in infra.get("airports") or [] if a.get("state")}
    try:
        unis = load_interim("yok_ogrenci")["universities"]
    except (FileNotFoundError, KeyError):
        unis = []
    doc = make_districts(payload["data"], unis, cities, ports, airports)
    doc["vintage"] = payload.get("vintage")
    write_web("districts.json", doc)
    badges: dict[str, int] = {}
    for row in doc["cities"].values():
        if row and row["badge"]:
            badges[row["badge"]["label"]] = badges.get(row["badge"]["label"], 0) + 1
    print(f"    badges: {dict(sorted(badges.items(), key=lambda kv: -kv[1]))}")


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = Path(web_dir) / "districts.json"
    if not p.exists():
        return [("NOTE", "districts.json: missing (optional, skipped)")]
    doc = json.loads(p.read_text())
    if "sgk_yillik" not in (doc.get("sources") or []):
        return [("NOTE", "districts.json not built from SGK: checks skipped")]
    bad = []
    if [d.get("id") for d in doc.get("catalog") or []] != IDS:
        bad.append("catalog ids differ from the Türkiye catalog")
    cp = Path(web_dir) / "cities.json"
    if cp.exists():
        want = {c["id"] for c in json.loads(cp.read_text()) if c.get("kind") == "city"}
        if set(doc["cities"]) != want:
            bad.append(f"cities differ from cities.json's {len(want)} province cities")
    n_badge = 0
    for cid, row in doc["cities"].items():
        if row is None:
            continue
        ds = row.get("districts") or []
        if len(ds) > MAX_PER_CITY:
            bad.append(f"{cid}: more than {MAX_PER_CITY} semts")
        b = row.get("badge")
        if b:
            n_badge += 1
            if b.get("district") is not None and b["district"] not in {d["id"] for d in ds}:
                bad.append(f"{cid}: badge names a semt it does not have")
        elif ds:
            bad.append(f"{cid}: semts but no badge")
    out = [("FAIL", f"districts.json: {m}") for m in bad[:10]]
    if not bad:
        out.append(("PASS", f"districts.json: {len(doc['cities'])} cities, {n_badge} with a badge"))
    return out
