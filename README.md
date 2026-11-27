# turco.land: Türkiye, bir strateji haritası olarak

Türkiye'yi sıra tabanlı bir strateji oyununun haritası gibi çizen bir görselleştirme (oyun değildir). Altıgen arazi
yükselti ve arazi örtüsü verisinden gelir; şehirlerin üzerinde GSYH ve sigortalı çalışan sayılarından hesaplanan
verim sancakları durur; kaynaklar gerçek santrallerdir. Otoyollar, demir yolları, limanlar, havalimanları ve simge
yerler altıgenlerin üzerindedir. Merceklerle haritayı bir sayıya göre boyayabilir, Şehir görünümünde bir şehrin
semtlerine ve sakinlerine bakabilir, Danışmanlar ile verileri dilimleyebilirsiniz. Her sayı, uygulamadaki
**Almanak**'ta yayımlayan kuruma kadar izlenebilir. **Oyunlar** bölümünde aynı verilerle oynanan dört küçük oyun
vardır: Günün ili, Hangisi daha büyük?, Haritada bul ve bir kart oyunu olan İl kapışması. **Asistan**, verilerle
ilgili soruları bir yapay zekâ modeliyle yanıtlar: ziyaretçi Anthropic Claude, OpenAI ya da Google Gemini için kendi
API anahtarını girer; anahtar tarayıcıda kalır ve yalnızca seçilen sağlayıcının adresine gönderilir (sitenin sunucusu
yoktur).

Durağan bir sitedir: düz ES modülleri ve Canvas 2D; çerçeve, npm ya da derleme adımı yoktur. Veriler yalnızca
Python standart kütüphanesini kullanan küçük bir boru hattıyla, API anahtarı gerektirmeyen kamu kaynaklarından
üretilir.

**Köken ve teşekkür.** turco.land, [Andrej Karpathy](https://karpathy.ai)'nin ABD için yaptığı
[usaciv](https://karpathy.ai/usaciv) projesinin Türkiye uyarlamasıdır. Harita motoru, çizimler, merceklerin, Şehir
görünümünün ve danışmanların tasarımı usaciv'den gelir; usaciv'in kaynak kodu
[usaciv-source.zip](https://karpathy.ai/usaciv/usaciv-source.zip) olarak yayımlanmıştır. Kod MIT lisanslıdır ve
özgün telif bildirimi [`LICENSE`](LICENSE)'ta korunur. Bu uyarlamadaki Türkiye verileri, metinler ve değişiklikler
bu deponun katkıcılarına aittir.

Bilerek yer verilmeyenler: seçimler ve siyaset, askerî konular, etnik köken, dil ve din. Başka ülkelerin toprakları
haritada adlandırılmaz.

## Çalıştırma

[uv](https://docs.astral.sh/uv/) ve Python 3.11 ya da üstü gerekir; başka bağımlılık yoktur.

```bash
git clone https://github.com/MaiStudioCO/turco.land.git
cd turco.land
```

```bash
uv run python -m pipeline all
```

```bash
uv run python -m pipeline serve        # http://127.0.0.1:8765
```

`all` kaynakları indirir (önbelleğe alınır), işler, `web/data/*.json` dosyalarını üretir ve sonunda veri denetimini
çalıştırır. `--offline` ağa hiç çıkmaz: her kaynağın önbellekteki en yeni tam sürümünü kullanır.

```bash
uv run python -m pipeline all --offline
```

Diğer komutlar: `fetch`, `process`, `build`, `check`, `list` (kaynaklar ve üreticiler).

## Yıllık güncelleme

Kaynakların çoğu yılda bir yenilenir; `uv run python -m pipeline all --force` hepsini yeniden indirir. TÜİK'in bazı
tabloları betiklere kapalıdır: bunlar yılda bir kez tarayıcıdan indirilip `data/manual/` altına konur. Hangi tablonun
nereden indirileceği ve dosyanın adı [`docs/MANUAL_DATA.md`](docs/MANUAL_DATA.md)'de yazılıdır. Eksik bir dosya boru
hattını durdurmaz: nereden indirileceğini yazar ve ona bağlı alanlar boş kalır.

Veri dosyalarının biçimi [`docs/DATA_CONTRACTS.md`](docs/DATA_CONTRACTS.md)'de, arayüzdeki terimler
[`docs/SOZLUK.md`](docs/SOZLUK.md)'de tanımlıdır.

## Yayımlama

Site **https://turco.land** adresinde yayımlanır. Vercel her güncellemede `vercel.json`'daki komutu
(`python3 -m pipeline package`) çalıştırır ve `dist/turco-land/` klasörünü yayımlar; ek bir kurulum gerekmez, çünkü
`web/data/` depoda hazırdır. Elle paket üretmek için:

```bash
uv run python -m pipeline package
```

`turco-land.zip` üretir: açıldığında `turco-land/` klasörüne çıkar, olduğu gibi yüklenebilir. Sitenin içinde kaynak kodun bir
kopyası (`turco-land-source.zip`) da vardır; uygulamadaki yardım ekranından indirilebilir. Geliştirici sayfaları
(`web/dev/`) kaynak koda girer, siteye girmez.

## Testler

```bash
uv run python -m unittest discover -s tests
```

JavaScript testleri Node ile çalışır (`node` komutu yoksa atlanır). Arayüz metinleri `web/js/i18n/tr.js`'tedir; bir
test, yayımlanan dosyalarda İngilizce metin kalmadığını denetler.

## Veri kaynakları

| Kaynak | Yayımlayan | Lisans |
|---|---|---|
| İl ve ilçelere göre nüfus (ADNKS) | Türkiye İstatistik Kurumu (TÜİK) | Kaynak gösterilerek |
| İl, yaş grubu ve cinsiyete göre nüfus (ADNKS) | TÜİK | Kaynak gösterilerek |
| Bitirilen eğitim durumuna ve cinsiyete göre nüfus | TÜİK | Kaynak gösterilerek |
| İkamet edilen ile göre nüfus kütüğüne kayıtlı olunan il | TÜİK | Kaynak gösterilerek |
| İller arası göç; Nüfus İstatistikleri Portalı (ortanca yaş, iç göç, hanehalkı) | TÜİK | Kaynak gösterilerek |
| Bölgesel gayrisafi yurt içi hasıla (cari fiyatlarla) | TÜİK | Kaynak gösterilerek |
| SGK İstatistik Yıllığı: sigortalılar ve iş yerleri | Sosyal Güvenlik Kurumu (SGK) | Kaynak gösterilerek |
| Üniversitelere göre öğrenci sayıları | Yükseköğretim Kurulu (YÖK) | Kaynak gösterilerek |
| Havalimanı istatistikleri | Devlet Hava Meydanları İşletmesi (DHMİ) | Kaynak gösterilerek |
| Liman başkanlıkları bazında yük elleçleme | Ulaştırma ve Altyapı Bakanlığı (UAB) | Kaynak gösterilerek |
| Millî parklar | Doğa Koruma ve Milli Parklar Genel Müdürlüğü (DKMP) | Kaynak gösterilerek |
| Son depremler | Afet ve Acil Durum Yönetimi Başkanlığı (AFAD) | Kaynak gösterilerek |
| İdari yapı: il ve ilçe adları (MEGSIS) | Tapu ve Kadastro Genel Müdürlüğü (TKGM) | Kaynak gösterilerek |
| Türkiye idari sınırları (COD-AB) | OCHA HDX (kaynak: Harita Genel Müdürlüğü) | CC BY-IGO |
| UNESCO Dünya Mirası Listesi | UNESCO Dünya Mirası Merkezi | CC BY-SA 3.0 IGO |
| ESA WorldCover 2021 (10 m arazi örtüsü) | Avrupa Uzay Ajansı (ESA) | CC BY 4.0 |
| Global Power Plant Database v1.3 | World Resources Institute (WRI) | CC BY 4.0 |
| ETOPO küresel yükselti modeli | NOAA | Kamu malı |
| Deprem kataloğu (M ≥ 4, 1900'den bugüne) | ABD Jeoloji Araştırmaları Kurumu (USGS) | Kamu malı |
| Natural Earth 1:10m (ülkeler, göller, akarsular, yollar, demir yolları) | Natural Earth | Kamu malı |

Her kaynağın sayfası, indirme tarihi, dosya boyutu ve SHA-256 özeti uygulamadaki Almanak'ın Kaynaklar sayfasındadır.

## Lisans

Kod MIT lisanslıdır (bkz. [`LICENSE`](LICENSE)). Proje, Andrej Karpathy'nin
[usaciv](https://karpathy.ai/usaciv) projesinden uyarlanmıştır; özgün telif satırı lisansta korunur. Veriler kendi
kaynaklarının lisanslarına tabidir (yukarıdaki tablo).
