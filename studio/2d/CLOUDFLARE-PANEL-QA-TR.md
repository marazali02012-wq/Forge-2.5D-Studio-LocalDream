# Cloudflare Klein 4B · Arena Studio 2D özel test bağlantısı

Sadece ayrı 2D QA dalı. 3D, ana Studio, Pollinations, diğer sağlayıcılar, mevcut
Cloudflare Worker'ları ve Access ayarları değiştirilmez. Üretim varsayılan olarak
kapalıdır. Örnek verilerle testler gerçek model çağrısı değildir.

- Seçenek: **Cloudflare Klein 4B (yerel deneme)**. Yalnız 512×768, tek portre, tek
  manuel istek. Referans, tohum, otomatik yönlendirme ve ücretli alternatif yok.
- Çıktı orijinal baytlarla indirilir veya yerel galeriye kaydedilir. PNG/WebP
  dönüştürme ve fon silme bu sağlayıcı için kapalı; provenance korunur.
- Anahtar yalnız sunucu süreç değişkeninde olmalı. HTML, URL, şablon, Git
  veya sohbete yazılmaz. Uç nokta ve model sabittir; yönlendirme izlenmez,
  ağ/servis/kota hatasında yeniden istek yok.
- Dış dinleme ve HTTPS yayın origin'i yapılandırılmışsa Cloudflare test motoru
  çalışmaz. 2D sunucusunu yalnız kendi bilgisayarında kullan; dışarıya tünelleme.
- Free plan ve yeterli kota önce Cloudflare panelinde doğrulanmalı. Aşağıdaki
  değerler operatör teyididir, otomatik çevrimiçi fiyat/plan ölçümü değildir.
  0 TL için sağlayıcının gerçek **Workers Free** kota durdurması esas; ücretli
  plan veya ücretli motor kullanılmaz.
- Yerel sayaç aynı hesap ve UTC gününde başlatılan yalnız bir isteğe izin verir;
  aynı özel dizini ve hesabı kullan. Ağ sonucu belirsiz kalırsa bile tekrar yok.
  Bu, farklı makinelerin veya hesabın diğer tüketicilerinin kotasını ölçmez.

Gerekli sunucu değişkenleri (gerçek değerleri bu belgeye koyma):

| Değişken | Amaç |
|---|---|
| `FORGE_CF_QA_ENABLE=1` | Ayrı testin açıkça etkinleştirilmesi |
| `FORGE_CF_WORKERS_PLAN=free` | Gerçek hesapta Free teyidi |
| `FORGE_CF_FREE_VERIFIED_DATE` | Panel teyidinin UTC günü, YYYY-MM-DD |
| `FORGE_CF_FREE_NEURONS_LEFT` | Canlı kalan ücretsiz kota, en az 60 |
| `FORGE_CF_QA_LEDGER_DIR` | Yerel, mutlak, kalıcı, gerçek 0700 izinli özel dizin |
| `CLOUDFLARE_ACCOUNT_ID` | Teyit edilen Free hesabın kimliği |
| `CLOUDFLARE_API_TOKEN` | Yalnız Workers AI yetkili geçici sunucu anahtarı |

[Cloudflare model/512×768 REST biçimi](https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/),
[Free kota](https://developers.cloudflare.com/workers-ai/platform/pricing/) ve
[model ağırlık lisansı](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B).
Gerçek 512×768 dosya, çözünürlük, görünür filigran ve kart kalitesi görülmeden
varsayılan motora dönüştürülmez.
