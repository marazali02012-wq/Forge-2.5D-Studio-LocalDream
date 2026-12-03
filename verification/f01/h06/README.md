# F01-H06 — kullanıcının kendi bilgisayarı için yerel Forge bağlantısı
Bu ayrı, isteğe bağlı Linux masaüstü bağlantısıdır. Fotoğraf ve GLB makinenin 127.0.0.1 adresi dışına çıkmaz. Dış site, kimlik sağlayıcı, paylaşılan sunucu, telefon bağlantısı veya canlı Forge dağıtımı değildir. Sadece tek yerel üretim işi; çok kullanıcılı kuyruk H07.

## Kullanım
Kurulum ZIP'ini aç, Python 3.11+ ve Linux libseccomp2/libgomp1 önkoşullarını sağla. İlk kurulum ağırlık ve CPU paketlerini hazırlar. Sonraki üretim işçisi IP ağ erişimi kapalıdır.

```bash
python3 pkg/runtime.py install --runtime ./forge-runtime --download-assets
python3 pkg/local_link.py --runtime ./forge-runtime
```

Aynı bilgisayarın tarayıcısında **http://127.0.0.1:8765/** adresini aç, görseli seç ve GLB indir. Komutu Ctrl+C ile kapatabilirsin. CUDA ortamın varsa `--gpu-python /path/to/python` isteğe bağlıdır; bu seçenek GPU, sürücü veya CUDA bağımlılıkları yüklemez. Varlık klasörüyle ilk kurulum için pkg/README.md dosyasına bak. App kaynak dosyalarının tamamı aynı klasörde kalmalı.

## Kanıtın sınırı
Bu deney kullanıcının fiziksel bilgisayarında değil, Dot'un Linux bulut bilgisayarındaki iki ayrı süreçte (tarayıcı ve yerel sunucu). Yerel makine bağlantı yolu için aday. Fiziksel GPU, mobil Android, iki ayrı fiziksel cihaz üzerinden bağlantı, çok kullanıcı ve canlı değişiklik yok.

## Doğrulanan sonuç
- 5/5 sınır birim testi. Gerçek Chromium + gerçek yerel sunucu ile görsel yükleme, CPU üretimi ve tarayıcıdan GLB indirme. Çıktı H04/H05'in doğrulanmış CLI GLB'siyle **bayt düzeyinde aynı**, SHA-256 `3190969d2c89c427d3d49281043f877ae55f766ed67d370628cb1fa11ee670ae`. Bu yüzden mevcut beş açı kanıtı birebir aynı GLB'yi temsil eder. Khronos 0 hata ve 0 uyarı, dış HTTP isteği 0.
- Geçersiz Host, farklı Origin ve yanlış token HTTP 403; 20 MiB üstü HTTP 413, yanlış dosya türü 415. Tarayıcıdaki Türkçe başarı ekranı gözle incelendi; ekrandaki görsel kaynak fotoğraftır, GLB ayrı indirilir.
- Sonuç **yerel bağlantı adayı doğrulandı**. Kullanıcının fiziksel bilgisayarı bu oturuma bağlı değildi; kullanıcının kendi cihazı ve gerçek GPU doğrulaması açık.

[Özel Drive kurulum ZIP'i](https://drive.google.com/file/d/1mAnt69sOSIKDniglT2-mEukuz_YulqZj/view), geri indirme SHA-256 `d8091b980dbb0392f4075412838a570f9de8d69cbd96dc4dc976053ebddcca20`.
