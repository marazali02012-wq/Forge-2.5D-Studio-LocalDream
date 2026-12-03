# Forge F01: düşük bellek yükleyicisi + 6 CPU iş parçacığı

Yerel kapalı devre deney; canlı sunucuyu veya çalışan TripoSR kaynağını değiştirmez. [Süreç ağacı bütçe deneyini](../transformer-budget-lab/README.md) kur. Bu klasöre `prepare.py` ve bir önceki bütçe deneyinde belirtilen `prior_probe.py`, `prior_run.py`, `memory_http.py` dosyalarını, ayrıca `../http-cache-lab/apply_memory_candidate.py` dosyasını kopyala.

```sh
python prepare.py ../http-cache-lab/http_ab.py
python compose.py
# FORGE_MODEL_PATH sabit yerel model klasörü, PYTHONPATH yerel TripoSR olmalı.
printf '%s  %s\n' 429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee "$FORGE_MODEL_PATH/model.ckpt" | sha256sum -c
printf '%s  %s\n' 74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62 "$FORGE_MODEL_PATH/config.yaml" | sha256sum -c
for row in 'stock 4 a1' 'mmap 6 b1' 'mmap 6 b2' 'stock 4 a2'; do
 set -- $row
 python combo_run.py --arm "$1" --threads "$2" --api pinned/studio/cloud-ai/private_api.py \
  --archer fixtures/archer.png --teapot TripoSR/examples/teapot.png \
  --reference ../http-cache-lab/results/real-http-ab.json --out "$3" || exit
done
```

Kolların her birinde üç gerçek model, ayrı soğuk API ve 128 çözünürlük. Kabul eşiği: iki eşli kıyasta da en az %5 başlık gecikmesi ve %10 örneklenmiş PSS kazanımı, exact input/GLB ve önceki rig/klip bütçeleri. Worker CPU maliyeti ayrı bildirilir. 4 GiB kota uygulanmadı, kullanıcı gerçek cihazını veya canlı dağıtımı temsil etmez.
