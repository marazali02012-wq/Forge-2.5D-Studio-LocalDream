# F01 CPU aşama profili (çevrimdışı deney)

Bu klasör canlı servise bağlanmaz, Worker/üretim Python dosyalarını güncellemez.
`cpu_stage_profile.patch` yalnızca işin çektiği
`91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd:studio/cloud-ai/cpu_probe.py`
dosyasının geçici kopyasına uygulanır. Runner önce kaynak SHA-256'sını doğrular.
Model yürütme ve bütün geometri kabul kontrolleri aynı; sadece monoton saat
ölçümleri `lab_stage_seconds` alanına eklenir. İçe aktarma süresi
`generate_total` dahilinde değildir. A/B koşuları arka arkaya, ayrı işlemlerdedir.

Gereken sabit kaynaklar:
- TripoSR checkout `107cefdc244c39106fa830359024f6a2f1c78871`, Forge'un sabit `studio/torchmcubes.py` CPU yardımcı dosyası.
- Model `stabilityai/TripoSR@5b521936b01fbe1890f6f9baed0254ab6351c04a`: `config.yaml`, `model.ckpt`. DINO yapılandırması da indirilmiş olmalı.
- Forge'un bu sabit sürümdeki `studio/cloud-ai/space/requirements-cpu.txt`, Python 3.11, Torch 2.5.1 CPU, Torchvision 0.20.1 CPU. Opak giriş için U2NetP modeli `U2NET_HOME` altında.
- Yalnız hakkınız olan girişleri kullanın. Özel görüntü veya hizmet anahtarı gerekmez.

```sh
export HF_HOME=/your/cache HF_HUB_OFFLINE=1 U2NET_HOME=/your/mask-cache
python profile_smoke.py
bash run_cpu_stage_ab.sh pinned/cpu_probe.py TripoSR checkpoint input.png new-dir /path/to/venv/bin/python
```

Okçu: Forge `ae8d0f8:studio/cloud-ai/character_inputs.py` ile üretilen eski saydam **2D test girdisi**. Demlik: sabit TripoSR checkout'ındaki `examples/teapot.png` opak girdisi. Çıktılar gerçek TripoSR üretimidir; hazır model değildir. Kullanıcının özel test görseli bu yerel deneye dahil değildir.

`warm_stage_probe.py`: A→B→A sırasıyla aynı işlemde mevcut model önbelleğini deneyerek yeniden kullanım bayrağını, girdi kimliğini ve GLB SHA-256 eşitliğini kontrol eder. HTTP dinlemez, kuyruk veya depolama eklemez, canlı hizmet için bir değişiklik değildir.
