# F01: köşe rengi karşısında gerçek yüksek yoğunluklu UV

**Karar:** Aynı TripoSR renk alanından 768×768 UV, eksik detayları anlamlı düzeltmedi; üretime alınmadı. Bu bütün UV yöntemlerini değil, bu iki girdide bu tek renk kaynağını eler.

Önceki iki Met CC0 fotoğrafı ve 128 GLB'ler yeniden aynı SHA ile üretildi. CPU xatlas ve gerçek 3D yüzeyde yoğun texel örnekleme, gerçek PNG doku. Tek atlas, 4 piksel kenar dolgusu, iki çekirdekte üstyapı değişmedi. Her üçgen köşesinin dünya konumu orijinal GLB ile birebir, UV dikişleri dışında ek geometri yok. Doku GLB'den yeniden açılıp PNG pikselleri birebir doğrulandı. 5 aynı açı: 10 gerçek native, 10 stok ve 10 dokulu denetim karesi.

| Girdi | Beş açıda native renk farkı (255 ölçeği) stok → UV | Boyut |
|---|---:|---:|
| Savaşçı | 17,348 → 17,105 | 386.336 → 1.075.856 bayt |
| Mercury | 38,041 → 38,692 | 188.808 → 741.208 bayt |

Savaşçının kabartması ve Mercury'nin parmak/asası geri gelmedi. Ortalama ekran RGB farkı materyal doğruluğu değil, yerel native referansa göre karşılaştırmadır. Dokulu iki GLB Khronos 0 hata/0 uyarı, fakat değişmemiş R70.34 editörü ikisini de “dokulu GLB yalnız köşe rengiyle birlikte açılır” gerekçesiyle reddetti; editörden dokulu dışa aktarım doğrulanmadı. Dosyalar büyüdü, görünür kazanç yok, varsayılan değiştirilmedi. 45/50 kalite sayacında aynı iki girdi tekrar sayılmaz; 0 kabul, 2 denendi. Fiziksel Android veya canlı test yok.

- [Görseller, gerçek UV GLB ve dokular](https://drive.google.com/file/d/1j2YP78IKViiLqKPFyZbJYOOhPB4A-SNK/view), SHA-256 `00ec9a3ab50f1cb020d1abc68247086947c2bc1d3e35905b8ee4cf0b76e727ab`.
- [Kaynak ve ölçüm](https://drive.google.com/file/d/1KSRJUtiGdiwh5GndxXYtmzBGEzshWWMS/view), SHA-256 `b887386f68c4e5c97555aab29ea974c7ef6ea5e30e25aecc4a6369e2c86b4ae7`.
- [Tekrar koşma](../verification/f01/uv-quality-lab/RUN.md).

Sırada: mevcut Forge fotoğraf görünürlüğü/ön projeksiyon yöntemini aynı iki girdiyle kontrollü karşılaştır, stok renk ve yan/arka yüzleri koru. Açık kaynak farklı geometri motoru için yetkili ücretsiz ortam erişimi doğrulanırsa aynı girdilerde ayrı A/B. F01 açık.
