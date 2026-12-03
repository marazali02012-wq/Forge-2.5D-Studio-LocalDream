# F01: Dokulu GLB için kayıpsız önizleme ve orijinal indirme

Kök neden önceki kayıtta iki gerçek GLB ile tekrarlandı: R70.34 dokulu dosyada COLOR_0 bekliyor; zorla ekleyince editör kaydı UV/dokuyu atıyor. Bu aday düzenleme formatına doku eklemiyor. Tek gömülü, sınırları doğrulanmış JPEG dokulu statik GLB'yi mevcut yerel görüntüleyicide açar, normal düzenleme sahnesine dokunmaz ve GLB'nin orijinal baytlarını indirir. Normal GLB yolu değişmez. Ham TripoSR girişi kullanıldığında yalnız önizleme yönü düzelir; kaydedilen orijinal değişmez.

| Kontrol | Gerçek sonuç |
|---|---|
| Dansçı ve aslan UV dosyaları | 2/2 çevrimdışı açılış; doku görüntülendi; giriş/indirme SHA-256 birebir; 23.792 ve 29.704 üçgen değişmedi |
| Dokusuz menteşe ve vazo | 2/2 normal düzenleme yolu ve dışa aktarma; üçgen sayısı aynı |
| Animasyon regresyonu | 1 gerçek robot, 5 klip; görüntülendi ve orijinal baytlar değişmeden indirildi |
| Bozuk giriş | 1/1 reddedildi; bozuk dosya önizleme açmadı |
| Khronos | 4 kayıt 0 hata/0 uyarı; 4 örnekte çevrimdışı ağ isteği 0 |
| /GÖRSEL-DENETİM | Gerçek Chrome'da model başına beş açı; ilk yatık sonuç düzeltildi. İnce kabartmanın kalitesi değişmedi. |

Başlangıç editörü SHA `1c3cd0cc8ade911e4210f08143c3513862e78fdfea9e00f7feb2f16b93445115`. Aday ve testler hem ZIP'te hem tekrar üretilebilir deney betiğinde kayıtlı. Genel dokulu geometri düzenleme ve editörün düzenlenmiş dosyayı UV/dokuyla dışa aktarması açık; bu çözüm orijinal dosyanın kaybını önler ama düzenleme desteği değildir. Stok kalite 3/24. Canlıya yayın, fiziksel Android ve ticari hazır onayı yok.

Görüntüleyici yön API'si: [model-viewer resmî dokümanı](https://modelviewer.dev/docs/#entrydocs-materials-attributes-orientation). Model girdileri: [Met dansçı](https://www.metmuseum.org/art/collection/search/206039) ve [Met aslan](https://www.metmuseum.org/art/collection/search/199513), CC0.

[Özel Drive: çalıştırılabilir HTML ve kanıtlar](https://drive.google.com/file/d/1kqIhj-EUJizVUxFurWZFLuFbTpCcMy4m/view), tekrar indirilen ZIP SHA-256 `6d19f5ec98fe1e11c3a37ee71fd039b39df08ba0eb4502fca6d8a379e47579d6`. Test GLB'leri [önceki özel arşivde](https://drive.google.com/file/d/1a3duuK0mjJNg_174MDkX8GyfHlgj3yN7/view).
