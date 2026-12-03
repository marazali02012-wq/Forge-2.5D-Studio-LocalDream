# Forge F01 — 08/09/10 sabit set ve hedef seçimi testi

50 kaynağın SHA-256 ile doğrulanmış Drive arşivinden alınan üç dosya. TripoSR CPU 128, %85, stok arka plan ayırıcı. Beş gerçek açı ve R70.34 çevrimdışı aç/kaydet 3/3; giriş ve çıkışlarda 6 Khronos 0 hata / 0 uyarı.

- **08 / sürahi, Met 15549: görsel ret.** Kulp boşluğu ve ağız duruyor, ancak yeşil yaprak motifleri biçimlerini kaybetti ve ön yüz pürüzlü. 28.144 üçgen. [The Met, CC0](https://www.metmuseum.org/art/collection/search/15549).
- **09 / cep saati, W81050804: görsel ret.** Yuvarlak gövde, üst halka ve açık kapak korunuyor; görünür mekanik çarklar yüzeyde kabartı kümelerine döndü. 33.530 üçgen. Kaynak fotoğraf: [Franz van Duns, CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Longines_4_Grand_Prix_pocket_watch_-_clockwork_visible_-_enhanced_resolution_DSF3402-PSMS.jpg). Bu paketteki saat türevleri [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **10 / mimari maket, W14658402: stok görsel ret.** Hazırlanmış motor girdisinde otomatik maske, yapıyı neredeyse silip sağdaki ziyaretçiyi korudu. Stok GLB maket yerine ziyaretçi silüeti üretti. 2.548 üçgen. Kaynak: [I'm nonpartisan, CC0](https://commons.wikimedia.org/wiki/File:Architectural_model_of_the_Baha%27i_House_of_Worship.JPG).

## Aynı 10. fotoğrafta ayrı hedef seçimi

Yalnız bu tanı için kaynağın [0,0,686,720] bölümünü seçtim; özgün 960×720 fotoğraf değişmedi ve sabit skor güncellenmedi. Aynı stok maske/model/kadrajla çekilen ikinci gerçek GLB artık maketi, merkez kubbeyi ve giriş sıralarını oluşturdu. Arka hacim hâlâ pürüzlü, cephe detayları yumuşak; tam kabul veya genel otomatik hedef düzeltmesi değil. 36.310 üçgen; gerçek editör 1/1, iki Khronos 0/0. Sonuç, yanlış nesne seçiminin en azından bu girdide geometri motorundan önce oluştuğunu doğruluyor.

Sabit stok koşulu **0/10 tam görsel kabul**, 40 girdi henüz denenmedi. Önceki 50 fotoğraflık arşiv %100 SHA doğrulaması yalnız kaynak bütünlüğü. Üretim varsayılanı, canlı, Android ve F02 değişmedi.

Özel ZIP SHA-256 (yerel ve Drive): `85d085de34f65109844e818f898572cf5f11afb3a137faf9cbc5bc12ef5b21ad`.
