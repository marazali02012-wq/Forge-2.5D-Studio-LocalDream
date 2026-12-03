# F01-H07: yerel işlerime yeniden bağlan

**Kök neden:** Önceki sürümde her süreç açılışında yeni imza anahtarı vardı.
SQLite işi saklasa da eski tarayıcı oturumunu yeni süreç tanımıyordu; arayüzde
eski iş listesini açacak bağımsız yol da yoktu.

**Değişiklik:** Yalnız isteğe bağlı kuyruk modunda imza anahtarı, Linux'ta
kullanıcıya ait 0700 özel dizinde 0600 dosya olarak atomik oluşturuluyor.
Anahtar HTTP yanıtına, günlük, GitHub veya ZIP'e dahil değil. Liste ve durum
iş sahibine bağlı; yalnız iş kimliği, durum ve zaman listeleniyor. Aynı tarayıcı
profili, adres/port ve kuyruk diziniyle Yerel işlerim bölümünden devam edilir.
Önceki sürümün geçici anahtarı taşınamaz. Çerez silinirse eski iş açılmaz.
Tamamlanan işler ve tarayıcı oturumu yaklaşık 24 saatlik kullanım içindir.

**Kapsam:** 127.0.0.1 ve tek işçi; kullanıcı PC'si, gerçek Android, fiziksel
CUDA, Hunyuan ve halka açık kapasite burada test edilmedi. Kontrollü SIGTERM
kapanışı aktif işi bitirir, bekleyen iş diskte kalır. Güç kaybı veya SIGKILL
sonrası yarım çıkarım devamı bu aşamada doğrulanmadı.

## Tekrarla

`pkg` altında `python3 -m unittest discover`. Gerçek tarayıcı ölçümü için
yerelde mevcut Playwright, Khronos gltf-validator ve Chromium'u kullan:

```bash
node pkg/browser_resume_e2e.cjs /path/to/chromium ./forge-runtime \
  ./teapot.jpg ./turtle.jpg ./evidence-dir
```

Kanıt dizinini önceden oluştur. Fotoğraflar Met CC0: [çaydanlık](https://www.metmuseum.org/art/collection/search/14358)
ve [kaplumbağa](https://www.metmuseum.org/art/collection/search/54293). Aynı girdiler ve beş açılı görsel
karşılaştırmaları kurulum ZIP'inde.

## Doğrulanmış sonuç

30/30 Python testi geçti. Gerçek Chromium testinde biri üretilen, diğeri sırada olan
iki iş vardı. Sayfa yenilemesinde sahipli iş geri göründü. Sekmeler kapatılıp servis
SIGTERM ile durduruldu; aynı porttan açılınca ilk iş hazırdı, ikinci iş
üretiliyordu. İki GLB de kendi profiliyle indirildi. Diğer profilin durum ve indirme
erişimi hem önce hem sonra HTTP 404 (8/8); tarayıcı dış HTTP isteği 0.
Kuyruksuz kaplumbağa tekrar üretildi. Üç gerçek GLB Khronos 0 hata / 0 uyarı,
önceki SHA-256'larıyla birebir. Masaüstü ve 390 px arayüz ile bu dosyaların
önceden alınmış beş açılı görselleri incelendi. Bu çalışma geometriyi değiştirmedi.

[Ham tarayıcı testi](results.json)
