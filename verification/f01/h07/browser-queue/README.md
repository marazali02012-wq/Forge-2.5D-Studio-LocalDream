# F01-H07: aynı Linux bilgisayarda tarayıcıdan üretim sırası

Yerel arayüzde kuyruk yalnız yeni `--queue-directory` seçeneğiyle açılır.
Eski `/generate` yolu varsayılanda değişmeden kalır. Kuyruk modunda
farklı tarayıcı profilleri ayrı imzalı oturumlar alır. İş ekleme, durum ve
indirme aynı iş sahibine bağlıdır. Fotoğraf ve GLB yerel diskte kaldığı
için kuyruk dizini özel olmalıdır. Tek işçi seri üretir. Canlı sisteme
dağıtılmadı ve bu bir internet servisi değildir.

```bash
python3 pkg/local_link.py --runtime ./forge-runtime --queue-directory ./forge-local-queue
```

Aynı bilgisayarda http://127.0.0.1:8765/ üzerinden işlemi başlat.
Tamamlanana kadar sekmeyi kapatma. Oturumlar sunucu yeniden
başlatıldığında eski işleri açmaz; tamamlanan işler 24 saat civarında
tutulur. Tekli üretim için kuyruk seçeneğini verme.

## Denetim

- 29/29 hibrit Python testi. Yeni HTTP testi özellik eklenmeden önce eksik işlevle kırmızıydı.
- Gerçek Chromium testi: standart ve dar ekran profilleri, eşzamanlı iki başvuru,
  çapraz durum ve GLB erişimi reddi, gerçek TripoSR CPU, Khronos ve SHA-256.
- GLB içeriği değişmediyse önceki beş açı birebir aynı dosyayı temsil eder.
  Ekran görüntüleri üretim arayüzündeki kaynak fotoğrafı gösterir, 3D önizleme değildir.
- Fiziksel Android, kullanıcının fiziksel bilgisayarı, gerçek CUDA, Hunyuan üretimi
  ve halka açık kapasite bu denetimde test edilmedi.

## Tekrar çalıştırma

`pkg` altında `python3 -m unittest discover`. Uçtan uca test için
yerel Playwright, Chromium ve gltf-validator kurulumuyla:

```bash
node pkg/browser_queue_e2e.cjs /path/to/chromium ./forge-runtime \
  ./teapot.jpg ./turtle.jpg ./evidence-dir
```

Önce kanıt dizinini oluştur. Kaynaklar Met CC0 [çaydanlık](https://www.metmuseum.org/art/collection/search/14358)
ve [kaplumbağa](https://www.metmuseum.org/art/collection/search/54293).
Bu turdaki kaynak SHA-256: çaydanlık `76d144e2e6776d93c074e93e9a6402c7215464b9e7c802e50e510467ffe5b6b2`,
kaplumbağa `49c6d70b24859af16eee93d9a5c9a0f26e0576323019d2794f6a8ad6d037665e`.
Çaydanlık JPEG baytları önceki indirilen dosyadan farklı, ancak çıkan GLB SHA-256 öncekiyle birebir.

## Gerçek sonuç

İki iş aynı anda kabul edildi ve yaklaşık 94,76 saniyede iki gerçek CPU GLB indirildi.
Çapraz sahip durum/indirme erişimi hem önce hem sonra reddedildi (8/8 HTTP 404).
Aynı iki fotoğraf tekli modda da üretildi: kuyruk, tekli ve önceki F01 GLB'leri
bayt düzeyinde aynı. Dört dosyada Khronos 0 hata / 0 uyarı. Üretim sırasında
tarayıcıdan yerel uygulama dışına HTTP isteği çıkmadı. Masaüstü ve 390 px
arayüz kareleri ile bit özdeş beş açı görselleri Drive ZIP'inde.
Kanıt: [tarayıcı sonuçları](browser-results.json).
