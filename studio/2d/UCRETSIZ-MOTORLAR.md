# 17 Aralık 2026 • Ücretsiz motorların durumu

Bu liste ücretli abonelik/anahtar almadan doğrulanabilenler ile sınırlı.
“Bağdaştırıcı test edildi” aynı şey değildir “gerçek görüntü üretildi”.
Üçüncü taraf kuralları veya fiyatı değişirse tekrar resmi sayfayı kontrol et.

| Motor | Ücretsiz erişim ve çözünürlük | Canlı sonuç | Ticari kullanım / filigran |
| --- | --- | --- | --- |
| [Pollinations Classic](https://gen.pollinations.ai/llms.txt) | Anahtar yok; tek IP'de 45 sn / 1 görsel; 768×768 kutuya sığma; Sana | 512×512 portre, kart, kalkan gerçek; boş çerçeve isteği reddedildi. Kota durumunu sayısal API sağlamaz; Studio araç beklemesini gösterir. | Örneklerde görünür sağlayıcı filigranı. [Yardım](https://enter.pollinations.ai/help) model/çıktı haklarının ayrıca kontrolünü ister. |
| [HF Inference Providers](https://huggingface.co/docs/inference-providers/pricing) | Güncel Free planda aylık kredi yok. Token ve kredi gerekir; çözünürlük/model sağlayıcıya bağlı. | İstek yapılmadı; 0 TL modu için uygun değil. | Model ağırlığı ve çıktı sözleşmeleri ayrı. |
| [HF Spaces / ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu) | Girişsiz 2 GPU dk/gün; Free 5 dk/gün. Uygun Free hesaplar şartlı barındırabilir. [BFL demo](https://huggingface.co/spaces/black-forest-labs/FLUX.1-schnell) 256–2048 adım 32; kota ve kuyruk ayrıdır. | Aynı 512×512 tek denemede kuyruk sonucu hata verdi, görsel yok. Başkasının demosunu yedek sunucu olarak kullanmadık. | FLUX.1-schnell Apache-2.0 model; çalışmayan canlı çıktıda filigran gözlemi yok. |
| [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) | Workers Free: 10.000 neuron/gün. Paid hesap aşımı faturalar; Free hesabı/bağlamı teyit etmeden çağrı yok. | Worker yayınlanmadı, hesap planı doğrulanmadı. | Örneğin FLUX.1-schnell upstream Apache-2.0; barındırılan sonucu ve filigranı gözlemlemedik. Ayrıntı: CLOUDFLARE-TR.md. |
| [Google Colab](https://research.google.com/colaboratory/faq.html) | Ücretsiz kaynak ve GPU garantisi yok; dinamik limit. Kişisel kod hücreleri için defter; web hizmeti/tünel yok. | Defter hücreleri sözdizimi denetlendi, gerçek Colab GPU çalışmadı. | Kullanılan SDXL koşulları geçerli; görünmez filigran bağımlılıklara bağlı olabilir. |
| [Kaggle](https://www.kaggle.com/discussions/product-feedback/766456) | Ücretsiz notebook kaynakları, dışarıya görsel üretim hizmeti olarak kullanılmamalı. | Servis, köprü ve tünel kurulmadı. | Model lisansı ayrıca geçerli. |
| Yetkili özel ComfyUI / SDXL | Sahibinin donanımı, hazır model ve özel geçit gerekir. 2 MiB opt-in referans yolu var. | Sözleşme testleri, gerçek GPU olmadığı için üretim doğrulanmadı. | SDXL sınırlı OpenRAIL lisansı; kesin filigransız veya karakter tutarlılığı garantisi yok. |

Aynı Türkçe karşılaştırma seti Colab defterinde yer alır: portre, kart çerçevesi,
silah, büyü ve arena. Test sonucu çıkmayan bir motora kalite puanı verilmez.
