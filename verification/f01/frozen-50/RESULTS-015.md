# F01 sabit sıra 33–34: ince açıklık ve 3B çıkarım eşiği

İki yeni gerçek fotoğraf, CPU TripoSR, 128 çıkarım ve %85 kadraj. Tek A/B
değişkeni: ağ çıkarım yoğunluk eşiği 25 (stok) → 32 (deney).
Kaynak cpu_probe.py SHA256 767c9d087e608f63b84840dafe2618c76388e719b1d73a76479554fd4bc5aee3.
İki girdi paketinin arşiv/manifest SHA değerleri önceki kayıtla eşleşti:
049a6d3b45631a52fecb10f7c43415f96ded3ca9192d531ac1a059a6dd577442 /
fff2aa01f24a577491844f372966953ac58f119358a5b0cfc0fa7e71ca1166d5.

| Girdi | Stok / eşik 32 üçgen | Stok / eşik 32 çıkarım süresi | Karar |
|---|---:|---:|---|
| 33 Bakır çaydanlık | 24.832 / 24.504 | 22,18 / 19,11 sn | Görsel ret |
| 34 Sekstant | 18.480 / 18.160 | 22,67 / 17,52 sn | Görsel ret |

- Çaydanlık: ana siluet, emzik ve kulp boşluğu okunuyor. Ancak yüzey dalgalı,
  metal tonu soluk, taban ve emzik ayrıntısı yumuşamış; editörde ilk görünüm
  yanlış yönden. İncelenen üç kulp boşluğu pikselinde stok alfa 0/0/2.
- Sekstant: kemerli üçgen ve bazı delikler okunuyor. İnce tertibat şişkin,
  yan hacim düzensiz ve ölçek ayrıntıları kayıp. Beş ölçüm noktasında alfa
  53/1/254/0/11; bazı açıklıklar maskede korunurken bir bölüm dolmuş.
- Bu örneklerde kusur tümüyle maskede başlamıyor: saydam kalan alanlara
  rağmen yüzey ve ince bağlantı 3B'de bozulabiliyor. Eşik 32 görsel eşiği
  geçmedi; stok 25 korundu. Süreler tek koşu, hız garantisi değil.
- 4 ham ve 4 gerçek Forge R70.34 dışa aktarımı: Khronos 0 hata/0 uyarı.
  4/4 içe aktarma ve üçgen sayısı eşleşti, çevrimdışı Chromium, JS/ağ
  hatası yok. Blender'da her çıktı beş sabit açıda incelendi.
- Ölçülen işçi tepe RSS'i yaklaşık 3,64–3,65 GiB; bu kurulum sonuçları
  512 MB sunucuya sığmış sayılmaz.
- Stok F01 **5/34**, 16 denenmedi. 45/50 bu stok konfigürasyonla mümkün
  değil; teknik geçer not görsel kabul değildir. Canlı, GPU ve fiziksel
  Android test edilmedi. F02'ye geçilmedi.

## Kaynak atfı

- 33: The Met, [Kettle](https://www.metmuseum.org/art/collection/search/207823),
  CC0; Purchase, Robert L. Isaacson Gift, 1990.
- 34: Burkhard Mücke, [Sextant von Alexander von Humboldt](https://commons.wikimedia.org/wiki/File:Sextant_von_Alexander_von_Humboldt.jpg),
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0).
  Bu kaynaktan üretilen model ve türetilmiş denetim kareleri aynı lisansla
  paylaşılır. İşlemler: otomatik arka plan temizleme, 3B çıkarım ve render.

## Ayrı deney: eksen yönü

Eşik deneyinden ayrı, stok GLB'nin 24 dik eksen dönüşünün siluet uyumu
ölçüldü. İki örnekte de aynı düzgün dönüş (x,y,z → y,z,x) seçildi.
Siluet-maskesi IoU 33'te 0,5892→0,7795; 34'te 0,3077→0,6289
(en iyi aday kamera eğimine göre). Gerçek editörde ilk görünüm kaynakla
daha uyumlu, ikisi de dik. Beş açı kontrolünde şekil, renk yükü ve
üçgenler korunuyor; erimiş detaylar düzelmedi. Dönüş sonrası 2/2 gerçek
editör içe/dışa aktarma, 4 ek GLB'de Khronos 0/0. İndeksler ve renk
baytları eşit; konum ile normal eksenleri birlikte çevrildi. Önceden
dönüşlü glTF reddedildi. Aday sadece doğrulama dizininde isteğe bağlı;
çalışan üretim veya genel cihaz yönü varsayılanı değişmedi.
