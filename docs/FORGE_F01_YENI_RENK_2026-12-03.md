# Forge F01: önceden kapsanmayan ev ve flamingo girdileri

**Renk adayı geçti, geometri kazanımı yok.** İki yeni doğrulanmış SHA yerel test kayıt listesine eklendi. Mevcut üç-SHA HTTP kapısı, varsayılan ayar, canlı ve Astra değişmedi. F01 açık.

Pinned upstream TripoSR [iso_house.png](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/examples/iso_house.png) ve [flamingo.png](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/examples/flamingo.png), dosya içeriği SHA-256 ile doğrulandı. Önceki renk deneylerindeki girdilerden ayrı, aynı sabit model, CPU 128, %85, iki gerçek üretim. Her sahne kodunun üç native açısı aynı pinhole ışınlarından yeniden çizilen GLB görünümüyle karşılaştırıldı. Beyaz arka plan ve kenar maske dışında; 383–2.682 ortak iç piksel/açı. Bu gerçek fotoğraf rengi, geometri doğruluğu veya telefon FPS testi değildir.

| Girdi | Üçgen | Stok → 16 bit bayt | Motor görüntüsüne karşı RGB farkı (0/90/180°, 255 üzerinden) |
|---|---:|---:|---|
| Ev | 24.364 | 634.368 → 683.052 | 54,62→18,72 / 65,68→11,37 / 57,79→19,84 |
| Flamingo | 10.728 | 280.836 → 302.392 | 54,14→12,81 / 49,04→11,14 / 55,66→12,36 |

Renk kartındaki 16-bit fark 0,024/255 altında; orijinal üçgen indeksleri, konumlar, normaller, sahne ve opak alfa aynı. İki kaynak + iki aday + dört gerçek editör ihracı Khronos 0/0. Test edildi: mevcut kapı iki yeni SHA'yı/daha önce dönüştürüleni reddeder, geçici kayıt kaynak/GLB eşleşmelerini doğrular, dört gerçek çevrimdışı R70.34 açma ve ihraç. Maksimum aday ihraç RGB farkı 2,881e-8. Görsel denetimde renk düzeliyor; evin arka görünümü bulanık, flamingo bacakları ve ince parçalar kısmen kopuk kalıyor. Flamingonun stok GLB’si 13 bağlı bileşen; baskın gövde yüzey alanı %95,72. Native görünümde bazı ince çizgiler okunabildiği için sırada geometri çıkarım eşiğini %85/128 sabitken kontrollü ölçme var. Üretim ayarı ve cihaz sonucu değişmedi.

- [Görseller ve GLB](https://drive.google.com/file/d/1jsGQ65QCNRRl8rx_gVhTesI1RFNMNboN/view), SHA-256 `dcfc9772a0d39c5c37f01509850708e95e7848f649536501da0fb5c3e191b5ad`.
- [Kaynak ve ölçümler](https://drive.google.com/file/d/1poHixRxe2kQkCcDwewvEbn-8npCUDpuy/view), SHA-256 `a2d198d6dcdffb5e7088bd1884c9a4cf1f3b169e07ded667b0bbd585bde2b6df`.
- [Koşu ve doğrulamalar](../verification/f01/fresh-color-lab/RUN.md).
