# Forge F01: yalnız yoğunluk grid deneyi

Üretim koduna aktarılmaz. TripoSR `107cefdc244c39106fa830359024f6a2f1c78871` kontrollü kopyasına [sabit kaynak yamayı](apply_density_candidate.py) uygula. Yalnız çözünürlük 128 ve `FORGE_EXPERIMENT_DENSITY_ONLY=1` iken hacim yoğunluğu sorgusunun kullanılmayan renk çıktısı tutulmaz; dekoder ağının ağırlıkları, yoğunluk, marching cubes, GLB köşe renklendirme sorgusu ve tepe sırası değişmez. 192/256 ve renk/çizim çağrıları eski yolda. Varsayılan kapalı.

Aynı küçük, yerel HTTP ve CPU ortamını kur. Pinned checkpoint ve ön işlem için [mevcut CPU bellek deneyine](../http-cache-lab/memory-README.md) bak. Bağlantıyı kapatıp aynı `cpu_probe.py` ve `private_api.py` dosyalarıyla çalıştır.

```sh
cp -R TripoSR TripoSR-candidate
python apply_density_candidate.py TripoSR-candidate
export PYTHONPATH="$PWD/TripoSR-candidate:$PWD/pinned/studio/cloud-ai"
python test_density.py -v
FORGE_EXPERIMENT_DENSITY_ONLY=0 python ../http-cache-lab/memory_http.py --api pinned/studio/cloud-ai/private_api.py \
 --archer fixtures/archer.png --teapot TripoSR/examples/teapot.png --reference old-http-ab.json --out http-disabled
FORGE_EXPERIMENT_DENSITY_ONLY=1 python ../http-cache-lab/memory_http.py --api pinned/studio/cloud-ai/private_api.py \
 --archer fixtures/archer.png --teapot TripoSR/examples/teapot.png --reference old-http-ab.json --out http-enabled
python paired_extract.py --source TripoSR-candidate --archer fixtures/archer.png \
 --teapot TripoSR/examples/teapot.png --out paired
```

Bağımsız bir süreçle 2× HTTP dizisi ve 8 sıcak, sıra dengeli geometrik çıkarım; ikisi birbirinin yerine geçmez. Sıcak A/B sabit ve gerçek görüntüden çıkarılan sahne kodlarıyla isohacimden ağ çıkarmayı izole eder. CPU yükleme, görüntü kodlama, rig ve teslim gecikmelerini kapsamaz. Araç yalnız CPU ve gerçek örnekler için doğrulandı. Canlı sunucu, üretim ve Android yok.

İkinci adayda yoğunluk dizisi ayrıca kopyalanmaz; inceleme amaçlı alternatif. Ayrı temiz kopyada `python apply_density_candidate.py --no-copy TripoSR-no-copy`. `PYTHONPATH` bu kopyayı gösterecek şekilde `paired_extract.py --no-copy --source TripoSR-no-copy ...` ile ölçülür. Decoder çıktısı bir view ise alttaki dört kanallı tamponu tutabilir; tam süreç bellek kazancı varsayılmaz.
