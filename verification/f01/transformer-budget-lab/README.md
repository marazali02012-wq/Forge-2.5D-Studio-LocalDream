# Forge F01: Transformer iç süreleri ve işlem ağacı bütçesi

Yalnız yerel deney. [CPU aşama profili](../transformer-stage-lab/README.md) kurulumu ve sabit ağırlıklar gerekir. Önceki doğrulanmış profilden `profile_probe.py` ve `profile_run.py` dosyalarını deney klasöründe `prior_probe.py` ve `prior_run.py` olarak kopyala. HTTP klasöründeki `memory_http.py` dosyasını buraya kopyala. Sonra:

```sh
python prepare.py ../http-cache-lab/http_ab.py
python -m unittest -v test_budget
python budget_run.py --threads 4 --api pinned/studio/cloud-ai/private_api.py --archer fixtures/archer.png \
 --teapot TripoSR/examples/teapot.png --reference ../http-cache-lab/results/real-http-ab.json --out budget-4
python budget_run.py --threads 6 --api pinned/studio/cloud-ai/private_api.py --archer fixtures/archer.png \
 --teapot TripoSR/examples/teapot.png --reference ../http-cache-lab/results/real-http-ab.json --out budget-6
```

Yalnız geçici kopya üzerinde çalışır. Her işte 16 blok × 3 çakışmayan alt çağrı; normalizasyon, artık bağlantılar, araç gideri ve ölçülmeyen Transformer akışı kalan paya girer. API/çıkarım/rig dâhil Linux süreç ağacı örneklenir. RSS paylaşılan sayfaları tekrar sayabilir, PSS orantılıdır. Worker CPU-saniyesi kendi kullanıcı+sistem işlem saatidir, etkin iş parçacıklarını birlikte sayar; ayrı rig/API işlemlerini ve worker import anını kapsamaz. Bellek tepe örneklemesi tüm konteyner üst sınırı ve hard quota testi değildir.
