# Forge F01: iki mantıksal CPU üzerinde gerçek model üretimi

`taskset -c 0,1` ile API, üretim ve rig ağacı bu x86_64 makinede iki mantıksal CPU'ya sınırlandı; çıkarım iş parçacığı sayısı iki. Önce mmap adayı, ardından eski yükleyici çalıştı. Her koşu ayrı soğuk API ile başladı. Aynı okçu, demlik, okçu; 128 grid. Model dosyaları yerel diskte ve çekirdek önbelleği zorla sıfırlanmadı. Bu bir barındırma hizmetinin hız testi değildir.

| İş | Eski saniye | Aday saniye | Eski tepe PSS (GiB) | Aday tepe PSS (GiB) |
| --- | ---: | ---: | ---: | ---: |
| Soğuk okçu | 43.44 | 42.91 | 3.657 | 2.473 |
| Sıcak demlik | 32.60 | 29.87 | 2.841 | 2.828 |
| Sıcak okçu | 35.99 | 39.54 | 2.832 | 2.829 |

İlk HTTP başlığına süreler; üç isteğin toplamı **112.03 → 112.32 saniye**. En yüksek örneklenmiş PSS **3.657 → 2.829 GiB** (%22.7 düşüş). Bu yalnız bir tekrar ve sıradan etkilenebilir; kalıcı uçtan uca hız kazanımı onaylanmadı. Ölçüm aralığı 180 ms, en uzun gözlenen aralık sırasıyla 264/317 ms. Örnekleme gerçek kısacık tepeyi veya tüm işletim sistemini ölçmez.

Çıktılar önceki dört iş parçacıklı referansla ve birbirleriyle byte-exact. Altı GLB Khronos 0 hata/uyarı; R70.34 gerçek editörde beş açı/beş klip, kayıpsız animasyonlu indirme ve statik demlik. İnce yan yüzey ve dalgalı demlik detayı değişmedi.

Bu ortamda cgroup bellek kontrol ağacı ve kullanılabilir kullanıcı systemd oturumu yok; 4 GiB sınırı uygulanmadı. İşlem adres alanı sınırını gerçek RAM kotası olarak kullanmadık. Canlı hizmete ve Astra'ya dokunulmadı, F01 açık. Sonraki yerel deney: yoğun grid sorgusunda kullanılmayan renk tamponunu oluşturmayıp yalnız köşelerin rengini üretmek; gerçek GLB ve süre değişimi olmadan kabul yok.
