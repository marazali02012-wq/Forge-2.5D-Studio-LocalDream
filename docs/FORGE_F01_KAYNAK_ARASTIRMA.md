# F01 — kaynak ve entegrasyon araştırması (30 Kasım 2026)
## Sınırlar
Yalnız F01; ana dal/Cloudflare canlı ayarları değişmez, ücretli kaynak yok. Kaynak okuma entegrasyon başarısı değildir.
## Kaynaklar ve karar
- [Replica Test](https://github.com/Jakeschincariol/replica-skill/blob/main/replica-test/SKILL.md), [Diff](https://github.com/Jakeschincariol/replica-skill/blob/main/replica-diff/SKILL.md): kaynak talimatları GitHub üzerinden okundu; Forge akışları için mutlu/negatif senaryo, ekran görüntüsü ve regresyon yöntemi uygulanacak. Kurulum yapılmadı; yalnız kendi uygulamamızı test et.
- [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app): README ve package.json okundu. MIT kod, kendi varlıkları CC0. GLB iskelet ayarı ve animasyonlar; hazır klip retarget adayları. Tam otomatik kemik tahmini garantisi değil. Node 24 öneriliyor; yerel Node 22, GitHub DNS engeli nedeniyle indirme/kurulum olmadı.
- [SkinTokens](https://github.com/VAST-AI-Research/SkinTokens): resmi README okundu, en az 14 GB NVIDIA VRAM ve CUDA 12.1. [Demo](https://huggingface.co/spaces/VAST-AI/SkinTokens) aday; kota, gizlilik, lisans ve gerçek çıktı doğrulanmadan üretim sağlayıcısı değil. Kaggle T4 tek GPU kapasitesi yeterli olabilir ancak serbest VRAM, CUDA ve kuyruk test edilmedi.
- [UniRig](https://github.com/VAST-AI-Research/UniRig): Python 3.11/PyTorch, CUDA bağımlılıkları, kemik + skinning. Değişken iskelet 26 kemik eşleme ve deformasyon testine tabi. CPU yolu doğrulanmadı.
- [RTMLib](https://github.com/Tau-J/rtmlib): CPU/ONNX, Apache-2.0 kod. Model ağırlığı ve lisansı ayrı doğrulanacak. Mevcut 2B-3B aday yaklaşımı sürer.
- [Meshoptimizer](https://github.com/zeux/meshoptimizer): MIT, simplifyWithAttributes; UV/normal/renk ağırlıklı LOD adayı. 30k köşe ve mevcut kalite eşikleri korunacak.
- [libigl](https://libigl.github.io/libigl/tutorial/): BBW alternatifidir; hacim/tetrahedral ağ gereksinimi ve bağımlılık lisansları kontrol edilmeli.
- [Khronos glTF](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html), [Validator](https://github.com/KhronosGroup/glTF-Validator): doğrulama ve malzeme semantiği.
- [TripoSR](https://github.com/VAST-AI-Research/TripoSR): MIT; mevcut gerçek CPU yolunu koru.
- [TripoSG NOTICE](https://github.com/VAST-AI-Research/TripoSG/blob/main/NOTICE), [nested LICENSE](https://github.com/VAST-AI-Research/TripoSG/blob/main/triposg/LICENSE): kök MIT tek başına tüm bağımlılıkları kapsamaz. Tencent FlashVDM ülke/bölge ve kullanım kısıtları, BRIA RMBG ayrı lisansı. Ticari yayından önce hangi bileşenin kullanıldığı, ağırlıklar, coğrafi dağıtım ve bildirimler doğrulanmalı.
## Somut yeni bulgu: renk çarpımı (kalem 11)
forge_texture.py hem fotoğraf tabanlı baseColorTexture hem gerçek COLOR_0 yazıyor. glTF standardı COLOR_0'ı base color ile lineer çarpar; bu nedenle aynı rengin iki kez uygulanması riski var. Editör şu an köşe rengini gösterdiğinden sorun gözden kaçabilir.
Yerel NumPy sayısal test: sRGB [0.5,0.7,0.9] aynı rengin iki kez uygulanmasıyla [0.237,0.4853,0.8095] oldu; birim çarpan orijinal rengi korudu (2 assertion geçti). Bu GLB render testi değildir. Gerçek dosya üzerinde nötr ışıklandırma altında eski/yeni karşılaştırma gerekli.
Çözüm adayı: dokulu dışa aktarımda standart COLOR_0'ı kaldır; editör fallback'i ayrı öznitelik veya ayrı mobil GLB'den al. Önce regresyon testi; standart GLTFLoader ile doku görüntüleme, export, validator ve eski mobil GLB regresyonu. Mevcut üretim dosyaları henüz değiştirilmedi.
## Replica QA matrisi (açık)
- F01-H1: özgün resim > gerçek iş kimliği > doğrulanmış GLB > 6 açı > indirme.
- F01-E1: refresh/offline/yeniden bağlanma; iş kimliği korunur, çift iş oluşmaz.
- F01-N1: kota dolu/anahtar yok/bozuk GLB; güvenli ret; sahte hazır durumu yok.
- F01-T1: doku ve köşe rengi çarpımı; aynı ışıkta gerçek GLB karşılaştırması.
- F01-R1: gerçek karakter, 26 kemik + 5 klip, kemik ve ağırlık doğrulama; ekipman ve ayrı parçalar.
- F01-M1: fiziksel Realme C55 FPS, bellek, uzun çalışma, çökme. Tarayıcı emülasyonu yerine geçmez.
## Kanıt durumu
GitHub CI 46322174894 iş listesinde 7/7 success görüldü; gerçek canlı Cloudflare üretim kabulü değildir. Yerel ortamda numpy/scipy/trimesh/Playwright/Pillow/OpenCV mevcut; Blender CLI, rtmlib, onnxruntime, meshoptimizer Python paketi bulunmadı. GitHub doğrudan git ls-remote DNS hatası; connector ile kaynak belgeleri okunabildi. Yeni kaynakların kurulum/inference/animasyon entegrasyonu ve görsel test açık. 
