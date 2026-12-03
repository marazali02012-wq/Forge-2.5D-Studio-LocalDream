# Forge F01: Arka oyuk tek fotoğrafın açısıyla düzeliyor mu?

Kaynak: [Cosimo I büstü, The Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/207699), Wrightsman Fund, 1987, [Open Access CC0](https://www.metmuseum.org/policies/image-resources). Fotoğraf dizisi ve doğrulanmış SHA'lar önceki [lisans manifestinde](../verification/f01/shape-reference-lab/manifest.json). Eski DP242104 çıktısı Drive'dan checksum ile geri alındı, yeniden üretilmedi. Yeni üç girdi ayrı ayrı aynı 128 CPU TripoSR zincirinden geçti:

| Girdi | Üçgen | Arkanın yorumu |
| --- | ---: | --- |
| Eski ön/çapraz DP242104 | 16.438 | Oyuk yerine dışa dolgun yüz |
| Yeni öne yakın DP242105 | 15.464 | Arka oyuk geri gelmedi |
| Yeni yan/çapraz DT5748 | 19.956 | Genel kalıp var; arka oyuk geri gelmedi |
| Gerçek arka DP242106 | 17.172 | Görünen oyuk ve orta destek kısmen geldi; önden artık daha az ayrıntı var |

Dört bağımsız GLB'nin aynı ölçek kuralıyla beşer Blender görünümü alındı; arka fotoğraf ve tahmin edilen arka yüzler ayrı gösterildi. Arka kontrolün oyuk görünümü **görünmeyen bölge tahmini değildir**; fotoğraf o bölgeyi modele doğrudan gösterdi. Başka açılardan tek başına üretim arka oyuğu geri getirmedi. Ön/yan görünen ince ayrıntılar hâlâ yumuşak.

**Derinlik kontrolü:** Boyuta göre normalize arka ortografik kesitte, her yarının iç paneli orta destek ve dış kenardan daha geride ise işaret pozitif. Nominal açıda alt panel, eski önde sol/sağ -0,045/-0,039 H, yeni önde +0,003/-0,111 H, yanda -0,117/-0,042 H. Arka fotoğrafı girdi verince +0,029/+0,022 H, fakat üst panel pozitif değil; ±15° taramasında iki taraflı sonuç kararlı değil. Ölçü yalnız üretilen ağda yerel oyuk göstergesidir; fotoğrafın fiziksel derinliği veya rekonstrüksiyon doğruluk yüzdesi değildir. Kamera ölçeği/yaw ölçümü geometriyi değiştirmedi.

**DENETİM:** Üç gerçek yeni statik GLB, mevcut eski kaynak dahil dört Khronos doğrulaması 0 hata/0 uyarı; COLOR_0 ve statik, cilt/iskelet/animasyon yok. İki yapay matematik denetimi yalnız ölçüm algoritmasına ait: ışın en yakın yüzeyi alır ve kenardan görülen sıfır alanlı üçgeni saymaz. Karttaki modeller gerçek GLB renderlarıdır. Android, canlı ve Astra değişmedi. Arkayı doğru tahmin ettik denmez, görülmeyen geometri için çalışan yeni aday yok. F01 açık; F02 ve çoklu girdi birleştirme yok.
