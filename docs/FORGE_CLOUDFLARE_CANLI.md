# Forge Cloudflare canlı sunucu (F01.13) — çalışma kaydı

Dal: `forge-cloudflare-connection-lab` (birleştirilmedi). Canlı adres:
https://forge-f01-proxy.forge-8ebdafe353b8.workers.dev — Worker `forge-f01-proxy`, KV `forge-f01-jobs`.
Anahtarlar yalnız GitHub Secrets'ta (CLOUDFLARE_API_TOKEN, FORGE_ACCESS_TOKEN, KAGGLE_API_TOKEN, FORGE2026); değerleri hiçbir kayıtta yok.

## 2026-11-29 — anahtar biçimi kök nedeni, güvenlik sertleştirmesi

- **KÖK NEDEN (run 46232857766):** Worker yüklendi, ardından canlı yetki testi `UnicodeEncodeError: 'latin-1' codec can't encode character 'ğ'` ile durdu. `FORGE_ACCESS_TOKEN` bir Türkçe `ğ` içeriyor. HTTP başlıkları yalnız ASCII/Latin-1 taşır; bu anahtar hiçbir tarayıcıdan veya istemciden gönderilemez, yani canlı Worker'a yetkili erişim imkânsız. Çözüm: kullanıcı yalnız İngilizce harf ve rakamlardan oluşan (32–256 karakter) yeni bir `FORGE_ACCESS_TOKEN` kaydeder; dağıtım onu mevcut Worker'a yerinde aktarır (Worker ve KV silinmez, yeniden oluşturulmaz).
- **Canlı dış denetim (anahtarsız, bu oturumdan):** TLS 1.3, sertifika `CN=forge-8ebdafe353b8.workers.dev` (2027-02-27'ye kadar). Anahtarsız ve yanlış anahtarla `GET /v1/jobs/<id>`, `GET …/model`, `POST /v1/jobs`, `GET /`, `GET /v1/health`: hepsi **401**; yabancı Origin ile OPTIONS: **403**.
- **RED TEAM bulgusu:** düz `http://` isteği HTTPS'e yönlendirilmiyor, Worker cevap veriyordu (401) — yanlış yazılmış bir adres anahtarı açık metin gönderirdi. Düzeltme: Worker `http:` isteğini anahtarı okumadan 403 ile reddediyor.
- **Biçim koruması:** sunucu anahtarı biçim dışıysa Worker her isteğe 503 veriyor (sessiz 401 yerine, kapalı kalır); dağıtım betiği aynı kuralı ilk adımda denetliyor ve değeri göstermeden yalnız "ASCII dışı karakter var/yok, uzunluk uygun/değil" yazıyor.
- **KV eşzamanlılık (FACT CHECK):** KV'de işlem (transaction) yok ve konumlar arası tutarlılık ~60 sn'ye kadar gecikebilir. Ölçülen risk (test): aynı görselle 3 eşzamanlı istek görseli 2 kez yüklüyordu; durum yoklamaları aynı anda gelirse Kaggle'a iki kez gönderim mümkündü; farklı görsellerle eşzamanlı istekler `MAX_ACTIVE`'ı aşabiliyordu. Düzeltme: kabul ve gönderim adımlarında kısa talep kilidi (rastgele nonce, bekle, geri oku). Mutasyon: kilit kapatılınca test düşüyor (2 yükleme). Kalan risk: farklı Cloudflare konumlarından eşzamanlı istekler; `MAX_ACTIVE=1` ve gönderim öncesi Kaggle varlık denetimi ek koruma. Kesin çözüm adayı: Durable Object (ücretsiz plan uygunluğu doğrulanınca).
- **Salt okunur sağlık ucu `GET /v1/health`:** KV okunabilir mi, Kaggle'a ulaşılıyor mu, ücretli ölçekleme kapalı mı, sınırlar; hiçbir iş oluşturmaz ve başlatmaz. Cloudflare→Kaggle bağlantısını hesaplama başlatmadan uçtan uca doğrular.
- **Dağıtım (`deploy_live.py`):** yerinde güncelleme, sıfırdan farklı fiyatlı abonelikte hiçbir şey değiştirmeden durma, `MAX_ACTIVE=1`, `MAX_NEW_PER_DAY` elle 0–3 (varsayılan 0 = hesaplama yok), ardından 15 canlı denetim (yukarıdakiler + yetkili 404/415, sağlık, sınır 0'da geçerli görsele 429).
- Worker testleri: 7 → 13/13 (`verification/f01/worker_qa.mjs`).

## 2026-11-29 — editörün canlı API'ye bağlanması (yerel doğrulama)

- KÖK NEDEN: R70.34 editörünün diyaloğu (`kaggle_jobs.js`) `/v1/kaggle-jobs` ile `{id, status, message}` bekliyor; Worker `/v1/jobs` ve `state` kullanıyordu → editör canlı Worker'la konuşamazdı. Ayrıca Worker yalnız `ALLOWED_ORIGINS`'e izin veriyordu (boş) → telefondaki editörün her isteği 403 olurdu.
- Çözüm: Worker `/v1/kaggle-jobs` (oluştur, yokla, `/model`) yollarını editör biçiminde sunuyor (`rejected` → `error`, terminal); GLB yanıtında `Content-Length` var (editör bunu denetliyor). Worker editör sayfasını kendisi sunuyor (`GET /`, KV `site:editor`, anahtarsız ama `X-Frame-Options: DENY`, `nosniff`, `no-referrer`); sayfa ile API aynı origin olduğu için ek alan adı veya CORS ayarı gerekmiyor; yabancı origin hâlâ 403. Diyalog HTTPS'te sunucu alanını sayfanın kendi adresiyle dolduruyor.
- TEST: Worker testleri 15/15. Yeni `worker_editor_qa.mjs`: gerçek R70.34 editörü, telefon boyutunda (412×915, dokunmatik), Worker modülünün kendisinden sunuluyor; Kaggle tarafı yerel taklit (**gerçek hesaplama yok**). Sonuç: sayfa 200, sunucu alanı otomatik, yanlış anahtar 401 ve Türkçe nedeni diyalogda, doğru anahtarla 1 yükleme + 1 Kaggle gönderimi, 5 yoklama sonrası doğrulanmış GLB (58.498 üçgen) editöre aktarıldı ve çizildi, yatay taşma 0, JS hatası 0.
- Dağıtım editörü derleyip (`ai_import_patch.mjs` + `connected_patch.mjs`) KV'ye yüklüyor ve canlıda sayfanın 200 döndüğünü ve yüklenenle aynı SHA-256'yı taşıdığını denetliyor; editör protokolünde yanlış anahtar 401 / bilinmeyen iş 404.

## 2026-11-29 — gerçek secret üzerinde biçim denetimi (run 46233430338)

Onaylı çalışma CI'da Worker testlerini 13/13 geçti, sonra dağıtım betiği ilk adımda `ACCESS_TOKEN_FORMAT_INVALID … (non-ASCII characters present: yes; length in range: yes)` ile durdu: kök neden gerçek secret üzerinde doğrulandı, Cloudflare'de hiçbir şey değişmedi (Worker ve KV olduğu gibi). Anahtar değeri hiçbir yere yazılmadı. **Engel:** kullanıcı `FORGE_ACCESS_TOKEN`'ı yalnız İngilizce harf/rakamla (≥32) yenilemeli; sonraki dağıtım (son commit) onaylanınca yeni anahtarı mevcut Worker'a aktarır ve canlı denetimleri yapar.

## Ücretsiz kota ve ücret korumaları (durum)

| Katman | Koruma | Durum |
| --- | --- | --- |
| Cloudflare hesabı | Dağıtım her çalışmada abonelikleri okur; fiyatı 0 olmayan etkin abonelikte değişiklik yapmadan durur | run 46232857766: ücretli abonelik yok |
| Workers Free | Günlük istek sınırı aşılınca istekler hata verir; ücretli plan yokken faturalama yok | ücretli plan yok |
| KV Free | Günlük yazma/okuma sınırı aşılınca yazma hata verir | iş başına ~10–15 yazma; sınır 0–3 iş/gün |
| Kaggle | Yalnız CPU oturumu; ücretli ölçekleme açık/okunamaz ise iş başlamaz (hem kabulde hem gönderimden hemen önce) | sağlık ucu canlı doğrulayacak |
| Hugging Face | Yalnız ücretsiz ZeroGPU; kota reddi raporlanır, yeniden deneme döngüsü yok | 46232448465: kota reddi kaydedildi |

## 2026-11-29 — bağımsız canlı HTTPS denetimi ve RED TEAM

- Kullanıcının bildirdiği 99be324 tabanından dal 3 commit ilerideydi. Eski dağıtım yeniden yapılmadı. Önceki run 46232857766 gerçek iş kaydında Worker yüklendi, yeni işler kapalı, etkin ücretli abonelik bulunmadı; yetkili test UnicodeEncodeError ile durdu.
- Bu denetimde canlı HTTPS kök sayfası Forge Studio R70.34 editör içeriği döndürdü. Anahtarsız GET /v1/health, /v1/jobs/<64 sıfır>, /v1/jobs/<64 sıfır>/model ve /v1/kaggle-jobs/<64 sıfır> dört isteğin tamamı HTTP 401. Bunlar dış ağdan salt okunur kontrollerdir, gerçek üretim değildir. Canlı sürümün hash'i ve yetkili sağlık sonucu henüz doğrulanmadı. Önceki secret biçim hatası giderilmiş olabilir; mevcut secret değerini görmeden veya yeni CI çalışması olmadan doğrulanamaz.
- RED TEAM: KV nonce kilidi farklı veri merkezlerinde atomik değildir. Ayrıca Worker paidScaling() boş veya tanınmayan nesne için every() ile yanlışlıkla true verebilir; limit bağları yoksa MAX_ACTIVE=3 ve MAX_NEW_PER_DAY=10 varsayılanları güvenli değildir; submitting durumundan notebook listesinde görünmeme halinde dataset'e dönmek belirsiz gönderimi yeniden başlatabilir. Bunlar statik kod incelemesi bulgularıdır, canlı istismar testi yapılmadı. Üretim açılmadan önce doğrulanmış kota şeması, eksik/bozuk limitte sıfır kabul, belirsiz gönderimde tekrar göndermeme ve atomik kabul/gönderim kapısı gerekli.
- Cloudflare resmi belgeleri: https://developers.cloudflare.com/kv/platform/limits/ (Free: 100000 okuma/gün, 1000 yazma/gün, 1 GB depolama), https://developers.cloudflare.com/kv/concepts/how-kv-works/ (eventual consistency), https://developers.cloudflare.com/durable-objects/platform/pricing/ (Free SQLite Durable Objects mümkün; hesap uygunluğu ayrıca denetlenmeli). Mevcut KV korunmalı; atomik kilit için SQLite Durable Object değerlendirilmeli.
- Bu oturumda üretim etkinleştirilmedi, ücretli işlem veya dağıtım başlatılmadı, gerçek GLB üretilmedi, fiziksel telefon/görsel regresyon yapılmadı. F01.13 açık. Sonraki adım: GitHub Actions üzerinden güncel anahtar biçimi ve yetkili sağlık testi, hesap/kota kontrolü, atomik güvenlik düzeltmeleri ve regresyon; ancak sonra kontrollü gerçek üretim. F01 ana aşaması ve diğer dallar değiştirilmedi.

### Güncel kayıt düzeltmesi — run 46234385365

[Son dağıtım](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46234385365): SECRETS_PRESENT_AND_WELL_FORMED, NO_ACTIVE_NONZERO_SUBSCRIPTION, WORKER_UPDATED_IN_PLACE; MAX_NEW_PER_DAY=0; MAX_ACTIVE=1, EDITOR_PAGE_UPLOADED 4457904 bytes. Worker ve editör regresyon adımları başarılı (Kaggle double); gerçek hesaplama yapılmadı. GitHub runner'dan HTTPS kök sayfa ve yetkili/yetkisiz API istekleri 403; dış ağdan kök sayfa erişilebilir ve yetkisiz API 401. Farkın kök nedeni henüz bilinmiyor. Anahtarı yeniden isteme; biçimi doğrulandı. Üretim kapalı kalmalı.

[Salt okunur tanılama](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/commit/0fcd30c403005868cc8a187fb7aa69412f379ddd): iki User-Agent ile HTTPS kök, anahtarsız/yetkili sağlık GET; yönlendirme takip etmez, secret/ham yanıt yazmaz, durum ve sınırlı tanılama alanları kaydeder. Worker/KV değişikliği ve üretim yok. Tanılama CI sonucu henüz görülmedi.

### 2026-11-29 — Kaggle authentication, official CLI independent verification

Cloudflare read-only diagnostics [46234808982](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46234808982): default UA 403 HTML; named UA editor 200 (SHA256 matches deployment), no-key 401, authorized health 200, KV true, Kaggle reachable false, paid_scaling_off false, compute_enabled false. Subsequent direct quota tests [46235185525](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46235185525) attempts 1–3 and fresh workflow [46235806788](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46235806788) gave 401 unauthenticated; dataset listing HTTP 200 but private listing not verified. Official Kaggle CLI 2.2.5 [46235908414](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46235908414) using environment secret KAGGLE_API_TOKEN: token format passed, both kaggle quota and kaggle datasets list --mine exit 1 authentication required. This isolates the failure from Forge's raw HTTP implementation; exact reason Kaggle rejects this credential remains unknown. Next: verify account authentication via official OAuth or legacy credentials if available; never log secrets. Production stays disabled. No worker/KV replacement, paid operation, GPU allocation, model generation or physical device test performed in this check.
