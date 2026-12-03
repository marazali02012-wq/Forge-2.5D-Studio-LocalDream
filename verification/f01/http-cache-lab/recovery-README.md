# Yerel F01 toparlanma doğrulaması

Yalnız testin kendisinin açtığı, **127.0.0.1** adresine bağlı Forge CPU sunucusunu kullanır. Sabit model/rig/API kaynakları değişmez. Daha önce gerçek HTTP deneyinde kullanılan örnek okçu ve demlik görselleri ile referans ölçüm JSON'u gerekir. Canlıya bağlanmaz.

1. Okçuyu gerçek CPU ile üret; animasyonlu GLB'nin sunucu SHA-256'sını ve yapısını doğrula.
2. Demlik yerel işini gerçek çıkarım sürecine teslim ettikten sonra yalnız bu testin kendi sıcak model alt sürecini kontrollü durdur. Arızalı istek GLB veya GLB hash'i taşımadan hata dönmeli, geçici iş klasörü kalmamalı.
3. Aynı API işlemi içinde yeni gerçek demlik işi yeni çıkarım işlemiyle soğuk üretmeli. Sonraki okçu aynı yeni işlemi sıcak kullanmalı.
4. Gerçek GLB'leri önceki A/B'nin SHA-256, iskelet ve üçgen verileriyle karşılaştır. İş klasörü, önbellek ve süreç sırası kontrolleri geçmezse başarılı sayma.

```sh
# CPU ortamı ve değişkenler için bu klasördeki README.md'ye bak.
cpu-venv/bin/python recovery_http.py --api pinned/studio/cloud-ai/private_api.py \
    --archer fixtures/archer.png --teapot TripoSR/examples/teapot.png \
    --reference results/real-http-ab.json --out recovery-evidence
node editor_http_result.mjs Forge_R70_34_Studio.html \
    recovery-evidence/03-archer-recovered.glb recovery-evidence/02-teapot-recovered.glb new-editor-evidence
```

`VmHWM` Linux alt işlemin tepe yerleşik belleğidir; ayrı rig işlemini, API veya bütün sistemin eş zamanlı tepesini ölçmez. Bu deney tek süreç arızasıyla sınırlıdır; bütün makine kaybı, dağıtım, kota ve üretim SLO'su değildir.
