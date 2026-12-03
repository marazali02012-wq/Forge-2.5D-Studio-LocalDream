# F01 — Bronz at: arka plan maskesi ile 3D çıkarım etkisini ayırma

**Sonuç:** Maske değişince ağ değişiyor; ancak toynak, göğüs ve yele ayrıntılarında tutarlı iyileşme görülmedi. Üretim ayarı, canlı servis veya Cloudflare veya Astra dalları değişmedi. Bu tek fotoğraflık teşhistir; otomatik silme kuralı değildir.

## Kontrollü test

[The Met bronz atı](https://www.metmuseum.org/art/collection/search/251268), 23.69, Fletcher Fund 1923, CC0. Aynı fotoğrafın stok U2NetP alfasında sol ve orta toynak altındaki müze destekleri görünüyordu. Büyütülmüş kaynak ve alfanın üstüne koordinat ızgarası konarak yalnız bu iki destek bölgesi seçildi. RGB tüm piksellerde değişmedi. Alfa 0 olmayan 885 piksel, eşik ≥8 olan 486 piksel temizlendi (%0,872). Doğal kutunun alt kenarı 506→499; ikinci aday bu olası kadraj etkisini ayırmak için özgün kutuyu geri kullandı. Sabit kutu yalnız test kopyasında. Aynı TripoSR 128, %85 doluluk, dört CPU thread. Üç yerel gerçek HTTP üretimi; stok RGBA kontrolü eski GLB SHA-256 değeriyle birebir.

| Gerçek GLB | Üçgen | Köşe | Bayt | HTTP (sn, soğuk, tek ölçüm) |
|---|---:|---:|---:|---:|
| Stok alfa | 15.140 | 7.572 | 394.988 | 19,40 |
| Desteksiz; doğal kadraj | 12.752 | 6.378 | 332.896 | 20,81 |
| Desteksiz; özgün kutu | 14.212 | 7.108 | 370.860 | 21,70 |

Üçü de tek kapalı ağ; %12 ve %28 yükseklik kesitlerinin her birinde dört kontur. Kadraj aynı tutulduğunda dahi 928 üçgen farkı, gerçek alfa etkisinin kanıtıdır, kalite veya doğru fiziksel boyut kanıtı değildir. Doğal kadrajın modeli daha küçük görünür; aynı kamera ölçeği ve her modele kendi merkezinden 15 koyu zeminli nötr geometri renderı + 3 ayrı ışıklandırmasız ham köşe rengi renderı bakıldı. Bacak silüetinde iyi ve kötü küçük değişimler var; gerçek toynakları, burun ve göğüs yüzey ayrımlarını belirgin biçimde geri getirmedi. Görünen ayrıntı fotoğraf kompozitinde bulunduğu için yalnız maskenin kaybı olarak açıklanamaz. Yeni geometri canlıya alınmaz; 3 yerel zaman tek koşudur, hız iddiası yok.

Üç guard testi, üç Khronos 0 hata/0 uyarı; R70.34 gerçek editörde çevrimdışı 3/3 açma ve yeniden dışa aktarma. Dışa aktarım üçgenleri ve renk özniteliğini korur; yeni kapsayıcılar bayt düzeyinde orijinal değil. Android veya canlı performans denenmedi.

- [Görseller ve üç GLB ZIP](https://drive.google.com/file/d/1tPHcuFOiEWnsbHpcxqbJHSdiWKMEi0mG/view), SHA-256 `1a52f94daedf9c144f165567c18ea38ac772eae538a06a83cc6504beca4c182d`.
- [Kaynak ve rapor ZIP](https://drive.google.com/file/d/14DyBIC-vuxZLMlFWyZ-HvSC3JwWQ1jZI/view), SHA-256 `b288c861092a12ced35ef1a0e5927300908603c25dc95bd1cada5c755c031a2b`.
- [Koşu adımları](../verification/f01/pin-mask-lab/RUN.md).

Sırada: bronz ton ve ince yüzey ayrıntısının ham GLB'de mi, yoksa editör malzemesi ve dışa aktarımında mı değiştiğini ölç. Yeni motor veya genel renk filtresi ancak kök neden kanıtından sonra değerlendirilebilir.
