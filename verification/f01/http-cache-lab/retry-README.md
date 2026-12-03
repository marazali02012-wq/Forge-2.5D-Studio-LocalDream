# F01 yerel aynı-iş otomatik tekrar deneyi

Yalnız izole CPU deneyi. Pinned API: `91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd`. Mevcut [kurulum](README.md) ve [arıza testi](recovery-README.md) geçerlidir. Bu dalın veya canlı servisin API dosyalarını değiştirme; bütün rig/API kaynaklarının tek kullanımlık kopyasını hazırla.

```sh
cp -R pinned retry-candidate
python3 apply_worker_retry.py retry-candidate/studio/cloud-ai
FORGE_TEST_API_DIR="$PWD/retry-candidate/studio/cloud-ai" python -m unittest -v test_worker_retry
python retry_http.py --api retry-candidate/studio/cloud-ai/private_api.py \
  --archer fixtures/archer.png --teapot TripoSR/examples/teapot.png \
  --reference results/real-http-ab.json --out retry-evidence
node editor_http_result.mjs Forge_R70_34_Studio.html \
  retry-evidence/03-archer.glb retry-evidence/02-teapot.glb new-editor-evidence
```

Aday üzerinde açıkça `FORGE_RETRY_WORKER_STOP=1` verilmedikçe otomatik tekrar kapalıdır. Test bunu yalnız kendi localhost sunucusunda etkinleştirir. Çocuk işlem bağlantısı kopmadan önce sonuç dönmüşse işlem tekrar etmez. Tekrar yalnız çıkarım aşamasında ve aynı fotoğrafla bir kez yapılır. Geçici kısmi dosyalar silinir. Geçersiz giriş, model hatası, zaman aşımı, iskelet veya teslim hatası yeniden denenmez. Toplam çıkarım bekleme bütçesi tekrar için sıfırlanmaz; süreç işletim sistemi temizliği veya model dışındaki istek evreleri ayrı sürelerdir.
