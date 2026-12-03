# Forge F01: TripoSR'nin kendi görüntüsü ve GLB renk kodlaması

**Sonuç:** İki fotoğraf modelinde, GLB'ye yazılmış renk sayıları lineer kabul edilince TripoSR'nin kendi PNG görünümüne göre belirgin biçimde açılıyor. Sadece bu iki doğrulanmış model için denenen sRGB→lineer dışa aktarım adayı görünümü toparlıyor. Varsayılan üretim ve editör dosyası değişmedi.

At ve büst gerçek yerel TripoSR 128 ile yeniden üretildi; stok GLB SHA-256 ikisinde de önceki arşivle aynı. Aynı sahne kodundan üç native açı (0/90/180°) ve aynı kamera ışınlarıyla GLB'nin görünür üçgenleri, stok ve aday. Stok sahne ışığı yok, aynı kameranın en yakın yüzeyi, perspektif düzeltmeli ara değer. Beyaz hacim arka planı ve ana silüet erozyonla dışarıda. 648–2.021 ortak iç piksel/açı. 6 piksel erozyonla daha sıkı eşik de aynı sonucu verdi. RGB kanal başına 8-bit ölçeğinde ortalama mutlak fark, motorun kendi native renderına göre:

| Model | 0° stok → aday | 90° stok → aday | 180° stok → aday |
|---|---:|---:|---:|
| Bronz at | 84,19 → 17,71 | 81,02 → 15,19 | 81,05 → 13,60 |
| Büst | 61,02 → 11,59 | 72,56 → 12,43 | 74,38 → 9,19 |

Pinned TripoSR, native PIL çıktısında hacim rengini 255 ile çarpıyor; aynı modelin mesh yolu renk örneklerini Trimesh'e veriyor. [Khronos glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials) ise COLOR_0 değerlerini lineer çarpan olarak yorumlar. Ölçüm iki modelde bu kodlama uyuşmazlığını destekliyor. Mesh ve hacim farklı yüzey temsilleri olduğundan sonuçta sıfır fark beklenmez. Fotoğraf/gerçek malzeme kalibrasyonu, geometri ayrıntısı artışı veya başka sağlayıcılar için gamma değişimi iddiası yok.

Aday yalnızca iki bilinen SHA-256 dosyasını kabul eder. Eski BIN, konum, normal, indeks, üçgen, iskeletsiz yapı ve opak alfa aynen; yeni float renk erişimcisi. Üç guard testi. Adaylar ve gerçek R70.34 editöründen çıkan iki ihracın Khronos sonucu 0/0; 2/2 içe/dışa aktarım, ihraç RGB farkı 0. Görselde at ve büstün motor tonuna yaklaşması görüldü. Dosyalar 394.988→516.280 ve 428.724→560.400 bayt; küçük olsa da artış var, bu yüzden varsayılan üretime alınmadı. F01 açık, canlı ve fiziksel Android test edilmedi, F02 bekliyor.

- [GLB, gerçek ekranlar ve karşılaştırma](https://drive.google.com/file/d/1grgwzgJfOno17ZuKlbUd1S8ap1h2crbN/view), SHA-256 `659428307e76ccce506a1a8e20c28d7f79d9f9b0281a1e35db09eb5f70e5701c`.
- [Kaynak ve ölçümler](https://drive.google.com/file/d/1E5XKvBYW9NHMPtzIsHQOnmyxJVTzNjZw/view), SHA-256 `58972d6439fe1b82a7c60f610fde5d2f61df4b71a22ec9d3dcdb9bf0122cdd84`.
- [Tekrar koşma](../verification/f01/native-color-lab/RUN.md).

Sırada: üçüncü gerçek nesne ile doğrulama ve daha küçük bir aday; zaten lineer gelen GLB, dokulu/rigli çıktı ve başka sağlayıcılar kapsam dışı.
