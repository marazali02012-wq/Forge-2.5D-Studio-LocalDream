# Forge — kesim ve parça üretimi kaynak havuzu
30 Kasım 2026. İzinli bileşen seçimi; kod/weight/dataset lisansları birbirinden ayrıdır. Yalnızca gerçek katkı ölçülür. Kullanıcı kapsamı genişletti; F01 aktif ve F02/F03 kabulü açılmadı. Canlı M2'ye dokunulmaz.

| Kaynak | İşlev | Lisans/karar | Forge durumu |
|---|---|---|---|
| [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) / BiRefNet-lite ONNX | Otomatik yumuşak alfa | MIT upstream; mevcut sabit ONNX revizyonu | Mevcut, hafif 3D motoruna bağlandı; gerçek CI 46352356378 |
| [rembg](https://github.com/danielgatis/rembg) | Çoklu arka plan modelleri | MIT araç; ağırlıklar ayrı | U2Net/ISNet alternatifleri, gereksiz ikinci motor eklenmez |
| [cel-android](https://github.com/MRJOHN5ON/cel-android) | Yerel Android kesim, kenar düzeltme | Uygulama lisansı doğrulanmadan kod alınmaz | Mimari referans |
| [OpenCV](https://github.com/opencv/opencv/tree/4.11.0) | GrabCut, kenar filtreleme, maskeli kesim | Apache-2.0; 4.11.0 lisansı arşivlendi | Gerçek cutout'a edge refine entegrasyonu, kullanıcı fırçası için GrabCut fonksiyonu; CI ve görsel kabul bekliyor |
| [PyMatting](https://github.com/pymatting/pymatting) | Trimap ve ince detay alpha matting | MIT repo | Kenar A/B testi adayı |
| [MobileSAM](https://github.com/ChaoningZhang/MobileSAM) | Tıklayarak hafif maske | Apache-2.0 repo, ağırlık kaynağı ayrı kontrol | Önce mevcut Forge R50/R51 ve tap_select değerlendirilir |
| [EfficientSAM](https://github.com/yformer/EfficientSAM) | Hafif nokta/kutu yönlendirme, ONNX | Apache-2.0 repo, export/weight doğrula | MobileSAM ile hız ve IoU A/B adayı |
| [SAM2](https://github.com/facebookresearch/sam2) | Çok nesne ve etkileşimli maske | Apache-2.0 kod/checkpoint | Forge'da mevcut köprü; tekrar eklenmez |
| [ClickSEG](https://github.com/alibaba/ClickSEG) | Pozitif/negatif tıklama | Ayrı lisans ve ağırlık kontrolü | Alternatif; önce GrabCut / MobileSAM |
| [VLPart](https://github.com/facebookresearch/VLPart) | Etiketli 2D semantik parçalar | MIT çoğunluk; alt modüller/ağırlık ayrı | F02 aday, gerçek 2D maske testi gerekir |
| [PartCLIPSeg](https://github.com/kaist-cvml/part-clipseg) | Açık kelime dağarcığıyla 2D parça maskesi | İnceleme gerekli | F02 aday |
| [HoloPart](https://github.com/VAST-AI-Research/HoloPart) | 3D parçaları hacimli tamamlama | MIT repo, model/ağırlık incele | F03 aday; telefon GPU garantisi yok |
| [PartLLM](https://github.com/czvvd/PartLLM) | 3D nokta ve metinle semantik parça | Apache-2.0 repo; bağımlılık/ağırlık ayrı | F02/F03 araştırma, ağır çalışma maliyeti ölçülmeli |

**Kabul kapısı:** Gerçek resim, elle etiketlenmiş maske varsa IoU/kenar doğruluğu, alfa/ince detay kaybı, RGB koruma, çok nesneli vaka, RAM ve süre, ardından gerçek GLB ve 6 açı. Maske = 2D; GLB'deki gerçek hacim = F03. Sahte bağımsız parça üretimi yapılmaz. Kısıtlı lisanslı kod/servis alınmaz.

30 Kasım karar: OpenCV otomatik filtre varsayılan değil; GrabCut isteğe bağlı deney. PyMatting kontrollü A/B bekliyor. Yalnız yön düzeltmesi ve BiRefNet mevcut hafif zincirde tutulur.

30 Kasım A/B: PyMatting ve OpenCV otomatik varsayılan dışı; EfficientSAM üç örnekte SAM2 yerine kabul edilmedi. Çok noktalı deneme açık.

30 Kasım 07:45: çok noktalı EfficientSAM aday olarak tutuldu, SAM2 korunuyor. GrabCut gerçek 12 maskede test edildi; 7 iyileşme/5 gerileme, otomatik uygulama reddedildi. [Ölçümler ve görsel değerlendirme](F01_LOCAL_INFERENCE_LAB.md). rembg/U2NetP hafif aday; araç lisansı ağırlık lisansının yerine geçmez (https://github.com/danielgatis/rembg). Henüz test/entegrasyon yok.

30 Kasım: U2NetP kaynağı ve hash sabitlendi; 12 kontrollü vaka, iki tekrar A/B başlatıldı. ISNet genel kullanım (https://github.com/xuebinqin/DIS) ince kenar adayı, daha ağır; henüz entegrasyon yok. Sonuç olmadan kabul yok.

30 Kasım: Cel Android MIT kenar daraltma fikri bağımsız gerçek testle 12/12 geriledi. OpenCV close1 12/12 küçük iyileşme, deneysel; kopuk parça silme 9/12 geriledi. Bütün nesneler için otomatik kabul yok. Kaynak: edge_component_ab.py ve CI 46354292711.

30 Kasım: U2NetP 4.57 MB, 12 vaka gerçek sonuçla hızlı alternatif olarak lab'a alındı (53.1x bu Linux CPU kıyası; IoU ortalaması %90.04). İnce detay farkı nedeniyle BiRefNet varsayılan. Kod portable_cutout.py; gerçek maskelerle 12/12 export, CLI tam çıkarım ve telefon açık. CI 46356331380.

30 Kasım: U2NetP CLI 8/8, hızlı lab seçeneği; alfa eşik remap 24 deneme, kalite varsayılanına alınmadı. BiRefNet korunuyor. ISNet general-use kaynak https://github.com/xuebinqin/DIS ve rembg ONNX dağıtımı incelendi; daha ağır aday, gerçek test/weight lisans doğrulaması henüz yapılmadı.

30 Kasım kesin ürün kararı: EfficientSAM, GrabCut, close1, erode1, clicked components, alfa remap, PyMatting, guided alpha otomatik üretimden ELENDİ; test kaynakları korunur. U2NetP hızlı alternatif KABUL (yerel yol), BiRefNet kalite ve SAM2 mevcut kullanım korunur. Birleşik gerçek üretim CI ayrıca gerekli.

30 Kasım: MNN/ncnn U2NetP hızlı kesim CPU adayları gerçek A/B ile ALINDI; isteğe bağlı runtime, ORT varsayılan; Android GPU ve 3D encoder için kabul değil. Entegrasyon regresyonu açık.

30 Kasım: MNN/ncnn yerel hızlı kesim entegrasyonu CI 46359378043 24/24 gerçek çıkarım, görsel eşdeğerlik ve cache bütünlüğü geçti; kabul edildi. 6/6 birleşik GLB regresyonu CI 46359377868 geçti, görsel kalite kusurları devam. Fiziksel Android açık.

30 Kasım: ARM64 gerçek U2NetP 16 ölçülen çıkarım, CPU2 ~%49 daha kısa süre, dört ikili maske aynı; mevcut iki thread korunur. XNNPACK mevcut wheel'de yok ve upstream git erişimi exit128, gerçek çıkarım yok; mevcut yola alınmadı. CI 46359690057.

30 Kasım: Vulkan/OpenCL donanım erişim kapısı, gerçek ARM64 3D zinciri (4 GLB) ve MNN/ncnn ARM A/B eklendi; gerçek GPU erişimi yok, GPU motorları kabul edilmedi. Fiziksel telefon testi açık.

30 Kasım: MNN ARM64 CPU gerçek A/B 8/8, kabul. Vulkan/OpenCL mevcut ortamda sürücü/aygıt yok, kabul edilmedi. Fiziksel Android ayrı.

30 Kasım: ncnn gerçek ARM64 8/8, 3.22–3.34x kendi ORT referansına göre, görsel eşdeğer; kabul. Tam ARM64 gerçek 3D 4/4 GLB, 19.07–19.15 sn, validator 0, aynı nesne tekrarları byte-identical, 7 açı kalite RED; fiziksel telefon değil. CI 46360239187. Offline regresyon ayrı sürüyor.

30 Kasım: fotoğraf projeksiyonu/gamma/renk yön seçimi mevcut hafif modelde gerçek iki nesne × iki profil denendi, görsel kusur nedeniyle otomatik üretime ALINMADI. Yeni kalite teşhis bayrağı 6 gerçek modelde doğrulandı.

30 Kasım: Trimesh Laplacian/Taubin 4 ayar gerçek 6 model × 2 tekrar denendi; ince detay kaybı veya düşük katkı nedeniyle otomatik yoldan elendi. Test kayıtları korunuyor.

30 Kasım: 24 gerçek maske/96 bbox ölçümü, mevcut alfa crop 13 korundu, 26/64/128 elendi. ISNet vs U2NetP 6 nesne/2 fon/2 tekrar, 48 gerçek çıkarım CI eklendi; kabul bekliyor.

30 Kasım: IS-Net 48 gerçek çıkarım ve 12 görsel, BiRefNet karşısında 1/12 IoU kazancı ve model ağırlık lisansı belirsiz; ürün yolundan elendi. Max/min/average maske fusion 36 gerçek işlem, kenar kalitesi geriledi; üçü elendi. Mevcut 9 iyileştirme ve varsayılanlar korunur.

30 Kasım: GPU kaynak havuzu, 5 resmi demo read-only erişim kontrolü ve WebGPU capability 2 giriş/2 tekrar CI eklendi. Yeni gerçek GPU bağlanmadı; ücretli kullanım, canlı sistem ve fiziksel Android değişmedi.
