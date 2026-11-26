"""The 81 provinces (iller) by licence-plate code, and Turkish-aware name matching.

Publishers spell province names differently: upper case with or without Turkish rules (İSTANBUL / ISTANBUL),
ASCII (Sanliurfa), wrongly lower-cased (Şanliurfa, Afyonkarahi̇sar with a stray U+0307), or older names (İçel,
Afyon, K.Maraş). `tr_key` folds all of them to one ASCII key; `plate_for` maps any of them to the plate code.
The official names here follow the Ministry of Interior (İçişleri Bakanlığı) list.
"""

from __future__ import annotations

import unicodedata

PROVINCES: list[tuple[str, str]] = [
    ("01", "Adana"), ("02", "Adıyaman"), ("03", "Afyonkarahisar"), ("04", "Ağrı"), ("05", "Amasya"),
    ("06", "Ankara"), ("07", "Antalya"), ("08", "Artvin"), ("09", "Aydın"), ("10", "Balıkesir"),
    ("11", "Bilecik"), ("12", "Bingöl"), ("13", "Bitlis"), ("14", "Bolu"), ("15", "Burdur"),
    ("16", "Bursa"), ("17", "Çanakkale"), ("18", "Çankırı"), ("19", "Çorum"), ("20", "Denizli"),
    ("21", "Diyarbakır"), ("22", "Edirne"), ("23", "Elazığ"), ("24", "Erzincan"), ("25", "Erzurum"),
    ("26", "Eskişehir"), ("27", "Gaziantep"), ("28", "Giresun"), ("29", "Gümüşhane"), ("30", "Hakkari"),
    ("31", "Hatay"), ("32", "Isparta"), ("33", "Mersin"), ("34", "İstanbul"), ("35", "İzmir"),
    ("36", "Kars"), ("37", "Kastamonu"), ("38", "Kayseri"), ("39", "Kırklareli"), ("40", "Kırşehir"),
    ("41", "Kocaeli"), ("42", "Konya"), ("43", "Kütahya"), ("44", "Malatya"), ("45", "Manisa"),
    ("46", "Kahramanmaraş"), ("47", "Mardin"), ("48", "Muğla"), ("49", "Muş"), ("50", "Nevşehir"),
    ("51", "Niğde"), ("52", "Ordu"), ("53", "Rize"), ("54", "Sakarya"), ("55", "Samsun"),
    ("56", "Siirt"), ("57", "Sinop"), ("58", "Sivas"), ("59", "Tekirdağ"), ("60", "Tokat"),
    ("61", "Trabzon"), ("62", "Tunceli"), ("63", "Şanlıurfa"), ("64", "Uşak"), ("65", "Van"),
    ("66", "Yozgat"), ("67", "Zonguldak"), ("68", "Aksaray"), ("69", "Bayburt"), ("70", "Karaman"),
    ("71", "Kırıkkale"), ("72", "Batman"), ("73", "Şırnak"), ("74", "Bartın"), ("75", "Ardahan"),
    ("76", "Iğdır"), ("77", "Yalova"), ("78", "Karabük"), ("79", "Kilis"), ("80", "Osmaniye"),
    ("81", "Düzce"),
]

NAME = dict(PROVINCES)

# Older or short names still found in statistical tables.
ALTERNATES = {"afyon": "03", "icel": "33", "kmaras": "46", "maras": "46", "urfa": "63", "antep": "27"}

_FOLD = str.maketrans({"ı": "i", "ğ": "g", "ş": "s", "ç": "c", "ö": "o", "ü": "u", "â": "a", "î": "i", "û": "u"})


def tr_key(name: str) -> str:
    """ASCII matching key: Turkish lower case (İ→i, I→ı), then ı/ğ/ş/ç/ö/ü folded, combining marks and anything
    that is not a letter or digit dropped. 'İSTANBUL', 'Istanbul' and 'İstanbul' all give 'istanbul'."""
    s = name.replace("İ", "i").replace("I", "ı").lower()
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch))
    s = unicodedata.normalize("NFC", s).translate(_FOLD)
    return "".join(ch for ch in s if ch.isascii() and ch.isalnum())


_BY_KEY = {tr_key(n): p for p, n in PROVINCES} | ALTERNATES


def plate_for(name: str) -> str:
    """Plate code ('01'…'81') for any spelling of a province name; KeyError naming the input otherwise."""
    try:
        return _BY_KEY[tr_key(name)]
    except KeyError:
        raise KeyError(f"unknown province name {name!r} (key {tr_key(name)!r})") from None


def clean_name(name: str) -> str:
    """Drop the stray combining dot (U+0307) left by lower-casing 'İ' with non-Turkish rules."""
    return unicodedata.normalize("NFC", name.replace("̇", ""))


# The 30 provinces with a metropolitan municipality (büyükşehir belediyesi, Law 6360 and earlier).
METROPOLITAN = {"01", "06", "07", "09", "10", "16", "20", "21", "25", "26", "27", "31", "33", "34", "35", "38", "41",
                "42", "44", "45", "46", "47", "48", "52", "54", "55", "59", "61", "63", "65"}

# District (TKGM spelling) holding each province's centre: the governor's office (valilik). Provinces without a
# metropolitan municipality have a "Merkez" district; for the 30 metropolitan ones the district was checked against the
# valilik's own contact page (www.<il>.gov.tr/iletisim) on 2026-11-26. Denizli's and Muğla's pages give no district:
# their neighbourhoods (15 Mayıs, Emirbeyazıt) lie in Pamukkale and Menteşe.
_METRO_CAPITAL = {
    "01": "Seyhan", "06": "Çankaya", "07": "Muratpaşa", "09": "Efeler", "10": "Karesi", "16": "Osmangazi",
    "20": "Pamukkale", "21": "Yenişehir", "25": "Yakutiye", "26": "Odunpazarı", "27": "Şehitkamil", "31": "Antakya",
    "33": "Yenişehir", "34": "Fatih", "35": "Konak", "38": "Kocasinan", "41": "İzmit", "42": "Selçuklu",
    "44": "Battalgazi", "45": "Şehzadeler", "46": "Onikişubat", "47": "Artuklu", "48": "Menteşe", "52": "Altınordu",
    "54": "Adapazarı", "55": "İlkadım", "59": "Süleymanpaşa", "61": "Ortahisar", "63": "Haliliye", "65": "İpekyolu",
}
CAPITAL = {p: _METRO_CAPITAL.get(p, "Merkez") for p, _ in PROVINCES}
