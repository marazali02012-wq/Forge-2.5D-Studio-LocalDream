# F01 • Sabit kalite seti 14–18 ve iki ücretsiz geometri deneyi

Sabit arşiv SHA-256: `049a6d3b45631a52fecb10f7c43415f96ded3ca9192d531ac1a059a6dd577442`.
Sabit liste SHA-256: `fff2aa01f24a577491844f372966953ac58f119358a5b0cfc0fa7e71ca1166d5`.
TripoSR 128, %85 kadraj değişmedi; dört gerçek yerel CPU üretimi ve birebir stok şamdan kopyası. Ön, sağ, arka, sol, çapraz Blender kareleri; R70.34 çevrimdışı gerçek editörde açma ve GLB dışa aktarma. Test, görünmeyen yüzlerin orijinale benzediğini kanıtlamaz.

| Sıra | Stok görsel karar | Belirleyici kanıt |
|---|---|---|
| 14 Pusula | Ret | İki oval ve menteşe var; farklı tabla işaretleri ve ince iç halka okunmuyor. |
| 15 Çift şamdan | Ret | İki ana kütle var; ince dallar, sarkan camlar ve aralarındaki boşluklar kaynaşıyor. |
| 16 Oturan figür | Kabul | Kalkık kol, oturan gövde, yüz çerçevesi ve bacak ayrımı beş açıda okunuyor; küçük kabartma ve yüz ayrıntıları yumuşak. |
| 17 Kedi heykeli | Ret | Kulaklar ve gövde tanınıyor; öndeki ayaklar kaideye karışıyor, yüz ve seramik renkleri silik. |
| 18 Desenli sürahi | Ret | Kulp boşluğu var; ince kulp/ağız kabartması ile özgün gövde deseni kayboluyor. |

Stok toplamı **2/18 tam görsel kabul**, 32 girdi denenmedi. Hedef 45/50; mevcut stok ayarı bu eşiğe artık ulaşamaz. Yeni aday için ayrı skor gerekir. Şimdiki paket 9/9 gerçek editör açma ve dışa aktarma, 18 GLB için Khronos'ta 0 hata/0 uyarı; üçgen sayıları değişmedi. Live/Android denenmedi.

## Ücretsiz Hunyuan3D-2mini Turbo + kısıtlı ön renk
- Aynı iki CC0 Met fotoğrafının %85 şeffaf girişi, 5 adım, seed 1234, ölçek 256. Ham adaylar gerçek üretim; yerel sadeleştirme ardından her aday 36.000 üçgen, yaklaşık 649 kB renksiz veya 865 kB ön renkli. Bunlar mobil cihaz performansının ölçümü değildir.
- Kedi: nötrden nötre, kaide, ön ayakların ayrımı ve baş formu stoktan daha net. Sürahi: kulpun boşluğu, ayak ve gövdenin yan/arka kütlesi daha okunur, fakat motor fotoğraftaki ince süsleri yeniden kurmuyor; farklı kabartmalar var.
- Ön renk maskeleri kesişim skorları 0,905 ve 0,855 (eşik 0,83). Sadece görülebilen yüzler renklendi; geometri baytları aynı, arka yüzde 0 köşe değişti. Ön görünüm bazı tonları geri kazanıyor, yanlarda sert renk sınırı, arkada renksiz yüzey kalıyor. Kısmi geometri kazanımı; iki aday da tam görsel kabul değil.
- Sonuç: Bu iki örnekte geometri kazanımı var fakat ön renk eklemek tek başına tam yüzey çözümü değil. Varsayılan değişmedi. Sıradaki kontrollü deney: aynı meshlerde maske kenarı/doku birleşimi, görünmeyen bölgeleri gerçek bilgiymiş gibi sunmadan; ayrıca sıra 19–20. F01 açık; F02'ye geçilmedi.

## Kaynaklar ve lisans
Pusula fotoğrafı: [TheDaveRoss, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Magnetic_Compass_-_17th_c._Dutch.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Pusula referansının yer aldığı karşılaştırma ve türetilmiş pusula GLB’leri bu lisans altında sunulur; fotoğraf kırpma, ölçekleme, model üretimi ve render uygulanmıştır. Diğer kaynakların kayıt ve lisansı inputs.json dosyasında.

## Doğrulanmış yedek
[Özel Drive ZIP](https://drive.google.com/file/d/1XkTy9q_L21HCS4PNqmjmfCtCHllHRq-q/view), 9.827.821 bayt. Geri indirme birebir karşılaştırıldı. SHA-256: `fdaa9aba61a808228518ab2045875c66cf7b4edc6ea0e411494c886b6340c11c`.
