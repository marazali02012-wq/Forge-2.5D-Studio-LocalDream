# Cloudflare Workers AI — 2D üretim uygunluğu (17 Aralık 2026)

**Durum: araştırıldı; etkinleştirilmedi ve üretim yapılmadı.** Bu hesapta yetki veya Workers Free aboneliği doğrulanmadığından üretim çağrısı yapılmadı. Kullanıcıya alternatif motor hazır veya filigransız diye gösterilmemeli.

- [Workers AI fiyatları](https://developers.cloudflare.com/workers-ai/platform/pricing/): Free, hesap genelinde günde 10.000 neuron; sınır UTC 00:00'da yenilenir. Free'de kota bitince işlem durur. Workers Paid'de aynı ücretsiz dilimden sonra $0.011/1000 neuron ücret çıkar. Ücretli AI Gateway veya ön ödemeli kredi kullanılmamalı.
- [FLUX.1 schnell](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/): metinden görsel; sabit model kimliği `@cf/black-forest-labs/flux-1-schnell`. Sağlayıcı sayfası standart model için sıfır veri saklama bildiriyor; [veri politikası](https://developers.cloudflare.com/workers-ai/platform/data-usage/) istisnalardan söz eder. Filigran görünümü veya gömülü işareti resmi sayfadan doğrulanmadı; çıktı incelemesi gerekir. [Model üreticisi](https://huggingface.co/black-forest-labs/FLUX.1-schnell) Apache 2.0 altında ticari kullanımı belirtir; hizmet koşulları ve üçüncü taraf hakları ayrıca uygulanır.
- Güncel fiyat tablosundaki 4,8 neuron/512×512 karo ve 9,6 neuron/adım birleşimiyle, dört adımlı 512×512 üretim yaklaşık 43,2 neuron eder. Bu, başka kullanım yoksa hesap başına yaklaşık 231 görsel/gün **teorik üst sınırı**; ölçülmüş kapasite veya garanti değildir.
- [Cloudflare SDXL](https://developers.cloudflare.com/workers-ai/models/stable-diffusion-xl-base-1.0/) 20 Kasım 2026'da kullanım dışı olarak işaretlenmiş; ücretsiz fiyat etiketi kullanılabilirlik garantisi değildir.
- [Workers bağlaması](https://developers.cloudflare.com/workers-ai/configuration/bindings/) sunucu tarafı `env.AI.run`; [REST](https://developers.cloudflare.com/workers-ai/get-started/rest-api/) hesabı ve hizmete yetkili sunucu tokenı gerektirir. Doğrulanmış "yalnız ücretsiz" istek seçeneği bulunmadı. `FREE_ONLY=1` gibi yerel bir bayrak harcama güvencesi değildir. [Abonelik API'si](https://developers.cloudflare.com/api/accounts/subscriptions/methods/get/) var; belgelerden tek başına Workers Free'nin değişmez ve yarışsız şekilde doğrulanacağı bir sözleşme kanıtlanmadı.

## Etkinleştirme kapısı

1. Kullanıcıya ait izole Workers Free hesabı ve bu hesaba özgü izinli sunucu bağlaması doğrulanır. Ücretli hesaba geçişe izin verilmez; geçiş ihtimali korunamıyorsa motor kapalı kalır. Mevcut Arena Kart/Forge altyapısına veya ortak üretim hesabına işlem yapılmaz.
2. Gateway ve üçüncü taraf yönlendirme kapalı, model sunucu allowlist'inde sabit; istemciden URL/model kimliği olarak serbest dize alınmaz. Kimlik doğrulaması, sıkı istek sınırı, hata ayrıştırması ve zararlı dosya/yanıt denetimi korunur. Canlı anahtar istemci/depoya girmez.
3. Bir gerçek (özel olmayan sentetik istem) görsel, çözünürlük ve içerik kontrolü; günlük kullanım metriği ve abonelik durumunun ayrı doğrulanması. Yalnız bundan sonra bu belirli sağlayıcı/model için `available: true` ve `verifiedFree: true` yayımlanır. Kullanıcı telefonundan uçtan uca doğrulama ayrı kaydedilir.

## Otomatik alternatif sözleşmesi (henüz etkin değil)

- Alternatif, sadece açıkça isimlendirilmiş sağlayıcı/model için varsayılan kapalı, çalıştırma başına onay. İstem metninin ikinci sağlayıcıya aktarılacağı gösterilir.
- Sunucu sağlayıcı adaptörü **yalnız sağlayıcı işi kabul etmeden kota nedeniyle reddettiği doğrulanırsa** HTTP 429 + makine kodu `QUOTA_EXHAUSTED_PRE_ACCEPTANCE` verir. [Cloudflare hata kodu](https://developers.cloudflare.com/workers-ai/platform/errors/) 3036 bu anlamdadır; 3040 (kapasite), yerel hız sınırı, genel/kimliği belirsiz 429 alternatif sebebi değildir.
- Referans görsel varsa otomatik geçiş yok. İzinli alternatifin tam çözünürlük/seed yetenekleri eşleşmiyorsa yok; sessiz kırpma, seed kaybetme veya ölçü değiştirme yok.
- Alternatifte en çok bir deneme; hiçbir döngü/zincir yok. Yetki/ödeme hatası, ağ kopması, zaman aşımı, iptal, sağlayıcı kabulü belirsiz hata, uygunsuz içerik veya başarısız decode asla geçiş tetiklemez. Özel içeriği yollama onayı başka motora taşınmaz.
