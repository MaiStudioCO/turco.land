# Elle indirilen veriler

TÜİK'in Veri Portalı tablolarını tarayıcıya hesap açmadan verir ama betiklere kapalıdır; SDMX arayüzü de SMS ile
doğrulanmış bir hesap ister. Bu proje bu engelleri aşmaya çalışmaz. Bunun yerine aşağıdaki birkaç tablo yılda bir
kez tarayıcıdan indirilip `data/manual/<kaynak>/` klasörlerine konur. Boru hattı bu dosyaları, internetten indirdiği
dosyalar gibi kaydeder: Almanak'ta sayfa adresi, indirme tarihi, boyut ve SHA-256 özetiyle, "elle indirildi" notuyla
görünürler.

Bir dosya eksikse `pipeline fetch` ve `pipeline process` durmaz: eksik dosyanın nereden indirileceğini ve nereye
konacağını yazar, ona bağlı alanlar boş (null) kalır.

## Her klasörde

```
data/manual/<kaynak>/
  manual.json      {"page": "<dosyanın indirildiği sayfa>", "downloaded": "YYYY-AA-GG", "files": {"<dosya>": "<açıklama>"}}
  <dosya>          tabloda verilen adla
```

## Dosyalar

İllere göre ortanca yaş artık TÜİK Nüfus İstatistikleri Portalı'ndan otomatik indirilir (`tuik_nip`).

TÜİK tabloları veri tarayıcısından (`databrowser2.tuik.gov.tr`) indirilir: tabloyu açın → sağ üstteki indirme
simgesi (**Dışa aktarma biçimini göster**) → **CSV** → *Dışa aktar*: **Veri setinin tamamı**, *Etiket formatı*:
**İkisi birden**, *Sütun ayırıcı*: **Noktalı virgül (;)** → **İNDİR**. Tarayıcının verdiği uzun dosya adını
aşağıdaki kısa adla değiştirin.

| Klasör | Tablo (portaldaki adı) | Sayfa | Dosya adı |
|---|---|---|---|
| `tuik_adnks_ilce` | İl ve İlçelere Göre İl/İlçe Merkezi, Belde/Köy Nüfusu | [DF_ADNKS_T22](https://veriportali.tuik.gov.tr/tr/databrowser/tuik/TR,DF_ADNKS_T22,1.1) | `DF_ADNKS_T22.csv` |
| `tuik_adnks_yas` | İl, Yaş Grubu ve Cinsiyete Göre Nüfus | [DF_ADNKS_T16](https://veriportali.tuik.gov.tr/tr/databrowser/tuik/TR,DF_ADNKS_T16,1.0) | `DF_ADNKS_T16.csv` |
| `tuik_kayitli_il` | İkamet edilen ile göre nüfus kütüğüne kayıtlı olunan il | [DF_ADNKS_T09](https://veriportali.tuik.gov.tr/tr/databrowser/tuik/TR,DF_ADNKS_T09,1.1) | `DF_ADNKS_T09.csv` |
| `tuik_egitim` | Bitirilen eğitim durumuna ve cinsiyete göre nüfus (İBBS-3) | [DF_ULUSAL_EGITIM_ISTATISTIK_BED_NUFUS](https://veriportali.tuik.gov.tr/tr/databrowser/tuik/TR,DF_ULUSAL_EGITIM_ISTATISTIK_BED_NUFUS,1.0) | `DF_ULUSAL_EGITIM_ISTATISTIK_BED_NUFUS.csv` |
| `tuik_il_gsyh` | Bölgesel gayrisafi yurt içi hasıla (cari fiyatlarla) | [UH_BH_GSYH_CARI](https://veriportali.tuik.gov.tr/tr/databrowser/tuik/TR,UH_BH_GSYH_CARI,1.0) | `UH_BH_GSYH_CARI.csv` |
| `yok_ogrenci` | Öğrenci İstatistikleri → Öğrenci Sayıları → Üniversite Bazında Öğrenci Sayıları; öğretim yılını seçin → Raporu Getir → Excel Çıktısı | [YÖK İstatistik](https://istatistik.yok.gov.tr/) | `ogrenci_universite.xls` |

Çok büyük bir tablonun "veri setinin tamamı" indirmesi tarayıcıda sessizce başarısız olabilir; o zaman *Dışa aktar*:
**Mevcut görselleştirme** ile yalnızca son yılı indirin ve bunu `manual.json`'daki açıklamaya yazın.

## Her yıl yenileme

1. TÜİK yeni ADNKS sonuçlarını (Şubat) ve il GSYH'sini (Kasım–Aralık) yayımladıktan sonra yukarıdaki tabloları yeniden
   indirin; YÖK sayıları her öğretim yılı başında güncellenir.
2. Dosyaları aynı adlarla klasörlerine koyun, `manual.json`'daki `downloaded` tarihini güncelleyin.
3. Çalıştırın:

   ```bash
   uv run python -m pipeline fetch tuik_adnks_ilce tuik_adnks_yas tuik_kayitli_il tuik_egitim tuik_il_gsyh yok_ogrenci
   uv run python -m pipeline all --offline
   ```

4. `check` çıktısında FAIL olmamalı. TÜİK bir tablonun sütunlarını değiştirdiyse ayrıştırıcı hata verir ve hangi
   sütunu bulamadığını yazar.
