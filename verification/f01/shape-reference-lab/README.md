# Forge F01: yeni fotoğraf, yan/arka hacim, giriş ekseni

İki girdi The Metropolitan Museum of Art Open Access CC0, katalog 207699 ve 251268. [Veri politikası](https://www.metmuseum.org/policies/image-resources), dosyalar ve SHA-256 için `manifest.json`. Her örneğin yalnız `*-input.jpg` fotoğrafı üretime girer. Diğer fotoğraflar ayrı görsel referans; hiçbir hazır 3B model üretim çıktısı değildir.

[Önceki HTTP laboratuvarının](../http-cache-lab/README.md) sabit TripoSR, 128 CPU ve model kurulumu geçerli. Çevrimdışı yerel CPU ve gerçek Forge R70.34 editörü:

```sh
python shape_http.py --api pinned/studio/cloud-ai/private_api.py --bust source/bust-input.jpg \
 --horse source/horse-input.jpg --out baseline
python mesh_metrics.py baseline/bust.glb baseline/horse.glb > metrics.json
blender -b -t 2 --python render_shape.py -- baseline/bust.glb views/bust
blender -b -t 2 --python render_shape.py -- baseline/horse.glb views/horse
mkdir yup
for subject in bust horse; do python orient_static.py "baseline/$subject.glb" "yup/$subject.glb"; done
python -m unittest -v test_orient
node shape_editor.mjs Forge_R70_34_Studio.html baseline editor
node shape_editor.mjs Forge_R70_34_Studio.html yup yup-editor
```

Ortografik Blender görselleri kaynak mesh'in sabit ölçekli geometri incelemesidir; fotoğraflar kamera kalibrasyonu sağlamaz. Dikey eksen deneyi yalnız iki sabit hash'li statik model içindir; başka GLB, rigli model ve üretim hattında otomatik çalışmaz.
