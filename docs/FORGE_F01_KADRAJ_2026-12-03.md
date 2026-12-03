# Forge F01: 128 çözünürlükte kadraj ve ince ayrıntı deneyi

**Karar: %85 standart kadraj korunur.** %78 ve %90 hiçbir çalışma ayarına alınmadı. F01 açık; F02, canlı, Astra ve başka projeler değişmedi.

## Kontrol

İki Met CC0 girdi (Cosimo büstü, bronz at) aynı fotoğraf ve PNG baytlarından üretildi. Aynı pinned TripoSR CPU 128, dört thread, U2NetP, alfa yolu, aynı API ve her grup için yeni server; değişen tek kod sayısı nesne doluluk oranı. Sıra %85 → %78 → %90; her grupta büst soğuk, at sıcak. %85 yeni iki GLB eski arşivdeki SHA-256 ile birebir. Üç guard testi (altı vaka) geçti. Kaynak ve yöntem [deney dizininde](../verification/f01/crop-lab/RUN.md).

| Kadraj | Büst: üçgen / bayt / HTTP sn | At: üçgen / bayt / HTTP sn | At baskın ağda düşük kesit konturu |
| --- | --- | --- | --- |
| %85 | 16.438 / 428.724 / 27,29 | 15.140 / 394.988 / 13,22 | 4 |
| %78 | 18.668 / 486.716 / 23,11 | 14.396 / 375.700 / 12,52 | 3; 2 geometri bileşeni |
| %90 | 18.176 / 473.924 / 21,48 | 12.780 / 333.624 / 10,87 | 4 |

Alt kesit, baskın bileşen yüksekliğinin %12'sinde; %28'de üç modelde de 4 kontur. %78'de kopuk küçük parça ayak hizasında görülüyor, tüm ağ için iki bileşen (her ikisi de kapalı). %90 bütünlüğü ve dört konturu korudu, ancak iki fotoğrafta tutarlı bir detay kazanımı görülmedi. At yan görünümde doğru genel duruşa yakın kalsa da gerçek fotoğraftaki toynak, burun ve göğüs ayrımı yumuşak. Büstün yüz, saç ve zırh ayrıntıları üç durumda da fotoğraftan daha yumuşak; artan üçgen sayısı ayrıntı kazanımının kanıtı değil. 30 gerçek Blender karesi, aynı nesnede sabit taban ölçeği ve ışık, dönüş yalnız görselleştirmede. Fotoğraflar kalibre edilmedi, gerçek boyut/hacim doğruluğu yüzdesi çıkarılmadı.

Altı gerçek statik renkli GLB mobil dosya/üçgen/köşe bütçesi içinde ve Khronos 0 hata/0 uyarı. Altısı gerçek R70.34 editöründe çevrimdışı açıldı ve yeniden dışa aktarıldı, üçgen sayısı ve köşe rengi korunarak Khronos 0/0. Editör dışa aktarımları bayt düzeyinde orijinal değildir. Mevcut ham eksen davranışı değişmedi. HTTP süreleri tek sıralı deneydir; %90'ın daha kısa görünmesi güvenilir hız iddiası veya canlı kazanç değildir. Fiziksel Android ve canlı test yapılmadı.

- [GLB, fotoğraf ve 30 render ZIP](https://drive.google.com/file/d/1Zd5ygqkFjILsnz4ROtdT9ZB8wNlI8-Hv/view), SHA-256 `d487d316555a543492551ac809473361790fe052869ed8ddca476ee66204a0e2`.
- [Kaynak ve ölçümler ZIP](https://drive.google.com/file/d/1DHll8ClxjlGp5PmA28ZQm0ayyaqZc7fA/view), SHA-256 `fcd7128b7d3e129aa6c0218509fe5ecb7bc64e0f19bf3ed9269e41eae4709fd2`.

Sıradaki yerel F01 adımı: fotoğrafta görünen ama ağda kaybolan ince hatların maske sırasında mı, 128 çıkarımında mı kaybolduğunu ayır. %85 korunarak iki aynı fotoğrafın stok alfa çıktısı görsel kaynakla üst üste incelenmeli. Yalnız gözle doğrulanabilen maske kaybı varsa kontrollü gerçek GLB A/B; temiz maske zaten ayrıntıyı koruyorsa motor sınırı olarak kaydet.
