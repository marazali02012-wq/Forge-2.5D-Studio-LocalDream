# F01: ücretsiz yerel kalite testi (03.12.2026)

## Sonuç: 0/2 görsel kabul, seçili zor örneklerin toplamı 0/4

- [The Met 27498](https://www.metmuseum.org/art/collection/search/27498), bıçağı olmayan süslü kabza: maske ağız boşluğunu ve ön kabartıyı görünür bırakıyor. Native görünümde kabartma yumuşuyor ancak delik ve motifler hâlâ seçiliyor. 128 GLB'de ağız boşluğu ve uç ayrıntıları kapanıyor, kabartma silikleşiyor. Yan/çapraz görünüşte yüzey basitleşmesi belirgin. İkinci müze fotoğrafı sadece kör arka yüz denetimi için referans, motora verilmedi.
- [The Met 247868](https://www.metmuseum.org/art/collection/search/247868), bronz heykel: duruş ve kol-gövde aralıkları korunuyor; yüzde ve açık elin şeklinde ham motor görünümünde yumuşama başlıyor, 128 GLB'de ayrım daha da kayboluyor. Kaide yüzeyinde dalgalanma oluşuyor. Kaynak fotoğrafta görünmeyen tekil parmaklar kabul şartı değil.
- İki örnek aynı ücretsiz yerel CPU TripoSR, 128. Ön/fotoğraf yönü, arka, sol, sağ, çapraz gerçek render. R70.34 gerçek editöründe 2/2 açıldı ve dışa aktarıldı, stok/ışıklandırmasız aynı görüşte kıyaslandı. Aydınlatmayı kaldırmak tonu değiştiriyor ama kayıp şekli geri getirmiyor. Ham/yeniden aktarılan dört GLB: her birinde Khronos 0 hata, 0 uyarı. İçe aktarım renk farkı 0; aynı üçgen köşelerinde dışa aktarım azami COLOR_0 farkı 2,969×10⁻⁸ (0–1 ölçeği). Teknik geçiş görsel kabul değildir.
- Dört girdi değişik ve kasıtlı zor, 0/4 bir genel başarı oranı değil. 45/50 hedefi henüz ölçülmedi. GPU alternatiflerinde önceki engel hâlâ çözülmüş sayılmaz. Android / canlı test yapılmadı; üretim kodu ve varsayılanlar değişmedi. F01 açık.
- Sırada: 50 girdiyi sonuçtan önce sınıflara göre sabitle ve ücretsiz yerel ölçümü sürdür. Fotoğrafı korunmuş ayrıntı ile GLB'ye dönüşümde kaybolan ayrıntıyı ayrı puanla. Önce aynı geometrinin yüzey görünümü kaybını ölç; yalnız tekrar edilebilir kazanç varsa aday al.

## Kanıt paketi

- Özel Drive dosyası: `1QUoDFpmlzXmZEaoBHZb9qTT4ZL6K4pQA` (paylaşım izni değiştirilmedi).
- ZIP SHA-256 (yerel ve Drive aynı): `3d2e44b53688b2cac060e27ae9117a98b890a145e5c08b3f7f897d45db540d32`.
- Kabza: 3.596 köşe, 7.188 üçgen, 188.236 bayt. Ham SHA-256 `7080d102248c0f0867e95aa99b9976225ef7a5253cc4aecf460630314a1fcd2a`.
- Heykel: 5.963 köşe, 11.926 üçgen, 311.368 bayt. Ham SHA-256 `5f58584726f030707df38e428ffd8d230fa5ea679ce25fe6fa2164c5c1502833`.
