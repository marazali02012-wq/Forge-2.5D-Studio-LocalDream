# F01-H10: yerel CPU üretiminde süreç ağacının RAM ölçümü

Eski ölçüm 12.829 KiB göstermişti ancak gerçek model sürecinin
örnekte yer aldığını doğrulamıyordu. Bu sayı üretim belleği değildir.

Yeni ölçüm Linux'ta tüm iş parçacıklarının çocuk listelerini ve /proc
üst süreç kimliklerini izler. Bu bulut ortamında çocuk listesi dosyaları
görünmedi: ilk turda iki GLB üretildi, fakat 342 örneğin hiçbiri model
işçisini doğrulamadı ve ölçüm doğru biçimde geçersiz sayıldı. /proc üst
süreç kimlikleriyle yapılan tamamlayıcı tarama bunun kök nedenini çözer.
Model çıkarım süreci, kurulu motorun gerçek `worker.py` yolu ile
tespit edilir. Model işçisi görülmeyen örnek kapasite kanıtı olarak
kullanılmaz. Süreç ağacındaki girişlerin tamamı okunmamışsa o örnek
PSS veya RSS ağacı toplamına eklenmez. Ayrı Linux `RUSAGE_CHILDREN`
ölçümü tamamlanınca beklenen alt süreçlerin en yüksek tek süreç RSS
değerini verir. Bu, toplam RAM değildir.

- **PSS:** Paylaşılan sayfaları süreçlere paylaştıran örnek toplam.
- **RSS toplamı:** Aynı paylaşılmış sayfayı birden çok kez sayabilir.
- **RSS tepe noktası (VmHWM / RUSAGE_CHILDREN):** Tek sürecin tepe değeri.
- **Sınır:** 250 ms örnek aralığı her anı yakalamaz; ölçüme işletim sistemi,
  arayüz, ayrı kullanıcı uygulamaları, CUDA belleği ve dosya önbelleğinin
  tamamı dahil değildir. Bu sonuç bir minimum cihaz şartı veya eşzamanlı
  kamu hizmeti kapasitesi değildir. Üretim algoritması değişmedi.

## Tekrarla

```bash
python3 pkg/benchmark_queue.py --runtime ./forge-runtime --output ./yeni-olcum \
  --threads 4 ./teapot.jpg ./turtle.jpg
```

Aynı CC0 girdiler ve daha önce alınan beş açılı görüntüler ZIP kanıtında.
Kuyruk veritabanı ve yerel sahip anahtarları özel çıktı alanında kalır,
GitHub veya ZIP'e eklenmez. Fiziksel cihaz, Android ve CUDA bu ölçümde yok.

## Gerçek sonuç

- 203 örnek; iki farklı gerçek çıkarım süreci görüldü. 177 örnek gerçek işçiyi,
  tam PSS ve tam RSS ağacını içerdi (aynı anda en fazla 5 süreç).
- Örneklenen toplam PSS tepe 4.132.165 KiB (3,94 GiB); toplam RSS 4.146.772 KiB
  (3,95 GiB). Tek işçi VmHWM tepe 4.100.312 KiB; bağımsız RUSAGE_CHILDREN
  en büyük tek süreç 4.099.564 KiB. Aradaki 748 KiB fark ölçüm yollarının
  farklı olmasına uygundur; bunlar kesin olarak aynı ölçü değildir.
- Tek işçi, 4 CPU iş parçacığı, çaydanlık ve kaplumbağa. Bu tur 53,34 sn,
  her ikisi önceki SHA-256 ile birebir; 2/2 Khronos 0 hata, 0 uyarı ve
  aynı GLB'nin beş açısı incelendi. 36 Python testi.
- Bu kurulum için 4 GiB toplam sistem RAM'i yeterli diye yorumlanmamalı:
  ölçülen süreç tepesine sistem ve diğer uygulamaların kullanımı eklenir.

[Ham ölçüm](results.json) · [GLB kontrolü](khronos.json)
