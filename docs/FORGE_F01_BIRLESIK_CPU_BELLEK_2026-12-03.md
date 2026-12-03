# Forge F01: 6 iş parçacığı ve mmap birlikte

Aynı iki gerçek görsel (okçu ve demlik), sabit 128, aynı CPU ve model dosyaları, dört ayrı soğuk HTTP süreci; her kolda üç üretim. Sıra 4/stok → 6/mmap → 6/mmap → 4/stok. 9 mantıksal CPU'ya erişen x86_64 yerel ortam; model dosyaları önceden hash doğrulandı, işletim sistemi disk önbelleği zorla temizlenmedi.

| Koşu | İlk HTTP başlıklarına toplam sn | Model worker CPU-saniyesi | Süreç ağacı tepe PSS (GiB) | Tepe RSS (GiB) |
| --- | ---: | ---: | ---: | ---: |
| 4 / stok, ilk | 67.69 | 173.55 | 3.659 | 3.689 |
| 6 / mmap, ilk | 54.00 | 191.22 | 2.859 | 2.889 |
| 6 / mmap, ikinci | 53.52 | 188.44 | 2.857 | 2.888 |
| 4 / stok, ikinci | 60.60 | 147.18 | 3.659 | 3.689 |

- **İki eş:** Duvar süresinde azalma %20.2 ve %11.7; tepe PSS'te azalma %21.9 ve %21.9. Model worker CPU maliyet farkı aday eksi eski: %+10.2 ve %+28.0. Bu CPU-saniye ayrı API/rig süreçlerini içermez. Bellek API+worker+rig ve yardımcı süreçlerin eş zamanlı örneklenmiş değeri; tüm işletim sistemi ya da cgroup kotası değildir.
- **Doğrulama:** Dört ayrık zaman muhasebesi testi ve yanlış CPU/yükleyici eşleşmesini reddeden komut. On iki gerçek GLB önceki doğrulanmış referansa birebir, Khronos 0 hata/uyarı. R70.34 gerçek editör beş açı/beş klip, animasyonlu GLB indirince byte eşit, demlik statik. Önceki ince yan görünüm ve demlik yüzey kusurları değişmedi.
- **Karar:** İki hız/bellek eşiği de iki sırada geçildi: yalnız yerel aday korunur. Varsayılan 4 iş parçacığı + stok, Astra ve canlı sunucu değişmedi. Gerçek 4 GiB konteyner sınırı, uzaktaki CPU kotası, canlı süre ve çoklu kullanıcı açık. F01 açık, F02 bekler.
