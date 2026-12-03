# Forge F01: 16-bit paketleme, üçüncü nesne ve renk regresyonu

**Karar:** 16 bit normalize renk adayı seçildi. Yalnız üç doğrulanmış TripoSR statik dosyasını kabul eden deney kodu; canlı ve varsayılan üretim değişmedi.

At ve büstte önceki native görüntüler/file SHA tekrar kullanıldı. Üçüncü girdi, pinned upstream TripoSR `examples/teapot.png`. Gerçek yerel 128 üretimin yeni stok GLB SHA-256 değeri daha önce iki HTTP koşusunda kaydedilmiş demliğin `91847ea377d070807b2de5b067a2b18fdab3fb469d2d56c5eff4013836a42778` değeriyle birebir. Aynı ray ve görüş, üçer açı, toplam dokuz kontrol. Yamalar byte düzeyinde yalnız ayrı COLOR_0 tamponunu ve buna bağlı boyut/ofset alanlarını değiştirir. Geometri, pozisyon, normal, indeks, opak alfa ve sahne exact. Bilinmeyen SHA, dokulu, rigli, birden fazla model/öznitelik, daha önce dönüştürülmüş veya paylaşılmış tampon reddedilir.

| Model | Üçgen | Stok bayt | 16-bit bayt |
|---|---:|---:|---:|
| At | 15.140 | 394.988 | 425.288 |
| Büst | 16.438 | 428.724 | 461.620 |
| Demlik | 19.700 | 513.496 | 552.908 |

Aday farkı yalnız yaklaşık %7,7; önceki eklemeli float at/büst adayında yaklaşık %30,7'ydi. 8 bit stok boyuta yakın, ancak gerçek ortak iç piksellerde float referansa karşı en yüksek sapma 255 üzerinden 5,83; 16 bit 0,021. Üç modelde ve dokuz açıda motor PNG'sine göre stok farkı 61,52–84,69, 16 bit 5,37–18,09. Metrics are per-channel screen-space MAE, not physical color or geometry. Önceki rapor float native tensoru kullanmıştı, bu rapor PNG'nin 8-bit değerlerini karşılaştırır; küsurat farkı beklenir. 0° üç modelin görsel karşılaştırması ve gerçek editör kareleri incelendi. Sekiz bit, 16 bit ve stok 9 dosya + 3 gerçek editör ihracı Khronos 0/0. Üç gerçek R70.34 çevrimdışı içe/dışa aktarım başarılı, renk 32-bit ihracat farkı ≤2,881×10⁻⁸. Android ve canlı test edilmedi. Bu renk düzeltmesidir, mesh ayrıntısını artırmaz.

- [Görsel ve GLB ZIP](https://drive.google.com/file/d/1YOZlf6-k4qgPJtJo9n8tQdckN30PUGbX/view) SHA-256 `dc4ae53928a6725b5decaca9fdc314657e66bb21dc6e8ff563966744aa87c5e7`.
- [Kaynak ZIP](https://drive.google.com/file/d/1BK_-VED-ds5URL-NP2p3OLlaFwlUYHTG/view) SHA-256 `4e973f06f89b727c85bdf1029acddc3ee96d19306ef239830d028a0a2443a009`.
- [Koşu adımları](../verification/f01/compact-color-lab/RUN.md).

Sırada: yalnız pinned TripoSR CPU statik üretim yolunda varsayılanı kapalı, nedeni belli bir geliştirme adayı ile gerçek HTTP regresyonu. Başka sağlayıcıdan gelen, zaten lineer renkli, rigli veya dokulu GLB'yi dönüştürme. Paketleme ve rollback testleri geçmeden entegrasyonu önerme. F01 açık.
