# F01 GPU kaynak havuzu — 30 Kasım 2026
Bu araştırma hiçbir ücretli hizmet açmaz, GPU süresi ayırmaz, kullanıcı resmi yüklemez, kimlik bilgisi istemez. Demo/metadata erişimi gerçek GPU çıkarımı değildir. Üretimde otomatik fallback kapalı. Tek hesap kotası, şartlar, veri gizliliği ve gerçek test gerekir. Kotaları aşmak için hesap çoğaltma yok.
| Kaynak | Resmi kanıt | Karar |
|---|---|---|
| Kaggle | https://www.kaggle.com/docs/notebooks | Daha önce gerçek iki T4 aritmetik testi ve çıktı transferi doğrulandı; mevcut job/token tekrar değiştirilmiyor. Kota mevcut hesapta doğrulanmalı. |
| Modal | https://modal.com/pricing ; https://modal.com/docs/guide/budgets | Starter kredi $30/ay (teklif değişebilir). Net spend limit sıfır, kullanım limiti kredi içinde doğrulanmadan GPU job başlatma. Hesap/izin yok; aday. |
| Lightning AI | https://lightning.ai/docs/platform/build/ai-studio | 5 başlangıç kredisi, uygunluk halinde daha fazla; ücretsiz CPU Studio GPU değildir. Hesap ve quota şartı; aday. |
| Hugging Face ZeroGPU | https://huggingface.co/docs/hub/spaces-zerogpu ; https://huggingface.co/docs/hub/spaces-overview | Uygun ücretsiz kişisel hesaplarda 2 ZeroGPU Space; kota ve hesap uygunluğu doğrulanmalı; mevcut 403 çözülmedi. |
| Hugging Face community GPU grant | https://huggingface.co/docs/hub/main/en/spaces-gpus | Ücretsiz donanım başvurusu, onay garantisi yok. |
| ModelScope xGPU | https://www.modelscope.cn/posts/705?pid=704 ; https://www.modelscope.cn/docs/studios/xGPU | Ücretsiz paylaşımlı GPU; başvuru ve koşul/ülke/hesap uygunluğu doğrulanmalı. Aday. |
| Colab | https://research.google.com/colaboratory/intl/tr/faq.html | Yalnız etkileşimli geliştirme, ücretsiz kalıcı web sunucusu ELENDİ. |
| WebGPU | https://developer.chrome.com/docs/web-platform/webgpu/overview ; https://onnxruntime.ai/docs/tutorials/web/ep-webgpu.html | Chrome Android 12+ ARM cihazlarda destek, Mali-G52 gerçek cihazda bilinmiyor. Küçük GPU teşhis sayfası ve yazılım testleri; AI çıkarımı ayrı. |
| ncnn/MNN | https://github.com/Tencent/ncnn ; https://github.com/alibaba/MNN | Mevcut ARM CPU kesim kabul edildi; Vulkan/OpenCL gerçek donanım henüz yok. |
| Kalavai/GPUStack | https://github.com/kalavai-net/kalavai-client ; https://github.com/gpustack/gpustack | Kullanıcının izinli GPU'larını kümeler, bedava GPU üretmez. Fiziksel GPU yoksa kaynak olarak ELENDİ. |
| Bothy | https://github.com/hibbault/bothy | LLM API ağırlıklı, 3D iş desteği doğrulanmadı, güvenilmeyen kişilere kullanıcı görseli gönderilmez. Forge'a ALINMADI. |
| Resmi 3D demolar | https://huggingface.co/spaces/VAST-AI/TripoSG ; https://huggingface.co/spaces/tencent/Hunyuan3D-2.1 ; https://huggingface.co/spaces/stabilityai/stable-fast-3d | ZeroGPU durum etiketi var; API ve iş erişimi doğrulanmadı. Resmi TripoSR sayfası runtime error gösteriyor. Read-only probe; ücret/kota/mahremiyet/izin olmadan otomatik üretime bağlanmaz. |
## Uygulama
probe_gpu_sources.py sabit 5 Space için yalnız metadata ve API şeması GET eder, yönlendirme takip etmez, en çok 2 MB/15 sn, hata varsa iş başlatmaz. Gerçek GPU ya da API yetkisi iddia edilmez.
verification/f01/gpu-access.html: iki farklı sayısal giriş × iki tekrar, WebGPU compute 3x3 ortalama filtresi, CPU karşılaştırma ve JSON export; sadece diagnostik. Yazılım GPU ile fiziksel GPU ayrımı. Gerçek telefonda HTTPS adresinde çalıştırmak gerekir. CI software/disabled durumları, mobil viewport görseli. Yerel ortam DNS ve Chromium navigation ERR_BLOCKED_BY_ADMINISTRATOR nedeniyle yerel browser testi yapılamadı. CI sonuçları açık.
