# F01-H06/H10: tek komutla Linux yerel hazırlık ve ilk GLB

Yeni `pkg/launch.py` önce dört model varlığının SHA-256'sını, kurulum
sürümünü, yerel motor dosyalarını ve CPU Python bağımlılıklarını doğrular.
Gerçek CPU tensör işlemi ve libseccomp yüklemesi ön kontrolde çalışır.
Kurulum veya ön kontrol başarısızsa HTTP servisi açılmaz.
Var olan dizinin üzerine yazılmaz. Üretim işçisi ve varsayılanlar aynı.
Başlatıcı kurulu ortam için ağdan varlık indirmez; indirme yalnız açık
`--download-assets` kurulumu seçilirse çalışır.

### Daha önce hazırlanmış yerel Python ve varlıklarla

```bash
python3 pkg/launch.py --runtime ./forge-runtime --assets ./varliklar \
  --reuse-python /path/to/cpu/python --queue-directory ./forge-local-queue --low-memory
```

Aynı bilgisayarda tarayıcıda yazılan 127.0.0.1 adresini aç.
Sonraki başlatmada `--assets` ve `--reuse-python` parametrelerini kaldır.
Sunucu açmadan yalnız kontrol: `python3 pkg/launch.py --runtime ./forge-runtime --check-only`.
ZIP model ağırlıklarını ve bağımlılıkları içermez. Önkoşulları bilen kullanıcı,
ilk internetli kurulum için mevcut `runtime.py install --download-assets` yolunu
veya başlatıcıdaki eşdeğer seçeneği kullanabilir.

### Sınır

Debian 13 x86_64, temiz Forge kurulum dizini ve önceden hazır
CPU Python 3.11.18 ortamı. Boş işletim sistemine bağımlılık kurulumu
bu turda yeniden denenmedi. Fiziksel kullanıcı bilgisayarı, Android,
Windows, gerçek CUDA ve Hunyuan çıkarımı bu testin dışında.

Tekrar: `python3 -m unittest discover` (pkg altında).
Gerçek tarayıcı testi, yerel Chromium/Playwright/Khronos'un bulunduğu
ortamda `node pkg/first_launch_e2e.cjs <chromium> <varlıklar> <cpu-python> <turtle.jpg> <boş-kanıt-dizini>`.

### Doğrulanan sonuç

41/41 Python testi. Bozuk config SHA-256 ile kurulum reddedildi,
kurulum dizini oluşmadı ve HTTP açılmadı. Temiz dizine yerel varlıklarla
kurulum, CPU ön kontrolü ve ardından Chromium kuyruğundan gerçek GLB
tamamlandı. Düşük RAM yükleyicisi motor raporunda doğrulandı; tarayıcıda
51,12 saniyede indirilen kaplumbağa önceki GLB ile birebir, Khronos 0/0.
Dış tarayıcı HTTP isteği 0. Kontrol modu sonrası 4/4 varlık doğrulandı.
390 px gerçek arayüz ve birebir GLB'nin beş açısı gözle incelendi.

[Ham test sonucu](results.json)
