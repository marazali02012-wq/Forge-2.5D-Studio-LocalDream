# F01 kapalı devre HTTP A/B

Canlı servise bağlanmaz. İki örnek görüntüyü, gerçekten model üreten Forge özel CPU API'sinin yalnız `127.0.0.1` adresine bağlanan kopyasına gönderir. Dağıtım, bulut hesabı veya gerçek erişim anahtarı gerekmez.

Önce [CPU profil deneyindeki](../cpu-stage-lab/README.md) aynı sabit TripoSR, ağırlıklar, DINO/U2NetP ve CPU Python ortamını kur. Forge CPU API ve iskelet dosyaları için `91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd` kaynak ağacı gerekir. Yerel API, model süreci ve mesh kaynağı beklenen SHA-256 değilse A/B başlamaz. Çalışan sunucu dosyası değiştirilmez. Animasyon 26 kemik / 5 klip ve 8 MB sınırı, statik rota kemiksiz çıktı koşulunu korur.

```sh
python -m unittest -v test_http_ab
export PYTHONPATH=/path/to/TripoSR FORGE_MODEL_PATH=/path/to/checkpoint
export HF_HOME=/path/to/dino-cache U2NET_HOME=/path/to/u2netp-cache HF_HUB_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 FORGE_CPU_THREADS=4
cpu-venv/bin/python http_ab.py --api pinned/studio/cloud-ai/private_api.py \
  --archer fixtures/archer.png --teapot TripoSR/examples/teapot.png --out new-evidence > run.json
```

Aynı üç iş (okçu → demlik → okçu), aynı sırada ve tek müşteri kuyruğunda çalışır. Soğuk koşul her iş için ayrı API/çıkarım süreci; kalıcı koşulda tek API ve mevcut çıkarım süreci. `client_fifo_wait_s` yerel test kuyruğudur, Kaggle sağlayıcı sırası değildir. `post_to_headers_s` yükleme, model üretimi, gerekiyorsa iskelet ve cevabın ilk başlıklarını kapsar; iç aşamalar ikinci kez toplama eklenmez. Dosya aktarımı ve doğrulama/yerel yazım ayrıca ölçülür. İlk işin yüklemesi ısınmış sayılmaz. Test özel girdi kullanmaz. Diskte önceden kurulu ağırlıklarla ölçülür; bulut GPU veya barındırma maliyet kazancı iddia etmez.

## Editör denetimi

Canlı dala dokunmadan `8c04b72bdeb06e62c23447ed44f443716f0f2db4` sürümündeki editörü,
[canlı dal iş akışındaki](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/blob/8c04b72bdeb06e62c23447ed44f443716f0f2db4/.github/workflows/forge-cloudflare-deploy.yml) **yalnız derleme** komutlarıyla oluştur. Dağıtım adımını çalıştırma. Playwright 1.56.1 başsız Chromium ve gltf-validator 2.0.0-dev.3.10 ile:

```sh
node editor_http_result.mjs Forge_R70_34_Studio.html new-evidence/warm/2-archer.glb \
  new-evidence/warm/1-teapot.glb editor-evidence
```
