# H08: Gerçek Tesla T4 ile normal Forge tarayıcı akışı

İncelenen Forge revizyonu: 2cc888f088edf50c16e5b1e76674587863cf2504.
Geçici özel GPU oturumu, üretim sunucusu değil. Orijinal iş akışı:
launch.py --gpu-python ile yerel kuyruğu aç, Chromium'da sabitlenmiş
TripoSR çaydanlık PNG'sini yükle, GLB'yi indir. Servis yalnız 127.0.0.1.
Ayrı gerçek CPU PyTorch, NVIDIA CUDA yorumlayıcısı ve dört model
varlığının SHA önkontrolü kullanıldı. Ortamda eksik dört Chromium
kitaplığı geçici test dizinine çıkarıldı; Forge kaynakları değiştirilmedi.

- Tarayıcı mesajı: “GLB indirildi. Aygıt: cuda:0.” Tarayıcı harici HTTP
  isteği yapmadı. Kuyrukta durum done, real=true, aygıt cuda:0; indirilen
  baytlar veritabanındaki gerçek iş çıktısıyla eşit.
- Tesla T4, 513.464 bayt; SHA-256
  56257133a75d0d0199b380c8d7b11bc05f7d299cf9b78b406227277d5cb99b2e.
  İlk bağımsız Tesla T4 motor çıktısıyla birebir. Bağımsız Khronos 0/0.
- Kuyrukta işçi süresi 95,18 sn. Başka ortamda çalıştırılan önceki CPU
  testine göre bu değerden bir hızlanma sonucu çıkarılamaz.
- Gerçek Chromium ekran görüntüsü ve Blender beş açı incelendi.
  Çaydanlık okunur, gövde/kapak pürüzleri önceki aynı modeldeki gibi.
  Bu yeni kalite iyileştirmesi değil. Fiziksel kesinti ve kalıcı GPU açık.
- Test için açılan geçici oturum kapatıldı; canlı sistem değiştirilmedi.

Özel not defterinden indirilen ham arşiv SHA-256:
05fd517217809bb720fe3d8e54bd400a4639440ade781c7a1d59607d28ebf4a1
