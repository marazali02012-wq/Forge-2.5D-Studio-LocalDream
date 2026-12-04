# Tam ağırlık doğrulaması
Resmî sabit TripoSG revizyonunda BF16/FP16 varyant yok ve üç başlıkta tüm parametreler F32. Üç dosya disk-akış dönüşümünde tam LFS SHA-256 doğrulandı. Ham 7.946.488.460 → BF16 3.973.315.666 bayt; büyük F32 geçici dosya olmadan.

| Modül | BF16 bayt | BF16 SHA-256 |
|---|---:|---|
| DINOv2 | 608785808 | `eb79865620b5e8e63a7ca823da4c3dd38db1fbaca9d7685ce02c639f9213ec33` |
| Akış modeli | 2879168128 | `08d9d30b9f8f252f56e602fc834a495ad2728aee5d71648dc7b8949428711c73` |
| VAE | 485361730 | `4c3938e2d098576cc427875e4ebd78407eb989fb67744221650919585e1a4199` |

Altı dönüşüm testi geçti. Doğrulanmış ağırlıkla #50 orijinal stok maskesi üzerinde yalnız görüntü kodlayıcı: 4,64 sn (yükleme dahil), zirve RSS 948,5 MiB, sonlu BF16 [1,257,1024] çıktı. Bu bir GLB veya görsel kabul değildir. Tam boru yüklemesi ve gerçek CPU diffusion başladı; nihai çıktı ayrı kanıt gerektirir. Stok 5/50, F02 başlamadı.
