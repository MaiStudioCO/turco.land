import csv

from ..core import region
from ..core.source import Source, SourceInfo

# ETOPO1 (1 arc-minute) via NOAA ERDDAP, every point (~1.85 km north-south, ~1.4 km east-west at 40° N), so an
# 8 km hex holds about 60 samples. The window is region.WINDOW: Türkiye plus the margin.
STRIDE = 1
LAT, LON = (region.WINDOW[1], region.WINDOW[3]), (region.WINDOW[0], region.WINDOW[2])
URL = (
    "https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.csv"
    f"?altitude%5B({LAT[0]}):{STRIDE}:({LAT[1]})%5D%5B({LON[0]}):{STRIDE}:({LON[1]})%5D"
)
FILE = f"etopo_lat{LAT[0]}_{LAT[1]}_lon{LON[0]}_{LON[1]}_stride{STRIDE}.csv"


class Etopo(Source):
    info = SourceInfo(
        id="etopo",
        title="ETOPO1 global relief model",
        publisher="ABD Ulusal Okyanus ve Atmosfer İdaresi (NOAA), Ulusal Çevre Bilgi Merkezleri (ERDDAP üzerinden)",
        homepage="https://www.ncei.noaa.gov/products/etopo-global-relief-model",
        license="Kamu malı (ABD hükümeti eseri)",
        description="Kara yükseltisi ve deniz derinliği, yaklaşık 2 km aralıklarla örneklenmiş. Her altıgenin engebesi "
        "(düzlük, tepelik arazi, dağlık arazi, yüksek dağlar) altıgen içindeki kara yükseltisi örneklerinin ortalaması ve "
        "standart sapması kullanılarak belirlenir.",
        used_for=["Engebe (tepeler, dağlar)", "Gölgelendirme", "Deniz derinliği"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        lat, lon, alt = [], [], []
        with open(self.raw_dir / FILE, newline="") as f:
            rows = csv.reader(f)
            next(rows), next(rows)  # header + units
            for la, lo, al in rows:
                if al == "NaN":
                    continue
                lat.append(round(float(la), 4))
                lon.append(round(float(lo), 4))
                alt.append(int(float(al)))
        return {
            "vintage": "ETOPO1, 1 açı dakikası, bütün örnekler (yaklaşık 2 km)",
            "_files": [FILE],
            "lat": lat,
            "lon": lon,
            "alt": alt,
        }
