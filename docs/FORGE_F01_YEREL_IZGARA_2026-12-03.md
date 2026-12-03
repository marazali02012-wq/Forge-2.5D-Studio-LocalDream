# Forge F01: ince bölgeye sınırlı ızgara örneklemesi

**Karar:** Genel faza göre daha güvenli bir yerel aday; bazı ince parçaları kazandırdı, tam kalite kabulü yok, varsayılan motor ve canlı değişmedi.

Flamingo ve ev stok 128/%85/25 meshlerinin iki SHA'sı arşivle birebir. Aynı sahne kodundan 128 ızgarada yalnız orijinal z [-0,60; -0,11] bandında yarım hücre kaydırma, -0,48/-0,29 arasında tam, uçlarda doğrusal geçiş. Gerçek alan yeniden örneklendi, çıkarım köşeleri aynı ara değer ağırlığıyla fiziksel koordinata taşındı. Bağlantı uydurulmadı. Üç matematik testi: monoton, korumalı bölgede sıfır, grid örneklerinin köşe dönüşümüyle eşleşmesi. Her iki modelde hacim sınırı eşik altında. Aynı bandın evde çalıştırılması negatif kontrol.

- Flamingo: alt native silüet kapsaması 278→290/310, 215→225/232, 235→244/265 (+3,4–4,3 puan), tek piksel toleransı. Üç açıda 69 yeni kapsanan, 38 sonradan kaybolan alt piksel; net iyileşme, tam bacak onarımı değil. Bileşen 13→11, ana ağ en alt z −0,368→−0,419. Koruma bandı üstündeki 7.954 üçgen 10⁻⁶ yuvarlama altında aynı.
- Ev: 4→3 bileşen, önceki global kaydırmanın 17 parçasına çıkmadı. Koruma bölgesindeki 14.740 üçgen aynı. Native bütün silüet kesişimi üç açıda ~0,06–0,60 puan düştü; alt taban küçük değişti. Duvar/çatı bölgesi bu koruma denetiminde aynı. Fotoğrafa göre fiziksel doğruluk iddia edilmedi.
- Dört gerçek GLB kapalı, en çok 24.626 üçgen, 12.301 köşe ve 641.236 bayt. Yerel R70.34 editörde 4/4 açma/ihraç, 8 GLB Khronos 0/0. Aynı kamera 12 gerçek nötr mesh görüntüsü; görselde bazı alt uçlar hâlâ ayrık. Donanım/Android/canlı kabulü yok.

[GLB ve görsel ZIP](https://drive.google.com/file/d/1nh9zJQbVPT5uaiIf6QVQZlpRltR8ZTR4/view) SHA-256 `bf7857a27d96cc2b2d6d7ac5de768cd5086c9828452df3505e2a9aeb21a1f7cc`. [Kaynak ZIP](https://drive.google.com/file/d/1n6LIDPxBo1w2zjERTuftYuV1Z6f76mhq/view) SHA-256 `448cda6e54cc2a102bbbba2b251175e9dfb720958757ba9c3e91d854efce61c3`. [Koşu adımları](../verification/f01/local-warp-lab/RUN.md).

F01 açık. Sırada aynı elle belirlenmiş bandı ayarlamadan farklı bir gerçek ince örnekte kontrol: başarı yoksa genel bölge kuralı oluşturma.
