# Kalite denetimi • 17 Aralık 2026

## Gerçek ve kontrollü dil karşılaştırması

Model: [Segmind Tiny-SD](https://huggingface.co/segmind/tiny-sd), revizyon
`cad0bd7495fa6c4bcca01b19a723dc91627fe84f`. SD 1.x ailesinde, Realistic Vision
V4.0'dan İngilizce LAION-art-EN ile damıtılmış, 512px eğitim.
Yerel safetensors tensor boyutlarından sayım: UNet 323.384.964, CLIP 123.060.480,
VAE 83.653.863; toplam **530.099.307** tensor elemanı (yaklaşık 530 milyon).
Bu işlem Cloudflare veya telefonda değil, geçici geliştirme bilgisayarının CPU'sunda
yapıldı; bu bilgisayar kalıcı üretim sunucusu değildir.

| Ayar | Değer |
| --- | --- |
| Model, revizyon | Tiny-SD; aynı ağırlıklar; özgün format ve eşdeğer safetensors |
| Boyut, seed | 512×512, 83511 |
| Sampler | DPM++ Multistep, 2. derece, midpoint, linspace, Karras kapalı |
| Adım / CFG | 12 / 7,5 |
| Negatif komut | text, lettering, watermark, blurry, extra limbs |
| Cihaz | PyTorch 2.6 CPU FP32, 6 iş parçacığı |
| Türkçe | 39,863 sn, 74 token; genç bir portre, nehir muhafızı değil |
| Anlamı koruyan İngilizce | 40,702 sn (+2,081 sn yükleme), 40 token, süreç tepe RSS 3.587,9 MiB |
| İngilizce görsel kararı | Yaşlı sakallı muhafız ve turkuaz kapüşon var. Nehir görünmüyor; yuvarlak bronz parça kalkan olarak belirsiz. Konsept kullanılabilir, bitmiş kart görseli değil. |

Bu çiftte Türkçe komut kırpılmadı (bağlam 77 token). Sonuç, modelin İngilizceye
duyarlılığının önemli olduğunu gösterir, ancak İngilizceyle bile sahne öğeleri eksik:
**hem dil, hem model kapasitesi/stil eğitimi etkili.** Tek seed değişmeden test
edildiği için evrensel başarı oranı çıkarılmaz. Sampler/CFG/step değişikliği dil
karşılaştırmasına dahil edilmedi; aynı ayarları korumak bu testin amacıdır.

[CompVis SD 1.5 mimarisi](https://github.com/CompVis/stable-diffusion) için
UNet yaklaşık 860M, metin kodlayıcı yaklaşık 123M; Tiny-SD'nin UNet'i yaklaşık
%62 daha küçük. SDXL ve FLUX kalite karşılaştırması aynı promptla canlı
çalıştırılmadı; sadece model belgeleri değerlendirildi. Bir modelin lisansı
çıktıdaki üçüncü taraf telifini veya ticari kullanımın koşulsuz olduğunu göstermez.

Panel, Türkçe metni korur; İngilizceyi seçen kullanıcı gönderilecek metni önceden
görüp düzenleyebilir. Bu dalda otomatik çeviri motoru çalıştırıldığı iddia edilmez.
Beş çift dilli örnek, doğrulanmış üretim çıktıları değildir.

Kalite RED bulguları (gerçek 512×512 CPU çıktısı, Türkçe test): çerçeve ve asa
yerine portre, buz efekti yerine tatlı, savaş alanı yerine oyuncak araç.
Şeffaf çerçeve/çıkartma, hizası garanti sprite sheet ve yayın kalitesinde tüm
kategoriler kanıtlanmadı. Yalnız doğru öğeleri ve lisansı doğrulanan çıktı oyuna girer.

## 512×768 ve gerçek panel testi

512×768 İngilizce savaşçı (aynı seed 83511, 12 adım, DPM++ ve CFG 7,5)
gerçek PNG: 651.589 bayt, 70,570 sn (+2,296 sn yükleme), süreç tepe RSS
4.133,5 MiB. Gece, zırh, su ve turkuaz pelerin okunuyor; ama açık yüz ve
göğüs üstü yerine tüm boy ve gölgede miğfer, kalkan belirsiz. **Kart portresi
kabulü değil.** Bu tek çalışma çevrimdışı kalite denemesidir; Tiny-SD paneli
256–512 px kenar sınırını koruyor.

Ayrı gerçek panel testi: mobil 390 px Chromium emülasyonunda yerel CPU ile
256×256 PNG oluşturuldu, galeri açıldı ve PNG düğmesi 93.252 bayt dosya
indirdi (23,432 sn, HTTP 200). Fiziksel Android ya da 512×768 HTTPS üretimi
kanıtlanmadı. Mevcut 3D editörüne dosya değişikliği yapılmadı; hizmet
yayında değil.
