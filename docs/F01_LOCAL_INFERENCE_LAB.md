# F01 — yerel üretim hızlandırma laboratuvarı (30 Kasım 2026)
Kullanıcının isteği: Açık kaynak uygulamalardan işe yarar bileşenleri topla, yerel GPU/CPU yolunu dene; fiziksel telefon gerektiğinde bildir. F02'ye geçilmez. CANLI M2 ve kullanıcıya ait aktif Kaggle oturumu değiştirilmez.
- Local Dream: CC-BY-NC-4.0. Ticari hedef nedeniyle kaynak kodu alınmadı; bağımsız mimari referansı.
- Android Image to 3D Model / mobai-assist: Play mağazası açıklaması ve public TripoSR ONNX ağırlıkları bulundu; uygulamanın kaynak kodu/izinleri doğrulanmadı, APK sökülmedi.
- MNN Apache-2.0, ncnn BSD-3-Clause (üçüncü taraf istisnalar), TripoSR MIT ve Meshoptimizer MIT: kesin upstream commit ve gerçek lisans metinleri kaydedildi. Henüz runtime entegre edilmedi.
- Birinci deney: küçük gerçek TripoSR ONNX FP32 ve INT8 decoder dosyaları, immutable revision ve hash doğrulama; aynı giriş üzerinde CPU çıkarımı, boyut, zaman ve sayısal fark. Bu test geometri üretmez, telefon GPU'sunu doğrulamaz.
- Aday encoder yaklaşık 1,6 GB; ayrı WebGPU FP16 export yaklaşık 839 MB toplam. RAM kullanımını bilmeden telefona indirme/yükleme yok.
- Kapanış kapıları: encoder + decoder gerçek yeni fotoğraf, geçerli GLB, 6 açı, model kalitesi karşılaştırması, gerçek RAM/süre/sıcaklık ve Realme C55 GPU uyumluluğu. Sıradaki adım gerçek decoder raporuna göre encoder yolu; başarısız olursa resmi MIT TripoSR'dan kendi export.
- Canlı sistemde değişiklik/ücretli kaynak/üretim hakkı tüketimi yok. Bu ayrı dal üretim dalına birleştirilmeyecek.


## 30 Kasım — ilk decoder ve hafif encoder
CI 46351609007 başarılı: FP32 173545 bayt / 0.0496 ms, INT8 67693 bayt / 0.0842 ms (32 nokta, Linux x64 CPU, 2 thread). Density göreli L2 0.00164, renk 0.10850; kalite onayı yok. 1.678 GB encoder indirilmedi. Arm bağımsız mobil TripoSR denemesi 15.336 s raporluyor (Realme C55 ölçümü değil): https://developer.arm.com/community/arm-community-blogs/b/mobile-graphics-and-gaming-blog/posts/can-mobile-phones-generate-a-3d-object-at-game-runtime-in-unity-here-is-what-actually-happens . QtMeshEditor MIT INT8 encoder ~430 MB, decoder sözleşmesi açık: https://huggingface.co/fernandotonon/QtMeshEditor-triposr-onnx . Gerçek CC0 Saint George fotoğrafı ile 96³ tam çıkarım testi, GLB yeniden okuma, validator ve altı açı görseli eklendi. Arka plan temizleme bu deneyde yalnız alfa mevcutsa yapılır; kalite kabulü değil. Canlıya dokunulmadı.


## 30 Kasım — ilk tam INT8 üretim ve görsel ret
CI [46352005225](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46352005225) başarılı. Gerçek encoder 436065556 bayt; 16,77 sn Linux CPU (indirme hariç), 1754,8 MiB tepe RSS; 28874 üçgen, 578672 bayt, kapalı yüzey. Khronos 0 hata, 0 uyarı, 3 bufferView.target ipucu. Altı açı gerçek PNG'si insan tarafından değil, asistan tarafından görsel olarak incelendi: fotoğraf arka planı kutu duvarları/çatı oluşturuyor; kalite RED. [Orijinal çıktı](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46352005225/artifacts/15346239857). Aynı gerçek görsel ve aynı sabit model revizyonu, mevcut BiRefNet-lite ONNX otomatik alfa sistemi ile tekrar çalıştırılacak. Referans kesiti olmayan fotoğrafı otomatik maske olmadan üretime kabul etmiyoruz. Telefon ve GPU testi açık; canlı değiştirilmedi.

## Android çalışma zamanı uyumluluk kapısı
ONNX Runtime resmi mobil dokümanına göre INT8 için önce CPU EP denenir; NNAPI/XNNPACK desteklenmeyen operatörler nedeniyle bölünmüş yürütmede yavaşlayabilir. Kaynak: https://onnxruntime.ai/docs/tutorials/mobile/ ve https://onnxruntime.ai/docs/execution-providers/NNAPI-ExecutionProvider.html . Sabit INT8 encoder ve decoder üzerindeki gerçek operatör/dtype/opset listesi ve ORT mobil uyumluluk aracı raporu otomatik çıkarılır. Bu statik analizdir; fiziksel GPU testi veya hız garantisi değildir. Maske düzeltmesinin görsel kabulü ve telefon testi açık kalır.
