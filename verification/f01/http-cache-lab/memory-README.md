# Forge F01 süreç ağacı bellek deneyi

Aynı sabit API `91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd`, TripoSR, ağırlık, 128 çözünürlük, CPU 4 iş parçacığı ve okçu–demlik–okçu dizisi. Yerel çevrimdışı kurulum için [HTTP deneyine](README.md) bak. Çalışan servisin kaynağını değiştirme. Yalnız tek kullanımlık kaynak kopyasında alternatif model yükleyiciyi üret.

```sh
# Bilinen yerel test ağırlığını kullan, rastgele checkpoint yükleme.
echo "429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee  ${FORGE_MODEL_PATH}/model.ckpt" | sha256sum -c
echo "74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62  ${FORGE_MODEL_PATH}/config.yaml" | sha256sum -c
cp -R pinned mmap-candidate
python apply_memory_candidate.py mmap-candidate/studio/cloud-ai/cpu_probe.py
python -m unittest -v test_memory_http
python memory_http.py --api pinned/studio/cloud-ai/private_api.py --archer fixtures/archer.png \
  --teapot TripoSR/examples/teapot.png --reference results/real-http-ab.json --out memory-baseline
python memory_http.py --arm mmap --api mmap-candidate/studio/cloud-ai/private_api.py --archer fixtures/archer.png \
  --teapot TripoSR/examples/teapot.png --reference results/real-http-ab.json --out memory-mmap
```

`Pss`, paylaşılan sayfaların orantılı payını sayar; `Rss` toplamı paylaşılan sayfaları birden fazla sayabilir. Anlık örnekler aynı hizmet süreci ağacından, çalışan kernelin `/proc` istatistiklerinden alınır. İşler sırasında örneklenmiş tepe, gerçek en yüksek anı kaçırabilir. Disk sayfa önbelleği, işletim sistemi, diğer süreçler ve konteyner belleğinin tamamı bu sayı değildir. Model CPU'da; iş hizmetin gerçek HTTP rotasına gönderilir. Tek sırada ölçüm, dağıtım veya üretim SLO'su değildir.
