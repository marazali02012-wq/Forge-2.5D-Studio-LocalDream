# Forge F01: yerel kaynak seçici

Çalışan API, dağıtım ve varsayılan konfigürasyon değişmez. Sadece yerel doğrulama için [HTTP laboratuvarını](../http-cache-lab/README.md) kur ve oradaki `apply_memory_candidate.py` dosyasını buraya kopyala. Kaynak ve checkpoint SHA değerleri sabittir.

Profil kuralları:
- Hız deneyi kapalıysa standart yükleyici ve en çok dört CPU iş parçacığı. Bilinen daha düşük affinity veya quota varsa onlar sınırlar.
- Hız için açık bayrak, operatörce doğrulanmış x86_64 Linux kaynak hiyerarşisi ve görülebilen sonlu sınırlar birlikte gerekir. Altı CPU, en az 5 GiB etkili bellek sınırı ve o anda en az 4 GiB hesaplanan boşluk. Bunlar laboratuvar güvenlik eşikleri, kapasite vaadi değildir.
- [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) için üyelik, bağlama ve görünür üst grupların daha dar sınırları kontrol edilir. `memory.high` da ihtiyatlı sınırdır; hard quota ile aynı değildir. Yok, tümü sınırsız, kapalı v2 hiyerarşi, v1, ayrıştırılamayan veya düşük kaynak hızlı profili açmaz. Görünmeyen üst kotalar uygulama içinden doğrulanmış sayılmaz.
- Bu yerel doğrulamada `--verified-host-hierarchy` kullanılmadı; gerçek hedef doğrulanmadı. Kontrollü dosya testinde sağlıklı hiyerarşi seçimi sadece politika kanıtıdır, RAM kotası altında üretim değildir.

```sh
python -m unittest -v test_resource_policy
export PYTHONPATH=/path/to/TripoSR:/path/to/http-cache-lab
export FORGE_MODEL_PATH=/path/to/checkpoint HF_HOME=/path/to/hf-cache U2NET_HOME=/path/to/masks
export HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1
python selector_http.py --api pinned/studio/cloud-ai/private_api.py --archer fixtures/archer.png \
  --teapot TripoSR/examples/teapot.png --reference ../http-cache-lab/results/real-http-ab.json --out default
# Yerel makinede kullanılabilir iki işlemci numarasıyla:
taskset -c 0,1 python selector_http.py --try-fast --api pinned/studio/cloud-ai/private_api.py \
  --archer fixtures/archer.png --teapot TripoSR/examples/teapot.png --reference ../http-cache-lab/results/real-http-ab.json --out two-cpu
```

Üçüncü koşuda normal affinity ile yalnız `--try-fast` verildi; doğrulanmış kaynak bütçesi olmadığı için standartta kaldı.
