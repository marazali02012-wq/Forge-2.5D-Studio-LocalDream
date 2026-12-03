# F01: ücretsiz Hunyuan3D-2mini-Turbo geometri karşılaştırması

## Kanıt
- The Met 197033 savaşçı ve 205648 Mercury, CC0. Daha önceki iki zor pilot girdisinin aynı RGBA kesitleri ve TripoSR 128 referansları. Yeni iki benzersiz girdi sayılmaz.
- Tencent [resmî ücretsiz demo](https://huggingface.co/spaces/tencent/Hunyuan3D-2mini-Turbo) şekil modu, 5 adım / 256 çözünürlük / seed 1234, ikinci maske kapalı. Gerçek iki GLB indirildi. SF3D resmî demo denemesi HTTP 200 iş kimliği verdi, SSE error ile bitti; GLB çıkmadı. Ücretli erişim kullanılmadı.
- Nötr hizalanmış beş görünüş: fotoğraf yönü, çapraz, iki yan, arka. Savaşçıda saç, yüz, kol boşluğu ve zırh çizgileri TripoSR'dan daha okunur; ağ küçültmede görünür fark büyük ölçüde korunuyor. Mercury'nin gövdesi ve pozu toparlanıyor ama tutulan ince asa önde elde birleşmiyor; tam görsel kabul yok. İki aday da renk/doku üretmedi. Arka görüntü fiziksel arka fotoğrafla doğrulanmadı.

## GLB istatistik ve uyumluluk (dosya accessor'ü, servis etiketinden bağımsız)
| Örnek | Ham üçgen / köşe | Deneysel küçük dosya | Forge R70.34 |
| --- | --- | --- | --- |
| Savaşçı | 458.784 / 143.889 | 36.000 üçgen, 17.994 köşe, 648.748 bayt | Aç/dışa aktar başarılı |
| Mercury | 131.706 / 46.555 | 36.000 üçgen, 17.994 köşe, 648.748 bayt | Aç/dışa aktar başarılı |

Ham dosyalar NORMAL içermediği için stok Forge editörü ikisini de reddetti; Khronos'ta hata/uyarı yok ama dejenere üçgen bilgisi var. Blender ilk azaltımı düz normalden dolayı yaklaşık 108 bin dosya köşesi üretti ve editör limitine takıldı. Dönüşümü geometriye uygula + yüzleri düzgün normallerle aktar adayı editör kodu değiştirilmeden geçti: 2/2 gerçek aç/kaydet, iki giriş ve iki dışa aktarımın her birinde Khronos 0 hata ve 0 uyarı. Dışa aktarımda 36.000 üçgen korunuyor. Tam şekil, gerçek renk, Android, rig, animasyon, canlı veya ticari kabul değildir.

## Karar
- Geometri adayı korunacak. Stok üretim değiştirilmedi; otomatik sağlayıcı/öncelik değiştirilmedi. Renk ve ince nesnelerde sorun çözülmeden F01 kapatılmaz.
- Tencent [model lisansı](https://huggingface.co/tencent/Hunyuan3D-2mini/blob/main/LICENSE) standart sınırsız izin değildir; değerlendirme adayını ülke ve ticari kullanım şartları doğrulanmadan dağıtma veya ürün altyapısına bağlama.
- Sırada: yeni kaynakla önkayıt setinin eksik 22 girdisi; 28 görselin köken/lisans/SHA'sı doğrulandı, set henüz tamam değil. Yardımcı maske A/B'sinin ilk birleşik çalışması sinyal 9 ile kesildi; sonucu geçerli sayılmaz. Ayrı süreçle tekrar et, 85% kadraj korunur. Geometri adayının aynı girdilerde gerçek doku/renk kazanımı, sonra yeni kategoriler; F02'ye geçme.

## Kanıt bütünlüğü

Özel Drive ZIP'i yerel ve uzak SHA-256 eşleşti: `95dedc8eccc0d15cf7c31de212c679c2152150b4da068b885d2a54e0fea476da`.

## Dokulu mod ek kontrolü

Aynı savaşçı kesiti, aynı ayarlarla resmî ücretsiz `generation_all` çağrısı HTTP 200 ve gerçek iş kimliği verdi; olay akışı `error` (neden belirtilmedi). Dokulu GLB çıkmadı. Şekil modu başarısı doku başarısı değildir; ücretli yükseltme yapılmadı.
