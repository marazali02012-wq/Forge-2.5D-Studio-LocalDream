# F01 Sabit set 23–24 ve önceki iki GLB üzerinde UV deneyi

Manifest SHA-256 `fff2aa01f24a577491844f372966953ac58f119358a5b0cfc0fa7e71ca1166d5`. İki kaynak arşiv baytının SHA-256 değeri doğrulandı; TripoSR CPU128 %85 kadraj ve aynı ağırlıklar kullanıldı. Beş açı.

- 23 Vazo: **ret**. Dış silüet tanınıyor; çıkıntılı köşeler ve ayaklar yumuşuyor, ortadaki resimli kartuş tanınmıyor. Deneysel stok 45.270 üçgen; teknik açılabilmesi mobil performans kanıtı değildir.
- 24 Menteşe: **ret**. Ana çubuk kalıyor; spiral uçlar diskleşiyor, sağ uçta ayrık parça oluşuyor. 4.582 üçgen.
- 2/2 gerçek R70.34 editörü, 4 Khronos GLB **0 hata ve 0 uyarı**. Toplam stok **3/24**, 26 denenmedi. Canlı ve Android denenmedi.
- Kaynaklar: [The Met, vazo 202191](https://www.metmuseum.org/art/collection/search/202191), [Wikimedia/The Met, menteşe 216812](https://commons.wikimedia.org/wiki/File:Door_Hinge_MET_216812.jpg), CC0.

## İki gerçek GLB'de UV doku A/B
- 21 dansçı ve 22 aslanın stok GLB'leri; Astra dalına yazmadan yerel `forge_texture.py` + xatlas 0.0.11, 1024² JPEG. Girdi işlenmiş RGB piksel piksel aynı; her üçgenin konum köşeleri aynı. 19.083/23.459 UV köşesi, 23.792/29.704 üçgen. Fotoğraftan örneklenen 85.289/78.648 texel; geri kalanı stok mesh renklerinden. Yeni arka görünüş gözlenmiş gibi sunulmuyor.
- Aynı kamerada beş açı: Dansçı önde bazı çiçek renklerini, aslan önde bazı sarı/mavi renkleri geri alıyor. Etek kabartması ve yele anatomisi hâlâ silik; önde de ayrıntılar tam değil. Görsel kabul yok.
- **Birinci teknik engel:** İki dokulu GLB Khronos 0 hata/0 uyarı, ama R70.34 çevrimdışı editöründe **0/2 içe aktarım**. Üretici çift renk çarpımını önlemek için `_FORGE_COLOR` yazıyor; editör doku varken `COLOR_0` yoksa reddediyor. Hata: “Dokulu veya şeffaf malzeme desteklenmiyor (dokulu GLB yalnız köşe rengiyle birlikte açılır)”.
- **İkinci teknik engel:** Yalnız tanı amaçlı GLB JSON cinsinden aynı erişime `COLOR_0` adı da verildi (dokuyla çift tint riski, çözüm olarak kullanılmaz). İki kopya da açıldı ve Khronos temiz dışa aktarıldı, ancak **2/2 çıkışta doku sayısı 1'den 0'a düştü**. Sadece alan adını değiştirmek doku desteğini tamamlamıyor.
- Karar: Varsayılana veya canlıya alınmadı. Geliştirme için olası iki ayrı yol: dokulu dosyayı değiştirmeyen bakım modu ile salt önizleme/indirme; ya da UV ve dokuyu editör veri modelinde saklayan gerçek gidiş-dönüş yolu. İkisi de bu koşuda uygulanmadı. Sıradaki sabit stok sıra 25–26; doku hattı kabulü ayrı tutulmalı.

[Özel Drive ZIP](https://drive.google.com/file/d/1a3duuK0mjJNg_174MDkX8GyfHlgj3yN7/view); geri indirme birebir doğrulandı. SHA-256: `4ca57d743dc3051245d37f24148887cc9742fd31d1cd17e426191e312e0bde53`.
