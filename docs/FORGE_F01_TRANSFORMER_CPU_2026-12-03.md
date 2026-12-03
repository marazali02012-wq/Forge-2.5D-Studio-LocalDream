# Forge F01 CPU darboğazı: aşama ölçümü ve 4↔6 thread

Gerçek TripoSR CPU, sabit okçu/demlik ve 128 grid. Dört bağımsız localhost dizisi, sıra 4→6→6→4; her dizi soğuk okçu, sıcak statik demlik ve sıcak okçu. 9 mantıksal CPU görünen x86_64 ortam; kontrol/kota garantisi olmayan bu test üretim hizmeti hız testi değildir. Ağırlıklar yerel, disk önbelleği temizlenmedi. [PyTorch thread ayarı](https://docs.pytorch.org/docs/stable/generated/torch.set_num_threads.html) yalnız deney kopyasında değişti.

| Sıcak aşama medyanı | 4 thread (sn) | 6 thread (sn) |
| --- | ---: | ---: |
| Ön işlem | 0.249 | 0.217 |
| Ağırlık yükleme (sıcak) | 0.000 | 0.000 |
| Görsel kodlama | 0.639 | 0.679 |
| Transformer | 8.976 | 7.249 |
| Triplane büyütme | 0.009 | 0.008 |
| Ağ şekli çıkarımı | 1.989 | 1.656 |
| Rig (yalnız animasyonlu) | 5.396 | 4.689 |
| GLB indirme | 0.002 | 0.002 |

- **Darboğaz:** 4 thread ile sıcak işlerde Transformer 7.92–9.84 sn; hacimden ağ çıkarma ve görüntü kodlamadan daha büyük. Detokenize, diğer forward gideri, export/doğrulama, alt süreç başlatma/IPC ve HTTP artığı JSON'da ayrı. Süreler birbirine eklenmiş iç içe ölçümler değil; 5 sözleşme testi örtüşmeyi veya eksik ölçümü reddeder.
- **Toplam:** Üçer isteğin HTTP başlığına kadar süreleri sıra 1'de 56.24 → 48.84 sn (%13.2), ters sırada 56.98 → 50.70 sn (%11.0). Sadece iki eşleştirme, canlı ölçeklenme ya da ortalama kullanıcı süresi değil. Canlı kuyruk/Kaggle, RAM/4 GiB kotası ve aynı anda birden fazla kullanıcı ölçülmedi.
- **Test ve görsel:** Girdi sırasındaki üç çıktı her kolda önceki exact SHA'larla eşleşti; 12 gerçek GLB Khronos 0 hata ve uyarı. Okçu gerçek R70.34 Chromium editöründe beş açı ve beş klip, animasyonlu GLB yeniden indirmede bit eşit, demlik statik. Geometri/renk, ince yan görünüm ve demlik yüzey kalitesi değişmedi.
- **Karar:** İki sırada da %5 eşiğini geçti: yalnız yerel hız adayı olarak tutulur. Canlı, Astra ve diğer proje dalları değişmedi. F01 açık; F02 yok. Sonraki adım: Transformer içinde öz-dikkat, çapraz dikkat ve ileri besleme sürelerini örnekle; varsayılanı bozmadan bütçeye göre ölçümlü seçenek geliştir.
