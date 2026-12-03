# Forge F01: yerel CPU işlem aşamaları

Bu deney yalnız geçici kopyayı değiştirir. Forge kaynak `91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd`, TripoSR `107cefdc244c39106fa830359024f6a2f1c78871`, standart 128 ağ, erişilebilir doğru checkpoint ve DINO/U2NetP yerel önbelleği. [HTTP deneyinin CPU kurulumunu](../http-cache-lab/README.md) kullan. API / worker / cpu_probe üçlüsü sabit SHA-256 değilse başlamaz. TripoSR tarafına dosya yazmaz.

```sh
export PYTHONPATH="/path/to/TripoSR:/path/to/http-cache-lab"
export FORGE_MODEL_PATH=/path/to/checkpoint HF_HOME=/path/to/hf-cache U2NET_HOME=/path/to/masks
export HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1
python -m unittest -v test_profile
python profile_run.py --threads 4 --api pinned/studio/cloud-ai/private_api.py --archer fixtures/archer.png \
  --teapot TripoSR/examples/teapot.png --reference ../http-cache-lab/results/real-http-ab.json --out profile-4
python profile_run.py --threads 6 --api pinned/studio/cloud-ai/private_api.py --archer fixtures/archer.png \
  --teapot TripoSR/examples/teapot.png --reference ../http-cache-lab/results/real-http-ab.json --out profile-6
```

Görsel kodlama, Transformer, detokenization/triplane ve ağ çıkarma alt işlemde ölçülür. İç içe zamanları iki kez toplama. CPU iş parçacığı sayısı, kontrol sırası ve platform bilgisi rapora dahil edilmeli. Ölçüm API/kuyruk/işletim sistemi mimarisine genellenemez. Üretim sunucusuna bağlanma.
