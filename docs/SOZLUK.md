# Sözlük: oyun terimleri (gözden geçirilmiş öneri)

usaciv'in oyun kavramları için Türkiye sürümüne uyarlanmış Türkçe karşılıklar. Amaç sade, anlaşılır ve özgün bir oyun dili oluşturmaktır. Onaylanan terimler arayüzde, Almanak'ta ve veri dosyalarındaki kullanıcıya gösterilen metinlerde tutarlı biçimde kullanılır (`web/js/i18n/tr.js`, `pipeline/build/*` kural metinleri). Mevcut veri anahtarları bu sözlük nedeniyle değiştirilmez.

**Dil ilkeleri:** Arayüzde çağdaş Türkçe, oyun dünyasında yer yer karakterli ifadeler, Almanak'ta ise istatistiksel doğruluk esas alınır. Çok sözcüklü etiketlerde yalnızca ilk sözcük ve özel adlar büyük harfle başlar. Tekil ve çoğul kullanımlar bağlama göre değişebilir.

**Veri ilkesi:** Verimler oyun içi göstergelerdir; dayandıkları istatistiklerin birebir karşılığı değildir. Almanak'ta her göstergenin dayanak verisi, birimi, dönemi, kaynağı ve varsa dönüştürme yöntemi açıklanmalıdır. Bu çalışma yalnızca terminoloji önerisidir; veri ve rozet kuralları doğrulanmamış veya değiştirilmemiştir.

## Verimler (üst çubuk ve şehir sancakları)

| English | Türkçe öneri | not |
|---|---|---|
| Food | Gıda | Tarım, ormancılık ve balıkçılıkta sigortalı çalışan sayısına dayalı gösterge |
| Production | Üretim | Sanayi, inşaat, madencilik, enerjide çalışan sayısı |
| Gold | Altın | İl düzeyinde gayrisafi yurt içi hasıla (GSYH, ₺); servet veya nakit stoku değildir |
| Science | Bilim | Bilişim, mesleki-bilimsel, eğitim alanında çalışan sayısı |
| Culture | Kültür | Sanat, eğlence, konaklama, yiyecek hizmetlerinde çalışan sayısı |

## Danışmanlar (yan paneller)

| English | Türkçe öneri | unvan önerisi | not |
|---|---|---|---|
| Energy & Resources | Enerji ve kaynaklar | Enerji danışmanı | |
| Economy | Ekonomi | Ekonomi danışmanı | |
| People | Nüfus | Nüfus danışmanı | |
| Prosperity & Housing | Refah | Refah danışmanı | |
| Knowledge | Bilim ve eğitim | Bilim danışmanı | Yükseköğretim, üniversiteler ve bilim verimi. |
| Land | Coğrafya | Coğrafya danışmanı | | |
| Commerce | Ulaşım ve göç | Ulaşım ve göç danışmanı | usaciv'deki yük akışları yerine iller arası göç |
| Culture | Kültür | Kültür danışmanı | |
| (yeni) | Deprem | Deprem gözcüsü | AFAD ve USGS deprem kayıtları |
| Explorer | Veri kâşifi | Veri kâşifi | Verileri tablo ve saçılım grafikleriyle inceleme aracı |
| Military | — | — | Türkiye sürümünde yok |

## Arayüz

| English | Türkçe öneri | not |
|---|---|---|
| Almanac | Almanak | her sayının anlamı ve kaynağı |
| Lens | Mercek | haritayı bir veriyle boyayan görünüm |
| Legend | Harita anahtarı | Renk ve simgelerin anlamları; dar alanlarda “Lejant” da kullanılabilir |
| Share | Paylaş | |
| City View | Şehir görünümü | |
| Citizens | Şehir halkı | Şehir görünümünde; sayısal göstergelerde “Nüfus” kullanılır |
| District (city view) | Semt | idari "ilçe" ile karışmasın diye |
| State | İl | |
| County | İlçe | |
| Metro / city | Şehir | Haritadaki işaret il merkezini temsil eder; ilişkili istatistikler il geneline ait olabilir |
| Town | İlçe merkezi | 100.000 ve üzeri nüfuslu, hiçbir oyun içi şehrin parçası olmayan ilçeler; büyükşehirlerde ilçe toplam nüfusu kullanılır (yalnızca ad ve nüfus) |
| Wonder | Simge yer | UNESCO alanları, millî parklar ve üniversiteler |
| Resource | Kaynak | |
| Trade route | Göç akışı | |
| Fog (foreign land) | Harita sisi | Teknik ad; haritada etiket gösterilmez, komşu ülkeler adsız ve sisli kalır |

## Harita katmanları

| English | Türkçe öneri |
|---|---|
| Roads / Interstates | Otoyollar ve devlet yolları |
| Railroads | Demir yolları |
| Ports | Limanlar |
| Airports | Havalimanları |
| Wonders | Simge yerler |
| Trade routes | Göç akışları |
| Resources | Kaynaklar |
| Rivers | Akarsular |

## Arazi (world.json tabloları, şu an kullanılan taslak)

| English | Türkçe öneri |
|---|---|
| Land / Ocean / Coast / Lake | Kara / Açık deniz / Kıyı suları / Göl |
| Flat / Hills / Mountains / Peaks | Düzlük / Tepelik arazi / Dağlık arazi / Yüksek dağlar |
| Forest | Orman |
| Scrub & desert | Çalılık ve maki |
| Grassland | Bozkır ve otlak |
| Cropland | Tarım alanı |
| Wetland | Sulak alan |
| Urban | Yerleşim |
| Barren | Çıplak arazi |
| Ice & snow | Kar ve buz |

## Semt türleri (Şehir görünümü)

| English | Türkçe öneri | not |
|---|---|---|
| Campus | Kampüs | |
| Commercial hub | Çarşı | Oyun içi semt adı; resmî veri sınıflandırması değildir |
| Industrial zone | Sanayi bölgesi | OSB'leri çağrıştırır |
| Harbor | Liman | |
| Theater square | Sanat meydanı | |
| Entertainment complex | Eğlence ve turizm | |
| Aerodrome | Havalimanı | |
| Government plaza | Yönetim meydanı | Kamu yönetimi işlevini temsil eden semt |
| Aqueduct & dam | Su kemeri ve baraj | |
| Encampment | — | askerî; yok |

## Şehir rozetleri (başlangıç listesi)

| English | Türkçe öneri | not |
|---|---|---|
| Capital city | Başkent | yalnızca Ankara |
| Knowledge / Research city | Bilim şehri | |
| College town | Üniversite şehri | |
| Tech city | Teknoloji şehri | |
| Finance city | Finans şehri | |
| Factory town | Sanayi şehri | |
| Motor city | Otomotiv şehri | Bursa, Kocaeli |
| Steel town | Çelik şehri | Karabük, Zonguldak (Ereğli) |
| Coal town | Kömür şehri | Zonguldak |
| Refinery / Oil town | Rafineri şehri / Petrol şehri | Kocaeli, Batman |
| Port city | Liman şehri | |
| Arts / Media city | Sanat şehri / Medya şehri | |
| Resort city | Turizm şehri | Antalya, Muğla |
| Government town | Kamu şehri | 4/1-a kapsamındaki kamu yönetimi çalışanlarına dayalı rozet; memurları kapsamaz |
| Power town | Enerji şehri | |
| (yeni) | Tekstil şehri | Denizli, Uşak, Kahramanmaraş |
| (yeni) | Tarım şehri | |
| (yeni) | Maden şehri | |
| Casino city, Space city, Military town | — | Türkiye'de yok ya da kapsam dışı |

## Uygulama öncesi kontrol notları

- **İl ve şehir:** İl idari birimdir; şehir yerleşimdir. İl geneli verileri şehir merkezine aitmiş gibi sunulmamalıdır.
- **Göç akışı:** İller arası göçü gösteren temsilî bağlantıdır; gerçek ulaşım güzergâhı değildir.
- **Semt:** Oyun içi işlevsel bir bölgedir; gerçek mahalle veya ilçe sınırı değildir.
- **Simge yer:** Doğal ve kültürel alanları, ayrıca üniversiteleri kapsar.
- **Çalılık ve maki:** Kaynak sınıfı gerçekten çöl alanlarını içeriyorsa etiket bu kapsamı da yansıtmalıdır. Mevcut Türkiye uyarlaması şimdilik korunmuştur.
- **Bilim ve eğitim:** Bilim verimi yalnızca araştırmacıları değil, ilgili sektörlerdeki 4/1-a kapsamındaki çalışanları gösterir.
- **Şehir rozetleri:** Örnek iller ve mevcut eşikler korunmuştur. Rozetler resmî unvan değildir; yayımlanan kurallar ve kaynak veriler üzerinden atanmalıdır.
- **Danışmanlar:** Tarihî unvanlar istenirse karakter adı veya anlatı unsuru olarak kullanılabilir; işlevsel arayüz etiketleriyle karıştırılmamalıdır.

## Analitik terimler

| Kavram | Türkçe |
|---|---|
| Location quotient (LQ) | Uzmanlaşma katsayısı (teknik adı: konum katsayısı) |
| Employment / population | Sigortalı çalışanların nüfusa oranı (istihdam oranı değildir) |
| Population change | Nüfus değişimi |
| Net migration rate | Net göç hızı |
| Installed capacity | Kurulu güç |
| Land cover / land use | Arazi örtüsü / arazi kullanımı |
| Median age | Ortanca yaş |
| Scatter plot | Saçılım grafiği |
| Threshold | Eşik değer |
| Data vintage | Veri dönemi |

Rozet kapsamları kaynak kurallarıyla birlikte açıklanmalıdır: Çelik şehri ana metal sanayisini, Finans şehri gayrimenkulü de kapsayabilmektedir. Bu etiketler mevcut kurallar değiştirilmeden korunmuştur; daha dar adlandırma veya kural değişikliği ayrıca kararlaştırılmalıdır.
