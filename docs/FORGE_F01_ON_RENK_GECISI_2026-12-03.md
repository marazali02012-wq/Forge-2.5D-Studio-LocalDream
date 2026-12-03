# F01 — ön renk sınırını yumuşatma: ayrı ImageGen çaydanlık/sandalye

Önceki saat/kartal GLB'leri bu oturumun diski üzerinde yoktu; Doğrulanmış Kitaplık ZIP'inden aynı PNG/GLB SHA'larıyla geri alınabilen iki yeni ev eşyasında denendi. Bu karşılaştırma önceki iki nesnenin doğrudan tekrar ölçümü değildir; sabit 50 testine eklenmez.

- Ön görünürlük geçidi aynen uygulandı, boyanmayan yer mevcut GLB rengini korudu. Çaydanlık kaynak modeli %91,18 örtüştü; sandalyede %65,81 (eşik %83): hiçbir renkli aday üretilmedi. Güvenlik eşiği gevşetilmedi.
- Çaydanlıkta sert sınır, tek halka ve çift halka. Renk sınırında doğrusal RGB kenar farkı P95 0,641→0,477→0,397; iki halka sert sınıra göre yaklaşık %38 düşük. Bu bir piksel/kalite yüzdesi değil. 3.829 renklendirilmiş köşenin 1.879 iç köşesi aynen kaldı. Tüm boyanmayan köşeler ve geometri baytları aynı. Arka görünümde stokla yalnız 5 piksel farklı, bu nedenle görüntü piksel düzeyinde birebir denmedi.
- Dördü aynı beş açıdan incelendi (stok + üç aday). Çift halka dikişi bir miktar yatıştırıyor, gövdedeki pürüzlü/yamalı yüzey kaybolmuyor. Sandalyede genellenebilirlik gösterilemedi. Varsayılan **stok renk korunur**; yöntem üretime alınmadı.
- Üç aday gerçek R70.34 aç/dışa aktarım: 3/3; 6 Khronos 0/0. Üçgen köşesine göre RGB ihracı tam eşleşti. Ücret, Android, canlı ve F02 değişmedi.

Özel Drive ZIP'i yerel/uzak SHA-256: `1a5332e7a8d18d0be4585c0e84ff1de994baf53fc064e038fb79c9b1ad33189e`.
