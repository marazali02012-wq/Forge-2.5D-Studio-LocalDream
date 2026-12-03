# F01-H07 — iki sahipli yerel üretim kuyruğu
SQLite WAL, işlem içinde kabul/sıra/worker sınırı, ilk gelen ilk işlenir, sahip anahtarına göre sonuç erişimi. Varsayılan 8 aktif, sahip başına 2 aktif, 24 saklanan iş. 1 işçi (süreç kilidi) ve 2 CPU iş parçacığı varsayılanı; bu test 4 thread kullandı. Görseller ve sonuçlar 20 MiB/8 MiB ile sınırlı; tamamlanan iş girdisi veritabanından mantıksal olarak kaldırılır, bu güvenli disk silme değildir. Eski sonuçları kaldırmak için `prune --hours N` bilinçli işletici işlemidir. Ücretli GPU veya bulut kuyruk servisi yok.

```sh
python3 pkg/local_queue.py --directory ./private-jobs token --owner-file ./kullanici.key
python3 pkg/local_queue.py --directory ./private-jobs submit --owner-file ./kullanici.key --image resim.jpg
python3 pkg/local_queue.py --directory ./private-jobs work --runtime ./forge-runtime --threads 2 --drain
python3 pkg/local_queue.py --directory ./private-jobs result --owner-file ./kullanici.key --id IS_KIMLIGI --output sonuc.glb
```

Bu yerel işletici çekirdeği ayrı CLI modülüdür; H06 tarayıcı portalının üretim düğmesi buna bağlanmış değildir. Aynı host üstündeki iki farklı sahip anahtarı sınandı; işletim sistemi seviyesinde birbirine güvenmeyen kullanıcı izolasyonu, internet erişimi, yüzlerce kullanıcılı yük veya dağıtık çok sunuculu üretim onaylanmadı. Kuyruk klasörü özel tutulmalı. Bir dosyayı doğrudan okuyabilen işletim sistemi hesabı sahiplere ait verileri okuyabilir; sonuç anahtarı buna karşı güvenlik sınırı değildir. İşçi kaynakları bu kuyruğa özgü, ayrı doğrudan H06/CLI süreçleriyle küresel paylaşım yapılmaz.

## Gerçek yerel test
İki ayrı sahip, iki eşzamanlı CLI gönderimi. Başka sahip için sonuç reddedildi; ikinci işçi aktif kilitte bloke oldu. Tek worker sırayla gerçek kaplumbağa ve çaydanlık GLB üretti. İkisi de doğrulanmış H01 GLB’leriyle birebir; Khronos 0 hata, 0 uyarı ve aynı beş açılı görsel kanıt geçerli. 3/3 birim testi. İki iş toplam yaklaşık 50,6 sn, gözlenen üretim eşzamanlılığı 1. Yüzlerce kullanıcı kapasitesi buradan çıkarılamaz. Fiziksel kullanıcı cihazı ve GPU kesinti testi açık; canlı veya Dot dalı değişmedi.

[Özel Drive paket ve GLB](https://drive.google.com/file/d/1fNJuTBsDqQPUJwcJOQQSHdxd_Dbz6rme/view), geri indirme ZIP SHA-256 `208a06bd0c06e05c44bf03c36a94e9532fceb6bab34d3d89451ddc6b207eb38d`.
