# F01-H10: çevrimdışı, hazır kütüphanesiz Linux kurulumu

Bu yol CPython 3.11, Linux x86_64 ve sistemde `libseccomp2` /
`libgomp1` gerektirir. Kurulum yeni bir Python sanal ortamı oluşturur.
Önceki Python kütüphanelerini kullanmaz. PyPI ve PyTorch CPU paketleri
başka bir aşamada hazırlanmış yerel wheel klasöründen okunur.
ANTLR wheel'i resmî PyPI yayımlanmış kaynağından yerelde oluşturuldu.
54 wheel sürüm ve SHA-256 ile kilitli. Ağdan paket aramaz, eksik veya
farklı hash'li dosyada durur. `pip check` ile bağımlılıklar denetlenir.
Model varlıkları da mevcut bağımsız SHA listesiyle doğrulanır.
Standart internetli kurulum seçeneği değişmedi.

```bash
python3.11 pkg/launch.py --runtime ./forge-runtime --assets ./varliklar \
  --wheelhouse ./wheelhouse --check-only
python3.11 pkg/launch.py --runtime ./forge-runtime
```

İlk komut yalnız kurulum/ön kontrol yapar; ikinci komut yerel arayüzü
açar. Paket motor ağırlıklarını içermez. Önceden alınmış dört varlık
dosyası gerekli: `config.yaml`, `model.ckpt`, `u2netp.onnx`,
`dino-config.json`. Ağırlıkların ilk indirilmesi ayrı bir işlemdir.
Bu bir Windows, Android veya fiziksel CUDA kabulü değildir.

## Gerçek denetim

Debian 13 x86_64, CPython 3.11.18. Başlangıç Python'unda Torch yoktu.
Kurulum yeni dizine ve sistem kütüphanelerini içermeyen yeni venv'e yapıldı.
Linux çekirdeği kurulum sürecinin IPv4/IPv6 soketlerini engelledi;
54 yerel paket başarıyla kuruldu, `pip check` temiz ve dört model varlığı
doğrulandı. Bozuk wheel SHA-256 ve eksik wheel testleri kurulum yapmadı.
43 Python testi geçti. Yeni kurulumdan gerçek Chromium ile CPU üretimi,
57,32 sn ve Khronos 0/0, önceki kaplumbağa GLB SHA'sı birebir. Tarayıcı
dış HTTP isteği 0. Gerçek 390 px ekran ile aynı GLB'nin beş açısı incelendi.

[Tarayıcı sonucu](browser.json) · [Wheel SHA-256](wheel-sha256.txt)
