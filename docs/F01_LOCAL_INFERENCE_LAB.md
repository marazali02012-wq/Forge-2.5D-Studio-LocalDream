# F01 — yerel üretim hızlandırma laboratuvarı (30 Kasım 2026)
Kullanıcının isteği: Açık kaynak uygulamalardan işe yarar bileşenleri topla, yerel GPU/CPU yolunu dene; fiziksel telefon gerektiğinde bildir. F02'ye geçilmez. CANLI M2 ve kullanıcıya ait aktif Kaggle oturumu değiştirilmez.
- Local Dream: CC-BY-NC-4.0. Ticari hedef nedeniyle kaynak kodu alınmadı; bağımsız mimari referansı.
- Android Image to 3D Model / mobai-assist: Play mağazası açıklaması ve public TripoSR ONNX ağırlıkları bulundu; uygulamanın kaynak kodu/izinleri doğrulanmadı, APK sökülmedi.
- MNN Apache-2.0, ncnn BSD-3-Clause (üçüncü taraf istisnalar), TripoSR MIT ve Meshoptimizer MIT: kesin upstream commit ve gerçek lisans metinleri kaydedildi. Henüz runtime entegre edilmedi.
- Birinci deney: küçük gerçek TripoSR ONNX FP32 ve INT8 decoder dosyaları, immutable revision ve hash doğrulama; aynı giriş üzerinde CPU çıkarımı, boyut, zaman ve sayısal fark. Bu test geometri üretmez, telefon GPU'sunu doğrulamaz.
- Aday encoder yaklaşık 1,6 GB; ayrı WebGPU FP16 export yaklaşık 839 MB toplam. RAM kullanımını bilmeden telefona indirme/yükleme yok.
- Kapanış kapıları: encoder + decoder gerçek yeni fotoğraf, geçerli GLB, 6 açı, model kalitesi karşılaştırması, gerçek RAM/süre/sıcaklık ve Realme C55 GPU uyumluluğu. Sıradaki adım gerçek decoder raporuna göre encoder yolu; başarısız olursa resmi MIT TripoSR'dan kendi export.
- Canlı sistemde değişiklik/ücretli kaynak/üretim hakkı tüketimi yok. Bu ayrı dal üretim dalına birleştirilmeyecek.
