# F01: Fil ve sepet, maske ve ağ çözünürlüğü A/B

Girdiler: sabit CC0 Met [fil 205490](https://www.metmuseum.org/art/collection/search/205490) ve [sepet 186467](https://www.metmuseum.org/art/collection/search/186467). Kaynak arşiv, fotoğraf SHA-256 ve manifest doğrulandı. Test başına aynı U²-Netp maskesi, %85 kadraj, **aynı RGB ve tek ortak TripoSR latenti** kullanıldı. Yalnız ağ örnekleme 128→192, mevcut üretim ayarı değişmedi. Karşılaştırma satırları: 128, 192, yalnız sepet için dört manuel alfa deliği + 128. Sütunlar ön, çapraz, sol, sağ, arka.

| Girdi | 128 → 192 | Görsel sonuç |
|---|---|---|
| Fil | 21.796→51.564 üçgen; 3→2 bağlı bileşen | Yan boşluk maskede ve çıktıda var; iki merkezi ayak kaynak ön izdüşümünde de örtüşüyor, 192 dört ayrı ayağı güvenilir biçimde kurmadı. Ayrı diş/bacak biçiminin tek fotoğrafla doğrulanamadığı yerler var. |
| Sepet | 40.678→104.546 üçgen; 16→121 bağlı bileşen | Maskede cam örgü araları dolu. 192 daha sık kabartma üretti fakat açık örgüyü geri getirmedi; ağ daha parçalı. |

Sepet manuel kontrolünde dört işaretin alfa değeri 254/255'ten 0'a indirildi; maskenin yalnız 933 pikseli (%0,288) değişti. Bu sınırlı 2B düzeltme 128'de görünür açık örgüyü geri getirmedi. Otomatik maske başarısı ya da bütün deliklerin düzeltilmesi gibi yorumlanmamalı. Maske açık ara için ipucu kaybediyor; mevcut 3B çıkarım bu sınırlı ipucunu da delik olarak korumuyor. Bir sonraki olası kalite çalışması tüm şeffaf boşlukları işaretleyen bağımsız maske ve ardından az sayıdaki seçilmiş boşluğun 3B ölçümü; daha yüksek çözünürlüğü tek başına tekrar denemek yok.

Gerçek R70.34 editör 5/5 açma ve dışa aktarma, 10 GLB Khronos 0 hata/0 uyarı; üçgenler korunuyor. Yeni yerel 128 kontrolleri önceki stokla aynı index sırası ve aynı üçgen sayısına sahip ancak GLB SHA birebir değil (en büyük konum farkı fil 0,0000029, sepet 0,000106). Bu yüzden A/B aynı koşudaki 128 ve 192 arasında yapıldı. Fil ve sepet görsel kabulü değişmedi; F01, canlı ve Android durumu açık.

[Özel Drive ZIP, beş açı ve GLB](https://drive.google.com/file/d/11qe7o1niAhcDz5i2Q27ivtsjZFEUDxml/view); tekrar indirilen SHA-256 `a789cc63c696cb3c24057650ed64bafc29bf481f893983fb6e3ea80276253e57`.
