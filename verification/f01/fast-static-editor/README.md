# F01: Hızlı statik, yalnız yerel deney

İsteğe bağlı R70.34 deneme ekranına **Hızlı statik** düğmesi ekler.
Mevcut TripoSG ve animasyonlu sunucu seçeneklerini değiştirmez.
Seçenek yalnız 127.0.0.1 üzerinden görünür. Ayrı sarmalayıcı yalnız
loopback üzerinde dinler; yerel ana bilgisayar, aynı köken ve
elle verilen erişim anahtarını gerektirir. Aynı anda tek iş üretir;
diğer başvuruyu sıraya biriktirmez. Anahtar HTML'de ve kayıtlı tarayıcı
ayarlarında yok. İnternete açılacak servis değildir.

## Kurulum ve test

Kanonik Forge CPU Python ortamı, yerel TripoSR kaynak, doğrulanmış
ağırlıklar, DINO ve U2NetP önbellekleri önceden hazır olmalı. Deney
sırasında ağdan model alınmaz. Yeterli RAM gerekir. Laboratuvar
kopyasının üretim fiyatı veya kullanılabilirlik garantisi yoktur.

```sh
# Kaynak kökünde, R70.34'ü repo derleme adımları ile oluştur.
node verification/f01/fast-static-editor/add-fast-mode.mjs \
   Forge_R70_34_Studio.html /tmp/Forge_FastStatic_Lab.html
# FORGE_MODEL_PATH, PYTHONPATH, HF_HOME, U2NET_HOME ortamı hazır olmalı.
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 FORGE_CPU_THREADS=4
export FORGE_API_TOKEN="$(python3 -c 'import secrets;print(secrets.token_hex(32))')"
cpu-venv/bin/python verification/f01/fast-static-editor/serve.py /tmp/Forge_FastStatic_Lab.html
```

Tarayıcı HTTP 127.0.0.1:8876 adresinden hızlı statik modu seçer.
Yayımdaki Forge'a veya kullanıcının telefonuna bağlanmaz.
TripoSG'ye göre eşit ayrıntı veya farklı girdilerde aynı hız iddiası yok.

## Doğrulanan akış

390×730 başsız Chromium: yayımdakiyle aynı R70.34 editör kaynağının
izole kopyası, Hızlı statik → gerçek çaydanlık görseli → işçi →
24,66 sn sonra hazır → editörde aç → gerçek GLB indir. 19.700 üçgen;
yeniden dışa aktarılan dosya Khronos 0 hata/0 uyarı. Eksik/yanlış
anahtar reddi, doğru anahtar sonrası alan temizliği ve sıfır dış
tarayıcı isteği doğrulandı. İlk ve son ekran görsel olarak denetlendi;
küçük yüzey pürüzleri mevcut. Fiziksel Android veya canlı Forge
üretim kabulü değil. Statik TripoSG canlı isteğe dokunulmadı.
