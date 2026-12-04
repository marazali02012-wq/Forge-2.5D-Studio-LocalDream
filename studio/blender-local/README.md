# Forge Studio · isteğe bağlı yerel Blender iş hattı

Linux x86-64 üzerinde **Blender 4.5.14 LTS** ile doğrulandı. Mevcut tarayıcı, TripoSR yöneticisi, kuyruk ve canlı uygulama değiştirilmez. Bu, yerel komut satırı girişidir; varsayılan üretim yolunun yerini almaz. Kurulumdan sonra Blender kotasız yerel çalışır. TripoSR ağırlıkları ve modeli ayrı yerel önkoşuldur.

## Blender kurulumu

[Blender 4.5 LTS](https://www.blender.org/releases/4-5/) · [arka planda Python/CLI](https://docs.blender.org/manual/en/4.5/advanced/command_line/index.html).

Linux x86-64 için [resmî paket](https://download.blender.org/release/Blender4.5/blender-4.5.14-linux-x64.tar.xz) ve [SHA-256 listesi](https://download.blender.org/release/Blender4.5/blender-4.5.14.sha256). Bu tur arşiv SHA-256 `9ba871ff2ecd36526b77432745980b7e6664ecd0c7ca11c48849073dcfe06da3` doğrulandı. Paketi izinli bir kullanıcı dizinine açın ve ikiliyi `--blender` ile seçin. `FORGE_BLENDER` ortam değişkeni de desteklenir. Kullanılan mevcut yerel TripoSR kurulumu: [local-hybrid](../local-hybrid/README.md).

```bash
# Yeni görselden gerçek TripoSR ve ardından statik Blender çıktısı.
python studio/blender-local/bridge.py reconstruct --runtime ./forge-runtime \
  --image ./ornek.png --device auto --uv --repair --views --output ./statik-sonuc

# Yalnız uygun insansı silüet: mevcut uyarlamalı 26 kemik/gerilme denetimi.
python studio/blender-local/bridge.py reconstruct --runtime ./forge-runtime \
  --image ./insansi.png --device auto --rig-humanoid --output ./animasyonlu-sonuc

# Blender, TripoSR ve servis gerektirmeyen parametrik model.
python studio/blender-local/bridge.py parametric --recipe aster-scout --views --output ./aster

# Uyumlu 26 kemikli FBX hareketini var olan GLB iskeletine ekle.
python studio/blender-local/bridge.py process --input ./hedef.glb \
  --motion-fbx ./hareket.fbx --output ./hareket-aktarimi
```

- Her işlem yeni sonuç dizininde çalışır, kaynak dosyayı değiştirmez. Başarısızlıkta geçici çıktı yayınlanmaz. GLB girdi gömülü varlık gerektirir. OBJ statiktir; basit doğrudan ana renk doku bağlantılarında PNG/JPEG ve MTL birlikte taşınır. Genel Blender düğüm ağlarını OBJ biçimi korumaz.
- Statik TripoSR koordinat ekseni örgünün kendisine uygulanır; rigli veya genel GLB'ye otomatik döndürme yapılmaz. `--uv` yalnız eksik UV katmanı ekler. `--repair` yalnız sıfıra yakın alanlı yüzeyleri kaldırır. İkisi de rigli/animasyonlu girdiyi değiştirmez. Yapay uzuv veya anamorfik yüz tamamlanması yok.
- FBX aktarımı aynı 26 kemik isimleri, hiyerarşi ve yakın dinlenme eklem konumları gerektirir. Mevcut hareketler korunur, eklenenler `fbx-…` görünür; uyumsuz model reddedilir. Rastgele Mixamo/KayKit veya başka iskeletlerin yeniden eşlenmesi henüz yok.
- TripoSR aygıt seçimi mevcut doğrulanmış çalışma yöneticisine, Blender görüntüleme Cycles cihaz taramasına bağlıdır. GPU yoksa CPU; açık hata olduğunda CPU görüntüleme alternatifi. Bu çalışmada yeni fiziksel GPU doğrulanmadı.
- Modüler robotlar bağımsız, stilize BPy üretimidir; fotoğraf kalitesi kabulü değildir. Fiziksel Android ve 10 ayrı fotoğraftan tam kalite kabulü açık. CLI modülü tarayıcıya yüklenmedi; ayrı Android boyutlu Chromium prova ekranı donanım testi değildir.
