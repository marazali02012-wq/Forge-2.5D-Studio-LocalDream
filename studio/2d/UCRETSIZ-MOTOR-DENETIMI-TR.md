# Arena Studio · 0 TL 2D sağlayıcı denetimi

18 Aralık 2026, TSİ. Bu kayıt yeni motor açmaz ve mevcut sağlayıcıları değiştirmez.
Bir sağlayıcının web arayüzünde ücretsiz olması, ücretsiz ve izinli bir entegrasyon API'si olduğu anlamına gelmez.

| Sağlayıcı | Ücretsiz sınır ve API | Çıktı, haklar ve karar |
| --- | --- | --- |
| [Perchance](https://perchance.org/terms-of-service) | Web ücretsiz/sınırsız diye tanıtılıyor. Koşullar otomatik erişimi yasaklıyor; Studio API'si olarak kullanılmaz. | Perchance ticari çıktıya kısıtlama koymadığını belirtiyor. 512×768, filigran ve süre ölçülmedi. |
| [Aichance](https://www.aichance.org/ai-image-generator.html) | Ücretsiz web önizlemesi; web kotası net değil, izinli genel API doğrulanmadı. | Filigransız ve özel seçenekleri arayüzde belgeli, gerçek dosya tarayıcı zaman aşımı nedeniyle alınmadı. [Şartları](https://www.aichance.org/terms.html) model sağlayıcılarının koşullarına da bağlar. |
| [Raphael AI](https://raphael.app/pricing) | Web ücretsiz olabilir; genel API yok. | Ücretsiz çıktı filigranlı ve kişisel/ticari olmayan kullanım için. Tam 512×768, hız ve kalite ölçülmedi. |
| [Dezgo](https://dezgo.com/info/faq) | Web'de istek, çözünürlük ve adım sınırları. API, web ücretsiz katmanından ayrı ücretlendirilir. | Ticari kullanım seçilen model lisansına bağlı; en-boy seçimi tam piksel garantisi değil. |
| [AI Horde](https://haidra-org.github.io/AI-Horde/how-to/extended_image_frontend/) | Gönüllü GPU, izinli ücretsiz REST API. Sıra, kota ve boyut baskıya/işçi yeteneğine bağlı. 512×768 protokole uygun ama kabul garanti değil. | [Anonim protokol](https://aihorde.net/api/swagger.json), görsel ve istemin LAION ile paylaşılmasını kapatmaya izin vermiyor. Bu nedenle POST yok. Kayıtlı kullanımda paylaşma kapalı seçilmeli, yine gönüllü işçiye özel içerik gönderilmemeli. Model lisansı ayrı doğrulanmalı. |
| [ArtBot](https://github.com/daveschumaker/artbot-for-stable-diffusion) | Horde arayüzü, ayrı GPU veya kota değil; bağımsız etkinleştirme yok. | İlgili model ve Horde çıktı/işçi koşulları geçerli. |
| [Craiyon](https://www.craiyon.com/en/pricing) | Genel API yok; ücretsiz web. | Filigransızlık ücretli özellik; [ücretsiz ticari kullanım](https://www.craiyon.com/en/terms) atıf koşullu. Gerçek 512×768 ölçülmedi. |
| [Hugging Face](https://huggingface.co/docs/inference-providers/pricing) | Inference Providers Free hesabında ücretsiz kredi yok. [ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu) ayrı, girişli ücretsiz erişim 5 GPU dk/gün. | Resmî FLUX.1-schnell demo 512×768 seçebilir; önceki iki ücretsiz demo işinde görsel oluşmadı. Canlı süre ve dosya ölçülmedi. |
| [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) | Workers Free 10.000 nöron/gün, ücretsiz planda kota sonrası durur. Yetkili Free oturumu/bağlantısı doğrulanmadı. | [Phoenix](https://developers.cloudflare.com/workers-ai/models/phoenix-1.0/) boyut ayarları belgeli; model/sağlayıcı çıktı hakkı ayrıca doğrulanmalı. Gerçek çıktı, görünür işaret ve süre ölçülmedi. |

AI Horde'da salt okunur kapasite kontrolünde stable_diffusion için 4 aktif işçi listelendi.
Bir anda görülen 59 saniyelik tahmin, bizim üretim süremiz veya ortalama değildir.
Horde için tek 512×768 işe geçiş kapısı: izni olan API anahtarı ve paylaşmama tercihi,
sabit lisanslı model, 1 iş, otomatik küçültme ve otomatik tekrar kapalı.
Bu taramada ücret tahsil edilmedi.

## Kabul

Yalnız gerçek dosyaya dayan: decode, PNG/WebP boyutu/MIME, SHA-256, görünür filigran,
model hakkı, bir iş için kuyruk ile toplam süre, 96×144 kartta yüz/ekipman/siluet.
Tek sonuç ortalama diye raporlanmaz. Gerçek test ve kullanım hakkı kanıtı olmadan
Studio sağlayıcı listesine alınmaz.