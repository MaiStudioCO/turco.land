"""Hand tables placing named sites in the map's districts (TKGM spellings), for sources that publish names only.

DHMİ (airport statistics) and UAB (harbour-master cargo statistics) give no coordinates. Each name maps to the
(plate, district) the airport or harbour master is in, from the airport's / port authority's own location.
"""

from __future__ import annotations

import re

AIRPORT_DISTRICT: dict[str, tuple[str, str]] = {
    "İstanbul Atatürk": ("34", "Bakırköy"), "İstanbul": ("34", "Arnavutköy"),
    "İstanbul Sabiha Gökçen": ("34", "Pendik"), "Ankara Esenboğa": ("06", "Çubuk"),
    "İzmir Adnan Menderes": ("35", "Gaziemir"), "Antalya": ("07", "Muratpaşa"), "Gazipaşa Alanya": ("07", "Gazipaşa"),
    "Muğla Dalaman": ("48", "Dalaman"), "Muğla Milas-Bodrum": ("48", "Milas"), "Adana": ("01", "Seyhan"),
    "Çukurova": ("33", "Tarsus"), "Trabzon": ("61", "Ortahisar"), "Erzurum": ("25", "Yakutiye"),
    "Gaziantep": ("27", "Oğuzeli"), "Adıyaman": ("02", "Merkez"), "Ağrı Ahmed-i Hani": ("04", "Merkez"),
    "Amasya Merzifon": ("05", "Merzifon"), "Aydın Çıldır": ("09", "Efeler"), "Balıkesir Koca Seyit": ("10", "Edremit"),
    "Balıkesir Merkez": ("10", "Karesi"), "Batman": ("72", "Merkez"), "Bingöl": ("12", "Merkez"),
    "Bursa Yenişehir": ("16", "Yenişehir"), "Çanakkale": ("17", "Merkez"), "Çanakkale Gökçeada": ("17", "Gökçeada"),
    "Denizli Çardak": ("20", "Çardak"), "Diyarbakır": ("21", "Yenişehir"), "Elazığ": ("23", "Merkez"),
    "Erzincan Yıldırım Akbulut": ("24", "Merkez"), "Eskişehir Hasan Polatkan": ("26", "Tepebaşı"),
    "Hakkari Yüksekova Selahaddin Eyyubi": ("30", "Yüksekova"), "Hatay": ("31", "Antakya"),
    "Iğdır Şehit Bülent Aydın": ("76", "Merkez"), "Isparta Süleyman Demirel": ("32", "Keçiborlu"),
    "Kahramanmaraş": ("46", "Onikişubat"), "Kapadokya": ("50", "Gülşehir"), "Kars Harakani": ("36", "Merkez"),
    "Kastamonu": ("37", "Merkez"), "Kayseri": ("38", "Kocasinan"), "Kocaeli Cengiz Topel": ("41", "Kartepe"),
    "Konya": ("42", "Selçuklu"), "Malatya": ("44", "Yazıhan"), "Mardin Prof. Dr. Aziz Sancar": ("47", "Artuklu"),
    "Muş Sultan Alparslan": ("49", "Merkez"), "Ordu-Giresun": ("52", "Gülyalı"), "Rize-Artvin": ("53", "Pazar"),
    "Samsun Çarşamba": ("55", "Çarşamba"), "Siirt": ("56", "Merkez"), "Sinop": ("57", "Merkez"),
    "Sivas Nuri Demirağ": ("58", "Merkez"), "Şanlıurfa Gap": ("63", "Haliliye"),
    "Şırnak Şerafettin Elçi": ("73", "Merkez"), "Tekirdağ Çorlu Atatürk": ("59", "Çorlu"), "Tokat": ("60", "Merkez"),
    "Uşak": ("64", "Merkez"), "Van Ferit Melen": ("65", "Edremit"), "Zafer": ("43", "Altıntaş"),
    "Zonguldak Çaycuma": ("67", "Çaycuma"),
}

PORT_DISTRICT: dict[str, tuple[str, str]] = {
    "Alanya": ("07", "Alanya"), "Aliağa": ("35", "Aliağa"), "Ambarlı": ("34", "Avcılar"), "Antalya": ("07", "Konyaaltı"),
    "Ayvalık": ("10", "Ayvalık"), "Bandıma": ("10", "Bandırma"), "Bartın": ("74", "Merkez"),
    "Ceyhan": ("01", "Yumurtalık"), "Çanakkale": ("17", "Merkez"), "Çeşme": ("35", "Çeşme"), "Dikili": ("35", "Dikili"),
    "Enez": ("22", "Enez"), "Erdek": ("10", "Erdek"), "Fatsa": ("52", "Fatsa"), "Gemlik": ("16", "Gemlik"),
    "Giresun": ("28", "Merkez"), "Göcek": ("48", "Fethiye"), "Güllük": ("48", "Milas"), "Hopa": ("08", "Hopa"),
    "İnebolu": ("37", "İnebolu"), "İskenderun": ("31", "İskenderun"), "İstanbul": ("34", "Fatih"),
    "İzmir": ("35", "Konak"), "Karabiga": ("17", "Biga"), "Karadeniz Ereğli": ("67", "Ereğli"),
    "Karasu": ("54", "Karasu"), "Kocaeli": ("41", "Körfez"), "Marmara Adası": ("10", "Marmara"),
    "Marmaris": ("48", "Marmaris"), "Mersin": ("33", "Akdeniz"), "Mudanya": ("16", "Mudanya"), "Rize": ("53", "Merkez"),
    "Samsun": ("55", "İlkadım"), "Sürmene": ("61", "Sürmene"), "Taşucu": ("33", "Silifke"),
    "Tekirdağ": ("59", "Süleymanpaşa"), "Tirebolu": ("28", "Tirebolu"), "Trabzon": ("61", "Ortahisar"),
    "Tuzla": ("34", "Tuzla"), "Ünye": ("52", "Ünye"), "Yalova": ("77", "Merkez"), "Zonguldak": ("67", "Merkez"),
}


def airport_key(name: str) -> str:
    """DHMİ name without the private-operator mark: 'Gazipaşa Alanya (*)' → 'Gazipaşa Alanya'."""
    return re.sub(r"\s*\(\*+\)\s*$", "", name).strip()
