# Forge F01 — Kontrollü iş arızası ve toparlanma

Yalnız yerel deney, sabit Forge CPU API `91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd` ve gerçek örnek görüntüler. Canlı/Kaggle/üretim dalları değişmedi. Arıza yalnızca deneyin kendi model alt sürecinde oluşturuldu.

- Soğuk başlatılan okçunun gerçek GLB'si doğrulandı. İkinci iş (demlik) sıcak modele gönderildikten yaklaşık 0,45 saniye sonra yerel model süreci kontrollü durduruldu.
- Arızalı istek **HTTP 500** döndü (0,65 sn). GLB veya SHA başlığı dönmedi. Geçici iş klasörü kalmadı. API işlemi ve adresi değiştirilmedi.
- Yeni demlik isteği yeni model işlemiyle gerçek statik çıktı verdi (24,41 sn, 19.700 üçgen, iskelet yok). Sonraki okçu aynı yeni işlemi sıcak kullandı (21,06 sn, 26 kemik/5 klip). Üç başarılı GLB'nin SHA-256 değeri önceki gerçek HTTP A/B ile eşleşti.
- Bağımsız Khronos: 3 GLB, 0 hata / 0 uyarı / 0 bilgi. Çevrimdışı gerçek R70.34 editörde okçu beş klibi oynattı; yeniden indirilen dosya aynı SHA-256. Demlik statik açıldı. Beş açıda okçu hâlâ yandan ince, demlikte yüzey dalgalı; kalite iyileştirme iddiası yok.
- Model alt işleminin tepe yerleşik belleği **3,92 GiB** (Linux VmHWM; API, ayrı rig işlemi ve işletim sistemi toplamı değil). 4 GiB sunucunun güvenle yeteceği sonucu çıkarılamaz.
- Bu test otomatik aynı-iş yeniden denemesi değildir: kesilen iş hataya düşer, **sonraki istek** toparlanır. Tam makine kaybı, gerçek barındırma sınırları ve üretimde toplam süre açık. F01 açık, F02 bekliyor.

[Tekrar çalıştırma](../verification/f01/http-cache-lab/recovery-README.md) · [Ölçüm kaydı](../verification/f01/http-cache-lab/results/recovery.json)
