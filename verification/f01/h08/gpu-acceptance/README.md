# H03/H08 — yerel CUDA ön kontrol ve üretim kabul aracı

Aracın giriş şartı ayrı, zaten kurulmuş bir CUDA destekli Python,
Forge'un Linux çalışma dizini, bir görsel ve yeni bir çıktı dizinidir.
İnterneti kullanmaz, sürücü ya da paket kurmaz ve cihazları değiştirmez.

```bash
python3 pkg/gpu_acceptance.py --runtime ./forge-runtime \
  --gpu-python /path/to/cuda-venv/bin/python --image ./turtle.jpg --output ./gpu-evidence
```

İlk test küçük gerçek CUDA hesabını, ardından zorunlu CUDA TripoSR
üretimini çalıştırır. CUDA yoksa kod 1 ile çıkar, sonuç klasörü ve GLB
yoktur. CPU çıktısı bu adımda geçemez. İlk adım gerçekten geçerse ikinci
ayrı süreçte yalnız CUDA görünürlüğünü kapatır ve otomatik seçimin CPU
ile gerçek GLB üretmesini ister. Çalışma raporu, aygıt, geometri, GLB
başlığı ve SHA kaydedilir. Bu ikinci adım **yazılımla gizleme** testidir;
GPU'nun fiziksel olarak kesildiği veya çıkarım anında donanım arızası
yaşandığı testi değildir. Khronos ve beş açı görsel incelemesi ayrıdır;
araç bunları kendiliğinden geçmiş saymaz.

**Gerçek bu tur:** Bulut Linux'ta CPU-only PyTorch 2.5.1+cpu, NVIDIA
aygıtı yok. Araç kod 1, GLB/sonuç dizini yok. Üç yeni kontrat testi
CPU'nun yanlış kabulü, rapor uyuşmazlığı ve görünür aygıt varken gizli
CPU testini reddetmeyi doğruladı; toplam 49 Python testi geçti.
Fiziksel CUDA çıkarımı ve kesinti testi açık, Hunyuan bu araca dahil değil.
[Gerçek donanımsız ret](no-cuda.json)
