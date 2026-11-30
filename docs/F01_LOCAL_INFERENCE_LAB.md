# F01 — yerel üretim hızlandırma laboratuvarı (30 Kasım 2026)
Kullanıcının isteği: Açık kaynak uygulamalardan işe yarar bileşenleri topla, yerel GPU/CPU yolunu dene; fiziksel telefon gerektiğinde bildir. F02'ye geçilmez. CANLI M2 ve kullanıcıya ait aktif Kaggle oturumu değiştirilmez.
- Local Dream: CC-BY-NC-4.0. Ticari hedef nedeniyle kaynak kodu alınmadı; bağımsız mimari referansı.
- Android Image to 3D Model / mobai-assist: Play mağazası açıklaması ve public TripoSR ONNX ağırlıkları bulundu; uygulamanın kaynak kodu/izinleri doğrulanmadı, APK sökülmedi.
- MNN Apache-2.0, ncnn BSD-3-Clause (üçüncü taraf istisnalar), TripoSR MIT ve Meshoptimizer MIT: kesin upstream commit ve gerçek lisans metinleri kaydedildi. Henüz runtime entegre edilmedi.
- Birinci deney: küçük gerçek TripoSR ONNX FP32 ve INT8 decoder dosyaları, immutable revision ve hash doğrulama; aynı giriş üzerinde CPU çıkarımı, boyut, zaman ve sayısal fark. Bu test geometri üretmez, telefon GPU'sunu doğrulamaz.
- Aday encoder yaklaşık 1,6 GB; ayrı WebGPU FP16 export yaklaşık 839 MB toplam. RAM kullanımını bilmeden telefona indirme/yükleme yok.
- Kapanış kapıları: encoder + decoder gerçek yeni fotoğraf, geçerli GLB, 6 açı, model kalitesi karşılaştırması, gerçek RAM/süre/sıcaklık ve Realme C55 GPU uyumluluğu. Sıradaki adım gerçek decoder raporuna göre encoder yolu; başarısız olursa resmi MIT TripoSR'dan kendi export.
- Canlı sistemde değişiklik/ücretli kaynak/üretim hakkı tüketimi yok. Bu ayrı dal üretim dalına birleştirilmeyecek.


## 30 Kasım — ilk decoder ve hafif encoder
CI 46351609007 başarılı: FP32 173545 bayt / 0.0496 ms, INT8 67693 bayt / 0.0842 ms (32 nokta, Linux x64 CPU, 2 thread). Density göreli L2 0.00164, renk 0.10850; kalite onayı yok. 1.678 GB encoder indirilmedi. Arm bağımsız mobil TripoSR denemesi 15.336 s raporluyor (Realme C55 ölçümü değil): https://developer.arm.com/community/arm-community-blogs/b/mobile-graphics-and-gaming-blog/posts/can-mobile-phones-generate-a-3d-object-at-game-runtime-in-unity-here-is-what-actually-happens . QtMeshEditor MIT INT8 encoder ~430 MB, decoder sözleşmesi açık: https://huggingface.co/fernandotonon/QtMeshEditor-triposr-onnx . Gerçek CC0 Saint George fotoğrafı ile 96³ tam çıkarım testi, GLB yeniden okuma, validator ve altı açı görseli eklendi. Arka plan temizleme bu deneyde yalnız alfa mevcutsa yapılır; kalite kabulü değil. Canlıya dokunulmadı.


## 30 Kasım — ilk tam INT8 üretim ve görsel ret
CI [46352005225](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46352005225) başarılı. Gerçek encoder 436065556 bayt; 16,77 sn Linux CPU (indirme hariç), 1754,8 MiB tepe RSS; 28874 üçgen, 578672 bayt, kapalı yüzey. Khronos 0 hata, 0 uyarı, 3 bufferView.target ipucu. Altı açı gerçek PNG'si insan tarafından değil, asistan tarafından görsel olarak incelendi: fotoğraf arka planı kutu duvarları/çatı oluşturuyor; kalite RED. [Orijinal çıktı](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46352005225/artifacts/15346239857). Aynı gerçek görsel ve aynı sabit model revizyonu, mevcut BiRefNet-lite ONNX otomatik alfa sistemi ile tekrar çalıştırılacak. Referans kesiti olmayan fotoğrafı otomatik maske olmadan üretime kabul etmiyoruz. Telefon ve GPU testi açık; canlı değiştirilmedi.

## Android çalışma zamanı uyumluluk kapısı
ONNX Runtime resmi mobil dokümanına göre INT8 için önce CPU EP denenir; NNAPI/XNNPACK desteklenmeyen operatörler nedeniyle bölünmüş yürütmede yavaşlayabilir. Kaynak: https://onnxruntime.ai/docs/tutorials/mobile/ ve https://onnxruntime.ai/docs/execution-providers/NNAPI-ExecutionProvider.html . Sabit INT8 encoder ve decoder üzerindeki gerçek operatör/dtype/opset listesi ve ORT mobil uyumluluk aracı raporu otomatik çıkarılır. Bu statik analizdir; fiziksel GPU testi veya hız garantisi değildir. Maske düzeltmesinin görsel kabulü ve telefon testi açık kalır.

## 30 Kasım — kaynak toplama ve gerçek cutout düzeltme
CI 46352356378 gerçek BiRefNet-lite + INT8 üretimi tamamladı: maske 11,902 s (model yükleme dahil), üretim 7,384 s (weight download hariç), 10648 üçgen, 213832 bayt, 1801 MiB peak RSS, Khronos 0/0 ve kapalı yüzey. Altı açı incelendi: arka plan kutusu yok, ön/arka ters görünüyor, ince zırh detayları yumuşak; kalite tam onaylanmadı. Android statik CI 46352534433: NNAPI encoder 826/2851 düğüm, 212 partition; decoder 18/79, 3 partition; CPU önerildi, fiziksel ölçüm değil. [Kaynak havuzu](FORGE_KESIM_PARCA_KAYNAK_HAVUZU.md). OpenCV 4.11 tabanlı sınırlı guided alpha ve GrabCut araçları, gerçek maske A/B görseli, kesin alfa/RGB koruması, kontrollü sentetik birim testi, gerçek 3D zinciri ve mevcut forge_orient kapısı eklendi. Entegrasyon/kalite sonucu bekleniyor. F02 kabulü açık; canlı sistem değişmedi.

## OpenCV ve yön kapısı sonuçları
CI 46353047162: OpenCV gerçek maske 0.0895 sn, fixture GrabCut IoU 1.0 (sentetik; gerçek kullanıcı başarısı değil), gerçek alfa %26.3022 -> %26.2978. İki arka planlı A/B ve altı açı indirildi, görsel incelemede otomatik filtre belirgin iyileşme vermedi; zorunlu zincirden çıkarıldı, isteğe bağlı araç olarak kaynak dosyası korundu. Mevcut forge_orient 180 derece döndürdü: 0.6219 -> 0.7219 siluet IoU, ön düzeldi. GLB 10564 üçgen, Khronos 0 hata/uyarı, 3 ipucu; ince zırh ve mızrak kusurları devam ediyor. [Kanıt](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46353047162/artifacts/15347321874). PyMatting ve OpenCV karşılaştırması gerçek referans alfa kompozitlerinde eklendi; MAE en az %5 iyileşme, IoU/ince detay kaybı sınırı, görsel denetim. Test bekliyor; varsayılan PyMatting değil. Fiziksel Android ve kalite kabulü açık.

## Dokunmalı seçim eleme testi
Mevcut tap_select.js zaten SAM2.1 tiny FP16 (~77 MB) ile yerel nokta ve negatif nokta seçimi sağlıyor. MobileSAM R50/R51 araştırması da mevcut; ikinci araç körlemesine kurulmaz. EfficientSAM-Ti Apache-2.0 ONNX 41.4 MB, sabit HF revizyon 1cf49585c39567bfc49e991ab8eb31f491ad4877 ve SHA256 doğrulamalı. Kaynak: https://huggingface.co/yunyangx/EfficientSAM/blob/1cf49585c39567bfc49e991ab8eb31f491ad4877/efficientsam_ti.onnx . Üç gerçek TripoSR alfa örneği kontrollü arka planla kompozitlenir, aynı pozitif/negatif noktalar iki motora girer, aday maskesi gerçek alfa ile seçilmez; mevcut Forge seçim kuralı kullanılır. IoU, recall, tıklama doğruluğu, süre/RAM ve overlay karşılaştırması; CPU masaüstü ve kontrollü görüntüler, telefon/genel fotoğraf garantisi yok. Sonuç bekleniyor, canlıya entegrasyon yok.

## 30 Kasım — gerçek karşılaştırma ve eleme
CI 46353714097: OpenCV ve PyMatting iki referansın birinde kabul eşiğini geçti (chair), izci çizimindeki eksik bacağı ikisi de geri getirmedi; ikisi de varsayılan değil. CI 46353890035: gerçek SAM2 ve EfficientSAM maskeleri üç örnekte başarıyla üretildi, puanlayıcı RGB SAM2 PNG ile tek kanal maskeyi karşılaştırdığı için hata verdi. İndirilen gerçek artefaktlar (15347328655) yerel Python ile gri tonlu okunup yeniden puanlandı ve overlay görselleri incelendi. IoU SAM2/EfficientSAM: chair 0.1719/0.2195, flamingo 0.8638/0.6417, hamburger 0.0702/0.0173. EfficientSAM hamburger negatif dokunuşu ihlal etti; daha hızlı ve düşük RAM olsa da kalitesi üstün değil, varsayılan SAM2 değiştirilmedi. Tek pozitif tıklama sandalye sırtı/hamburger iç parçasını seçiyor. Puanlama kanal hatası giderildi, aynı gerçek kaynaklarda 1 ve 3 pozitif nokta + negatif nokta A/B eklendi; tekrar CI sonucu bekleniyor. CI 46353714004 varsayılan BiRefNet + yön + INT8: 7.858 s, 10648 üçgen, kapalı mesh, 213832 bayt, 180 derece yön düzeltmesi, validator geçti. Fiziksel Android, yüksek detay ve F02 kabulü açık.

## 30 Kasım 07:45 TSİ oturumu — gerçek çok nokta ve GrabCut A/B

Kaynak: [CI 46354292711](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46354292711), [54 dosyalı gerçek artifact 15347965752](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46354292711/artifacts/15347965752). Artifact indirildi, altı karşılaştırma görseli incelendi. CI 46354292735 de başarılı. Üç nesne, kontrollü arka plan kompoziti; referans alfa test tıklamalarını oluşturmak ve puanlamak için kullanıldı, model girdisi değil.

| Vaka | SAM2 IoU | EfficientSAM IoU | SAM2 + GrabCut | EfficientSAM + GrabCut |
|---|---:|---:|---:|---:|
| chair 1 | .17189 | .21948 | .54985 | .59698 |
| chair 3 | .82233 | .97380 | .98429 | .96888 |
| flamingo 1 | .86384 | .64169 | .81430 | .85968 |
| flamingo 3 | .86003 | .80525 | .85617 | .80058 |
| hamburger 1 | .07025 | .01729 | .67586 | .00000438 |
| hamburger 3 | .19017 | .78545 | .99052 | .95070 |

EfficientSAM üç nokta ortalama IoU .85483, SAM2 .62418; üç nokta CPU süreleri EfficientSAM 1.63 s, SAM2 2.51–3.52 s. EfficientSAM tek hamburger negatif noktayı ihlal etti. Peak RSS süreç kümülatif (ayrı runtime; doğrudan tek vaka RAM karşılaştırması değil). SAM2 kaldırılmadı; EfficientSAM çok nokta adayı, geniş test gerekiyor.

Yeni gerçek çevrimdışı test: indirilen 6 vaka × 2 mevcut model maskesi, OpenCV 4.13.0 CPU, 2 thread, sabit RNG 42, 3 GrabCut iterasyonu. Girdi RGB, mevcut tahmin maskesi ve aynı tıklamalar; truth sadece skor. Süre 0.196–0.319 s, tüm test süreci tepe RSS 166.3 MiB (model çıkarımı hariç). 12 denemenin 7'sinde IoU arttı, 5'inde azaldı. Görsel denetim: üç nokta SAM2 sandalye ayakları ve hamburger tabağı büyük ölçüde düzeldi; flamingoda arka plan saçakları görüldü, tek EfficientSAM hamburger maskesi yok denecek kadar küçüldü. Bu nedenle otomatik varsayılan entegrasyon RED; yalnız deneysel, kullanıcı kontrollü aday. Yeni GLB üretilmedi; 2D maske testi 3D kabul değildir.

Tekrar üretim: artifact ZIP'i boş bir klasöre aç; Python ortamına OpenCV 4.13.0, NumPy ve Pillow kur; `python studio/local-inference/grabcut_prompt_ab.py <artifact-klasoru>`. Her vaka için 2 yeni maske, altı sütunlu gerçek görsel ve grabcut-report.json üretilir. Canlı M2, Kaggle oturumu, F02, diğer oyunlar değiştirilmedi. Fiziksel Android ve genel 3D kalite kapıları açık.

## Çoklu test şartı — 30 Kasım
Önceki CI 46355576879 başarılı. U2NetP 4.7 MB sınıfı, Apache-2.0 upstream (https://github.com/xuebinqin/U-2-Net), rembg ONNX SHA256 sabit. Yeni karşılaştırma: altı farklı upstream alfa örneği, iki arka plan, iki çıkarım tekrarı, IoU/MAE/kenar MAE/recall/süre/süreç RSS ve açık/koyu kompozit. Referans alfa yalnız giriş kompoziti ve skorlama için. Kontrollü örnekler doğal fotoğraf garantisi değil. Node/Python ayrı runtime; RSS doğrudan model RAM'i değil. Sonuç bekleniyor; hiçbir varsayılan değiştirilmedi. Kullanıcı kuralı: en az 2 farklı görsel, tek örnekle genel ret veya kabul yok. Sınıfa özgü fayda ayrı kayıt edilir.
