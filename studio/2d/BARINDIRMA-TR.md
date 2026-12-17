# Telefon erişimi ve kalıcı sunucu

Telefon yalnız arayüzü açar. Bu denemedeki Tiny-SD, geçici geliştirme
bilgisayarında CPU ile çalıştı; 512×512 tek üretimde süreç tepe kullanımı yaklaşık
3,5 GiB RAM ve 6 CPU iş parçacığıydı. Gerçek Realme C55, mobil GPU veya 7/24
hizmet doğrulanmadı.

| Yol | Kalıcı hizmet ve 0 TL açısından durum |
| --- | --- |
| Mevcut yetkili bilgisayar / özel sunucu | Yerel Tiny-SD çalışır. Telefon için sunucu açık kalmalı, özel HTTPS ve erişim kontrolü olmalı. Donanım/elektrik örtülü maliyetlerdir. Bu geliştirme ortamı üretim sunucusu sayılmaz. |
| [Render Free](https://render.com/docs/free) | [Free işlem planı](https://render.com/docs/compute-plans) hafif Node panelini çalıştırabilir; 512 MB sınıfı RAM, 15 dk boşta uyku ve geçici disk model için yeterli değil. 750 saat aylık ortak kotaya göre 7/24 taahhüt yok; kart/hesap isteği veya ücretli plan seçilmedi. |
| [Cloudflare Workers Free + Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) | Öncelikli sonraki aday. İşçi içindeki AI bağlaması GPU’yu Cloudflare'a bırakır. Ayrı ve doğrulanmış Free hesapta günlük 10.000 ortak neuron; Paid plan aşımı ücretlendirir. Hesap/binding doğrulanmadan gerçek üretim çağrısı yok. |
| [HF ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu) | Uygun, doğrulanmış, 30 günden eski Free hesapta en fazla iki ayrı Space; 2 GPU dk/gün girişsiz, 5 dk/gün Free kullanıcı. Queue ve günlük kota nedeniyle sürekli sunucu garantisi değil; dışarıdan başkasının demo kotasına otomatik geçiş yok. |
| [Google Colab](https://research.google.com/colaboratory/faq.html) | Kişisel notebook ile denenebilir; kaynak ve süre değişir. Genel dışarıya açık sunucu değildir. Kaggle da ücretsiz üretim hizmeti olarak dışarıya açılmadı. |

[Cloudflare FLUX.2 klein 4B](https://developers.cloudflare.com/workers-ai/models/flux-2-klein-4b/)
ve [512×768'i kapsayan boyut aralığı](https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/)
bir sonraki canlı kontrol adayı. Birinci taraf ağırlıklar Apache-2.0
([model kartı](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B));
Cloudflare'daki gerçek çıktının görünür veya görünmez filigranı ölçülmedi.
Aynı lisansla karıştırılmaması gereken 9B ağırlıkları ayrı olabilir.
Model lisansı, girdi ve çıktı üzerindeki üçüncü taraf haklarını ortadan kaldırmaz.

Kabul: Free plan ve ücret sınırı görülür → yalnız 1 özgün test istemi → gerçek,
512×768 decoded görüntü + görünür filigran kontrolü → telefonda HTTPS üzerinden
indirip açma. Bunlar yapılmadan “mobilde yayında, ücretsiz ve filigransız” denmez.
