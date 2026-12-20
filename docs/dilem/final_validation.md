# Dilem · Final doğrulaması

19 Aralık 2026 · `dilem/final-validation` · fetch sonrası `origin/main` ve HEAD `520d4b9`.

**13 test geçti, 0 hata, 0 atlama.** Tam seed'de Dilem'in iki hedefi de tuttu. İstenen 20 sorgu ölçümünün tamamı 200 ms altında kaldı. Dört ekip tablosu M2 tahmininden farklı.

## PostgreSQL testleri

[Çalıştırma çıktısı](tests.txt) · [Yeni entegrasyon paketi](../../tests/dilem/test_wear_integration_postgres.py)

`TEST_DATABASE_URL=postgresql:///fivefits_dilem_test_fv219 .venv/bin/python -m unittest discover -s tests/dilem -v` komutu 2,212 saniyede tamamlandı. Testler kendi geçici veritabanında şemayı yeniden kurdu.

- 8 entegrasyon testi geçti. Gerçek Flask istekleri, PostgreSQL, `plans.create_usage_logs_for_wear` ve şemadaki T2 çalıştı. Kombinin üç parçası ve kullanım tarihleri birebir eşleşti. Wear, outfit'in occasion değerini aldı.
- Aynı kombin/gün ve ortak kıyafet/gün tekrarları 409 verdi. İki ayrı istemci aynı anda 1 ve 2 numaralı kombinleri gönderdiğinde tek wear ve üç usage kaldı (302 ve 409).
- Başkasının kombiniyle kayıt ve başkasının wear kaydını düzenleme/silme 403, taslak, arşiv ve pasif parça 409 verdi. Gelecek ve satın alma öncesi günler HTTP 400 verdi. Doğrudan usage güncellemelerinde T2 her ikisini WP409 ile reddetti.
- Kiritimati'de 20 Aralık, İstanbul'da 19 Aralık iken kayıt kabul edildi. Test, iki bölgenin aynı takvim gününde olduğu saatlerde yalnızca app_today referansını bir gün geri alır.
- Ayrı hata testinde gerçek fonksiyon üç usage yazdıktan sonra WP409 üretildi. İki tablonun tüm satırları başlangıç durumuna döndü. Not değişikliğinde diğer alanlar ve usage satırları korundu. Silme CASCADE ile bağlı usage satırlarını kaldırdı. Takvimde aynı plan Planned → Worn oldu.
- Mevcut 3 analytics ve 2 wear regresyonu geçti. Eski wear testleri ikame fonksiyonlar kullanıyor. Gerçek entegrasyon kanıtı yeni paketten geliyor.

## Tam ekip seed'i

[init_db ve tüm aşamalar](seed.txt) · [Denetim SQL'i](audit.sql) · [Sonuçlar](audit.txt)

| Tablo | M2 | Gerçek | Fark |
|---|---:|---:|---:|
| users | 50 | 50 | 0 |
| user_profiles | 50 | 50 | 0 |
| categories | 12 | 12 | 0 |
| occasions | 40 | 40 | 0 |
| clothing_items | 1000 | 975 | −25 |
| outfits | 300 | 281 | −19 |
| outfit_items | 1200 | 1112 | −88 |
| wardrobe_plans | 600 | 600 | 0 |
| wear_logs | 1500 | 1500 | 0 |
| item_usage_logs | 6000 | 6001 | +1 |

Tüm ekip fonksiyonları çalıştı. 13 demo occasion ve 13 demo wear tüm sütunlarıyla korundu. 27 occasion ve 1487 wear eklendi. Geçmiş planlarda aynı kombin ve tarih eşleşmesi Faker için 200/400, demo için 2/4 oldu.

19.12.2025–19.12.2026 aralığında yanlış occasion snapshot'ı, kayıt veya satın alma öncesi tarih, İstanbul ya da kullanıcı gününe göre gelecek tarih ve aynı kıyafet/gün çakışması bulunmadı. 1500 wear'in tamamı kapsandı. Beklenen ve gerçekleşen (wear_id, item_id, worn_date) satırları iki yönde EXCEPT ALL ile karşılaştırıldı. Eksik ve fazla satır sıfır. Tek pasif occasion 33, Faker kullanıcısı 44'e ait (rol user, 1 kombin, 4 wear).

## NFR-05

Önceki benchmark kanıtı repoda bulunamadı. [Ölçüm kodu](benchmark.py) · [Parametreler, SQL ve ham planlar](explain.txt)

Apple M4, 16 GiB, macOS 15.7.4, PostgreSQL 19.0 Homebrew, Europe/Istanbul. Tam seed sonrası ANALYZE çalıştırıldı. Uygulamadaki SQL sabitlerine psycopg2 ile kullanıcı kimliği bağlandı. CQ-02 tüm kategoriler, CQ-04 kullanıcı günü ve iki seçenek kapalı. 12, 40 ve 44 en çok wear kaydı olan üç kullanıcı.

| Kullanıcı | Kıyafet / kombin / wear | CQ-02 | CQ-04 | CQ-05 | CQ-10 günlük | CQ-10 aylık |
|---|---|---:|---:|---:|---:|---:|
| 2 demo | 5 / 2 / 6 | 2.679 | 0.773 | 0.704 | 0.073 | 0.268 |
| 12 | 28 / 10 / 80 | 1.552 | 0.530 | 0.835 | 0.321 | 0.188 |
| 40 | 28 / 10 / 76 | 1.221 | 0.520 | 0.820 | 0.374 | 0.218 |
| 44 | 22 / 10 / 73 | 1.196 | 0.376 | 0.680 | 0.268 | 0.163 |

Değerler EXPLAIN (ANALYZE, BUFFERS) Execution Time, ms. Her hücre tek çalıştırmadır. En yüksek süre 2,679 ms. Planlama, HTTP ve sayfa çizimi dahil değildir. M1'de ayrıca geçen gardırop filtreleri ve yük altında gecikme bu ölçümün dışında.

### Tekrar çalıştırma

Boş, yalnızca doğrulamaya ayrılmış bir veritabanı kullanın. init_db public şemasını siler. Bu çalışmada seed için fivefits_dilem_seed_fv219 kullanıldı. İki geçici veritabanı da sonrasında kaldırıldı. Kişisel wardrobe_planner kullanılmadı.

```sh
set -e
createdb fivefits_dilem_seed_fv219
export DATABASE_URL=postgresql:///fivefits_dilem_seed_fv219
.venv/bin/python -m scripts.init_db
psql -X -v ON_ERROR_STOP=1 "$DATABASE_URL" -c 'CREATE SCHEMA audit; CREATE TABLE audit.occasions AS TABLE occasions; CREATE TABLE audit.wear_logs AS TABLE wear_logs'
.venv/bin/python -m scripts.seed
psql -X -v ON_ERROR_STOP=1 "$DATABASE_URL" -f docs/dilem/audit.sql -c ANALYZE
PYTHONPATH=. .venv/bin/python docs/dilem/benchmark.py
```

## Dilem'in uygulama yolları

Tüm yolların başına `/occasions` gelir. View adları app/occasions.py içindedir.

| Yol | HTTP | View | FR | SQL işlemi |
|---|---|---|---|---|
| / | GET | index | FR-13 | SELECT global ve kişisel occasions |
| /global | GET | global_index | FR-13 | SELECT global occasions (admin) |
| /add | GET, POST | add | FR-13 | Form, ad kontrolü SELECT ve kişisel INSERT |
| /global/add | GET, POST | add_global | FR-13 | Form, ad kontrolü SELECT ve global INSERT |
| /&lt;occasion_id&gt;/edit | GET, POST | edit | FR-13 | SELECT ve UPDATE name, description |
| /&lt;occasion_id&gt;/{deactivate,reactivate,delete} | POST | change | FR-13 | SELECT FOR UPDATE, UPDATE is_active veya DELETE |
| /analytics | GET | analytics | FR-15 | CQ-05 SELECT, toplama ve sıralama |
| /wears | GET | wears | FR-14, FR-15 | Kombin seçimi ve CQ-10 günlük/aylık SELECT |
| /wears | POST | record_wear | FR-14 | SELECT FOR UPDATE, wear INSERT RETURNING, usage INSERT SELECT (FR-11), sonuç kontrolü |
| /wears/&lt;wear_id&gt;/{notes,delete} | POST | change_wear | FR-14 | SELECT FOR UPDATE, UPDATE notes veya DELETE ve CASCADE |

## Teslimde kalanlar

- Rapora eklenecek ekran görüntüleri repoda bulunamadı. FR-13 için kişisel ve admin global liste, ekleme/düzenleme ve pasifleştirme, FR-14 için wear formu, 409, not/silme, bağlı usage ve takvimde Worn, FR-15 için occasion analizi, günlük geçmiş ve aylık özet görüntüleri hazırlanmalı.
- Ekip M2 farklarını teslim raporunda belirtmeli. Hedefe uydurmak için üretim veya seed kodu değiştirilmedi. Dilem'in kontrollerinde açık hata kalmadı.
