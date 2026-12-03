# F01-H08: CUDA kabulünde TripoSR sürüm ön kontrolü

Gerçek Tesla T4 denemesinde CUDA hesabı geçti, fakat o ortamın
varsayılan Transformers yığını TripoSR ViT ağırlıklarıyla uyumsuz
anahtarlar bekledi. Bu, GPU yokluğu veya RAM hatası değildi.
Doğrulanmış Transformers 4.46.3, Tokenizers 0.20.3 ve Hugging Face Hub
0.26.5 kullanıldığında üretim tamamlandı (önceki gerçek test: 3f33cb5).

Kabul aracı, kullanılabilir CUDA saptandıktan sonra ve GLB üretimini
başlatmadan önce seçilen GPU Python'ının kurulu paket metadatasını
yalıtılmış bir alt süreçte okuyor. Sürüm yanlış, eksik veya okunamazsa
istenen sürümleri belirtiyor, üretim sürecini başlatmıyor ve sonuç klasörü
açmıyor. Ortama hiçbir şey kurmuyor. Bu kapı başka bir kombinasyonun
kesin uyumsuz olduğunu iddia etmez; yalnız kanıtlanmış kabul yığınını ister.

- `python -m unittest discover -q`: 51/51. Yeni kontroller ayrı gerçek
  Python sürecinde boş ve doldurulmuş test metadatasını okudu. CUDA
  görünürlüğü taklit edilen regresyonda yanlış veya okunamayan paketler
  üretim alt sürecini başlatmadı, sonuç klasörü oluşturmadı.
- Bulut Linux makinesindeki gerçek CPU PyTorch 2.5.1+cpu ile zorunlu GPU
  komutu kod 1 ile durdu; GLB/sonuç dizini oluşturulmadı.
- Model, editör, CPU yolu ve canlı servis değişmedi. Yeni görsel çıktı
  üretilmedi; önceki gerçek beş açı ve Khronos kanıtı
  [burada](../remote-t4/README.md). Bu kod için pozitif gerçek GPU
  çalıştırması ve fiziksel kesinti hâlâ açık. F02 başlatılmadı.
