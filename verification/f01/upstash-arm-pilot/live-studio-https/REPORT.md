# F01 · Canlı Forge Studio fotoğraf → GLB

5 Aralık 2026 UTC. Önce [korumalı QA Studio](https://forge-upstash-relay-qa.onrender.com/qa/access), ardından Forge'un [ana alan adındaki davetli Studio](https://forge-r70-editor-preview.onrender.com/3d-test/) gerçek Chromium indirmesiyle doğrulandı. Chromium 393 × 852 dokunmatik görünümünde fotoğraf seçildi, **GLB üret**, **GLB indir** ve **Editörde aç** kullanıldı. Ölçüm dosya seçiminden indirilen GLB'nin tamamının diske kaydedilmesine kadar sürdü.

| Yüzey ve giriş | Süre | GLB boyutu | Üçgen | SHA-256 |
| --- | ---: | ---: | ---: | --- |
| QA, ilk CPU işi, 3024 × 4032 JPEG | 77,724 sn | 563.676 bayt | 21.628 | `22323dab3d094d1259f1ae22e21535c913ebb1a7aaaeb7b13b397ff971d9a8f9` |
| Ana adres, motor boşta bekledikten sonra, meyve fotoğrafı | 33,995 sn | 1.008.684 bayt | 38.752 | `45b5bc04e66d798d0d180d1a918420b779adcfbd021bb9e3b7c829c9057af8f1` |
| Ana adres, sonraki istek, 3024 × 4032 JPEG | 34,874 sn | 563.676 bayt | 21.628 | `22323dab3d094d1259f1ae22e21535c913ebb1a7aaaeb7b13b397ff971d9a8f9` |
| Ana adres, iPhone 14 Pro kamera JPEG’i, 4032 × 3024 | 38,576 sn | 381.468 bayt | 14.620 | `99a562d5cbf85ffc6994706698fd2c2303c2a60745e0fb945adea96378a29af7` |

İstekler 200 döndü. GLB 2.0 başlığı ve dosya boyutu, sunucunun SHA-256 başlığı ve bağımsız dosya SHA-256 hesabı eşleşti. Khronos her dosyada 0 hata, 0 uyarı ve 4 isteğe bağlı `bufferView.target` ipucu bildirdi. 5.944.816 bayt JPEG tarayıcıda 920.391 bayta küçültüldü ve işçide ölçüldü. Girdiler [OpenCV meyve fotoğrafı](https://github.com/opencv/opencv/blob/4.10.0/samples/data/fruits.jpg) ve [TripoSR kamera örneği](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/examples/captured.jpeg). TripoSR örneği cihaz modelini gösteren EXIF içermiyor. Ek denemede EXIF ile Apple iPhone 14 Pro olduğu doğrulanan 5.768.484 bayt orijinal fotoğraf 1.070.663 bayta küçültüldü ve işçide ölçüldü. Fotoğraf ve ondan türeyen `phone/` görsel kanıtları, yazar ノボホショコロトソ, CC BY-SA 4.0. [Orijinal fotoğraf ve atıf](https://commons.wikimedia.org/wiki/File:Skull_of_Equus_20230921-4.jpg) · [Lisans](https://creativecommons.org/licenses/by-sa/4.0/).

- QA · [İndirme](qa2/download.jpg) · [Editör](qa2/editor.jpg) · [Tarayıcı ölçümü](qa2/result.json).
- Ana adres, meyve · [İndirme](main1/download.jpg) · [Ön](main1/editor.jpg) · [Yan](main1/side.jpg) · [Arka](main1/back.jpg) · [Çapraz](main1/diagonal.jpg) · [Ölçüm](main1/result.json).
- Ana adres, büyük JPEG · [İndirme](main2/download.jpg) · [Ön](main2/editor.jpg) · [Yan](main2/side.jpg) · [Arka](main2/back.jpg) · [Çapraz](main2/diagonal.jpg) · [Ölçüm](main2/result.json).
- Ana adres, iPhone 14 Pro · [İndirme](phone/download.jpg) · [Ön](phone/editor.jpg) · [Yan](phone/side.jpg) · [Arka](phone/back.jpg) · [Çapraz](phone/diagonal.jpg) · [Ölçüm](phone/result.json).

İlk başarılı QA üretimi yeni yüklenen CPU çalışma ortamının ilk gerçek çıkarımıydı. Ana adresteki ilk istek önceki işin tamamlanmasından yaklaşık 118 saniye sonra, sonraki istek 17 saniye sonra başladı. Her iş ayrı bir TripoSR çıkarım süreci açtı. Dışarıdan HTTPS yoklaması yapan işçi geçici Codex Cloud CPU'daydı. Upstash kutusunun otomatik soğuk açılışı ve kalıcı CPU sunucusu doğrulanmadı. Fiziksel Android cihazla tarayıcı testi yapılmadı. İlk QA tarayıcı denemesi dosyayı diyalog açılmadan seçti ve yükleme başlatmadı. Kabul betiği diyalog görünürlüğünü bekleyince gerçek üretim geçti.

## Yayın ve erişim

- Kök R70.34 HTML, yayından önce ve sonra `1408ee749aba12de378078d47395bcbfd2803f28015e7b39bb5c7dbc09b63516` ile eşleşti. Chromium ana kökte AI/3D menüsünü açıp kapatabildi. Yayın `dep-dc9n1irm8hqs7391q5f0`, önceki yayın `dep-dc512rd6e07s7390td30`. [Ana adres yayın commit'i](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/commit/5e24ee7ead90e2f3475fbc89c27cbe5b2af6b59c).
- Mevcut outbound rölesi kendi test alanında kaldı. QA ağ akışı HttpOnly çerez kullanıyor. Ana adres yalnız kendi HTTPS kökenine CORS izni alıyor ve tek kullanımlık oturumunu sayfa belleğinde tutuyor. Davet URL parçası açılışta temizleniyor. Motor adresi veya üretim anahtarı için form alanı görünmüyor. Canlı kontroller izinli ön istek 204, yabancı köken 403 ve oturumsuz üretim 401. Sunucunun 5 MiB sınırı, tek etkin iş ve meşgulken 429 korunuyor. [Röle commit'i](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/commit/f9233655b206460ccfef3882cff649d91085143e).
- Önceki Upstash Basic katmanı tarayıcı CORS ön kontrolünü 403 ile kesiyordu. Son soğuk Upstash isteği 503 ile sonuçlandı. Geçici outbound işçisinin rölede kayıtlı yoklaması durduğunda `/health` 200 ve `worker_ready:false` döndü. İşçi yeniden yetkili HTTPS bağlantısı kurduktan sonra fotoğraflar kabul edildi ve GLB döndü. [Önceki 403](../RELAY.md) · [Önceki soğuk Upstash 503](../phone-outbound/REPORT.md).
- Geri alma: ana Render statik hizmette `FORGE_STUDIO_DISABLE_CANARY=1` ve yeniden derleme, yalnız `/3d-test/` çıktısını kaldırır. Bu ayarla yerel yayın derlemesi eski kökü bayt bayt üretti. Render'ın önceki dağıtımı yukarıda kayıtlı. Rölenin davet değişkenlerini boşaltmak erişimi, `FORGE_STUDIO_TEST_WORKER` değişkenini boşaltmak geçici işçi yetkisini geri alır. Ücretli hizmet açılmadı.

## Görsel denetim

Meyve modeli önde yüklenen fotoğraftaki renk ve ana formu taşıyor, arka çevrede tek görünümden tahmin edilen birleşmeler var. Oyuncak modelin önden ayırt edici şekli ve renkleri görülüyor, yan ve arkada ayrıntı azalıyor. iPhone fotoğrafındaki nesne önden ayırt edilebiliyor, arka yüz benzer ayrıntıyı taşımıyor. Bu çalışma bağlantı kabulünü kapsıyor. 3D kalite aşaması açılmadı.

45 yerel Python regresyonu ve tarayıcı betiğinin Node sözdizimi kontrolü geçti. [Gerçek tarayıcı kabul betiği](../../../../studio/direct-cpu/browser_live_acceptance.cjs). F01 açık. Kalıcı motor ve sağlayıcı uyku dönüşü açık.
