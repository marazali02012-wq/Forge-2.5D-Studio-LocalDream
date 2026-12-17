# Local Dream · Realme C55 (kişisel QA)
 
**Durum:** Deneme kiti, Studio üretim motoru değil. Cihazda uygulama, HTTP bağlantısı,
gerçek portre, süre, RAM, ısı ve çevrimdışı çalışma henüz doğrulanmadı. Ücretli servis,
hesap, API anahtarı veya LAN sunucusu gerekmez. Modeli ilk kez indirirken internet gerekir.
 
- [Local Dream v2.8.1](https://github.com/xororz/local-dream/releases/tag/v2.8.1):
  Android 9+ ve arm64-v8a. Kodun [CC BY-NC 4.0 lisansı](https://github.com/xororz/local-dream/blob/v2.8.1/LICENSE)
  ticari uygulamaya gömmek için yeterli değil; yazılı ticari izin olmadan kaynak/ikili dosya paketlenmez.
  Model ağırlığının ve çıktı kullanımının şartlarını ayrıca incele. Bu klasör upstream kodu veya ağırlığı içermez.
- [Realme C55 resmî özellikleri](https://www.realme.com/global/realme-c55/specs):
  Helio G88, Mali-G52, 6/8 GB. Bu işlemcide Snapdragon NPU yolu yok.
  [Bazı MediaTek cihazlarda GPU çıktısı bozulabiliyor](https://ld.chino.icu/known-issues);
  GPU uyumluluğunu cihaz üstünde kanıtlamadan CPU varsayımını değiştirme.
- [CPU/GPU model listesi](https://ld.chino.icu/models/): ilk karşılaştırma için MNN/W8
  SD 1.5 tabanlı Absolute Reality bir aday. Kararlı sürümün katalog kodunda CPU için
  Absolute Reality ve Anything V5 ayrı ayrı yaklaşık 1,2 GB indirme olarak listeleniyor;
  açılan model dosyaları da alan ister. [Sürüm kataloğu](https://github.com/xororz/local-dream/blob/v2.8.1/app/src/main/java/io/github/xororz/localdream/data/Model.kt#L808-L827).
  Model sürümünü ve mümkünse model özetini kaydet;
  bu seçim oyuna koyma izni anlamına gelmez. Hafif bir model ancak tam MNN paketi ve model
  şartları doğrulanırsa karşılaştırılsın. Önceki Tiny-SD CPU sonucu kalite sınırını geçmedi;
  Diffusers ağırlığını doğrudan Local Dream paketi sayma. SDXL'i C55 ile ilk test yapma;
  NPU'suz SDXL ayrı ön sürüm yoludur.
 
## Telefonda kabul sırası
 
1. Resmî sürümü aç. İndirme tamamlandıktan sonra bir CPU modeli seç ve **LAN/Device Link
   Host modu kapalı** kalsın. Uçak modunu aç. Üretimi önce Local Dream ekranından 384×384
   ile dene. Uygulama kapanırsa veya çıktı bozuksa daha büyük boyuta geçme.
2. [Yerel API](https://ld.chino.icu/features/http-api) model yüklenince yalnız aynı telefondaki
   `127.0.0.1:8081` üzerinden kullanılır. Arayüz yalnız kare sunuyorsa 512×768'i aynı telefon
   üstündeki deneme kitiyle dene. Kare `size` alanını gönderme: `width=512`, `height=768`
   değerlerini ezebilir. Upstream koduna göre mümkün olan boyut, fiziksel telefonda başarı demek değil.
3. Başlangıç/bitiriş sürelerini ve çözünürlüğü kaydet. CPU/GPU modu, model, seed ve sampler
   değişmedikçe sonuçları kıyasla. Sıcaklık veya cihazın kapanmasını ayrı not et. Model sürecinin
   tepe belleğine erişemiyorsan “ölçülmedi” yaz; Termux/Node belleğini model belleği diye raporlama.
4. PNG'yi yerel kaydet; WebP dönüşümünden sonra 512×768 olduğunu ve yeniden açıldığını doğrula.
   Görünür filigranı kontrol et. Görünmeyen işaret bulunmadığını iddia etme.
5. 96×144 ölçekte yüz/göz, yeşil iksir ve dış hat ilk bakışta ayrışmalı; el/anatomi düzgün olmalı.
   Tam boy tek başına kusur değil. Arka plan ve efektler karakteri örtüyorsa sonuç reddedilir.
 
## Sabit TR/EN deneme çifti
 
TR: Savaş kartı için özgün fantastik zehir simyacısı, yetişkin erkek. Tunç yarım maske,
aydınlık gözler, katmanlı zeytin yeşili deri zırh. Göğüs hizasında tek şişe parlak yeşil iksir.
Arka planda loş ve sade bir taş eczane. Belirgin dış hat, ayrıntılı metal ve deri, yazısız,
çerçevesiz, dikey 2:3.
 
EN: Original fantasy poison alchemist for a battle card, adult man. Bronze half mask,
well-lit eyes, layered olive-green leather armor. One flask of bright green poison held
at chest level. Quiet dim stone apothecary behind him. Clear silhouette, detailed metal
and leather, no text, no frame, vertical 2:3.
 
İki istemde negatif istem, seed (ör. 83511), sampler, CFG, adım sayısı, model, işlemci ve
boyut aynı olmalı. Üretimden önce token sınırını denetle. Bu bir ölçüm şablonu; sonuç veya
ticari kullanım izni değil.
