# F01 Model Deposu deneyi

Mevcut R70.34 GLB açma yolları dosyayı açar/indirir, hesapta kalıcı kayıt yapmaz. Bu isteğe bağlı yama **Depo** düğmesi ekler. Özgün GLB ayrı bir IndexedDB kaydında bayt bayt saklanır. Ön/Arka ve 3D/Animasyon çalışır; yalnız WebGL2 olmayan cihazlarda hazır görsel varsa yedek görünüm gösterilir. Kullanıcı yüklemelerinde hazır görsel yoksa GLB indirme imkânı korunur. Depo aynı tarayıcı ve site kökenine aittir; hesap, başka tarayıcı ve cihazla eşitlenmez. Tarayıcı verileri silinirse kayıtlar kaybolabilir.

R70.34 temiz mobil HTML'yi her zamanki gibi oluşturduktan sonra, isteğe bağlı:
```sh
node studio/cloud-ai/model_depot_patch.mjs Forge_R70_34_Studio.html Forge_R70_34_Depot.html
```
Özel deneme için son parametre olarak `{glb,front,back}` JSON'u verilebilir; değerler sırasıyla yerel dosyalardan alınmış GLB ve iki gerçek JPEG için base64 data URI'dir. Bu yalnızca ayrı deneme çıktısıdır, canlı üretim düğmesi pasiftir. Kırık Mühür örneği ve görsel kanıtlar GitHub'a konulmadı.

## Kontrol
Gerçek R70.34, Chromium 390×730 ve 740×360. Boş depo, ön/arka görüntü, 3D ön/arka dönüş, gerçek açılma klibi, SHA-256 aynı indirme, çift kayıt engeli, geçersiz dosya reddi, yatay taşma, yenilemeden sonra kayıt, silme iptali ve silme, sıfır ağ/JS hatası, WebGL2'siz görsel yedeği. WebGL2 gerektiren 3B görünüm deneme tarayıcısında SwiftShader ile doğrulandı; fiziksel Android veya canlı sürüm test edilmedi.

Test: `node verification/f01/model-depot/browser_qa.cjs <örnekli-html> <orijinal.glb> <kanıt-dizini>`. Gerekiyorsa `FORGE_PLAYWRIGHT` ve `FORGE_QA_CHROMIUM` verilir. Mini önizleme örneği dışında herhangi bir kullanıcı dosyası sunucuya gönderilmez. Dosya başına 8 MiB, toplam 40 MiB veya 24 kayıt. Canlı yayın, üretim sunucusu ve hesap veritabanı değişmedi; F01 açık.
