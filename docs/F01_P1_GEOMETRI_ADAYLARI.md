# F01 P1 — Geometri adayları ve karar listesi (1 Aralık 2026)
Kullanıcı hedefi: hızlı, ücretsiz ve gerçek 3D; mevcut başarılı parçaları koru. F01 tamamlanmadan F02'ye geçme. Bu liste yeni ana aşama veya bitmiş iş değildir.

## Shap-E: ilk profil reddi
CI [46500179930](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/46500179930), artifact 15419176872; gerçek horse-predicted GLB indirildi. 832.273 s CPU, 90,060 üçgen, 12 bileşen, 4912 MiB RSS, 1,800,688 byte, watertight. Aynı kaynakla INT8 baseline ve Shap-E dört açıdan software raster ile incelendi; Shap-E için yalnız görüntüleme koordinat dönüşümü uygulandı. Kopuk bacaklar, koyu renkler ve zayıf hacim; bu 32-step CPU profili RED. Tek vaka, tüm Shap-E profilleri hakkında genelleme değildir. Model değiştirilmedi.

## Öncelik listesi
| Sıra | Aday | İşlev | Erişim / sınır | Durum |
|---|---|---|---|---|
| 1 | [SPAR3D](https://github.com/Stability-AI/stable-point-aware-3d) | Nokta destekli gerçek mesh, UV | Resmi CPU yolu; gated Stability Community lisansı; yaklaşık 7.33 GB ağırlık | Hesap erişim kontrolü başlatıldı, çıkarım yok |
| 2 | [Stable Fast 3D](https://github.com/Stability-AI/stable-fast-3d) | Geometri, UV ve malzeme | Resmi CPU yolu; gated lisans; eski R58/R59 ONNX testleri başarısız | Resmi model erişimi denetleniyor, önceki başarısız test tekrarlanmaz |
| 3 | [TRELLIS.cpp](https://github.com/pwilkin/trellis.cpp) | TRELLIS.2 alternatif CUDA/Vulkan çalışma zamanı | GPU ağırlıklı; tam CPU süre ve RAM doğrulanmadı, kaynak/model lisansları ayrı kontrol | Araştırma |
| 4 | [Pixal3D](https://github.com/TencentARC/Pixal3D) | Piksel uyumlu mesh | GPU; önceki gerçek deneme kota reddi | Geçerli kapasite bulunmadan tekrar yok |
| 5 | [MoGe](https://github.com/microsoft/MoGe) / [Depth Anything V2 Small](https://github.com/DepthAnything/Depth-Anything-V2) | Bağımsız görünür derinlik/normal kalite teşhisi | Depth Anything Small Apache-2.0, ONNX INT8 27.3 MB; MoGe sürüm/ağırlık/donanım ayrı denetlenecek | Yardımcı; tek görüntüden kapalı 360° geometri yerine geçmez |
| 6 | [InstantMesh](https://github.com/TencentARC/InstantMesh) | Çoklu görünüm + rekonstrüksiyon | Standart GPU yolu; tüm ağırlık lisansları kontrol | Araştırma |

P1 kabulü: aynı açık kaynak tek nesne örneği, gerçek GLB, bağımsız görüntüleme yönü, eksik uzuv ve renk karşılaştırması, süre/RSS, Khronos, ardından yeni örnek. Yalnız sayısal geçiş kabul değil. Ücretsiz kaynak şartı; lisans kabulü kullanıcıya ait, kota atlatma yok, ücret yok. F01 8/14; ana dal, canlı, F02 korunur. Shap-E denemesi ve aday araştırması yeni üretim iyileşmesi değildir.

## 1 Aralık — kullanıcı kararı: hesap isteyenleri ayır, hesap gerektirmeyenlere devam
- **Hesap/lisans bekleme:** SPAR3D ve SF3D; metadata CI 46519095725, official gated auto, 7,326,949,440 ve 4,024,289,892 byte; bu dalın mevcut HF_TOKEN/HUGGINGFACE_TOKEN değişkeni yok. Lisans kabulü veya anahtar talebi bu tur yapılmayacak. Pixal3D/TRELLIS.2 dış GPU erişim kotası ayrı engel, hesap açmak GPU garantisi değil. Anonim kota reddi tekrarlanmaz.
- **Hesapsız sıra:** (1) Depth Anything V2 Small (2) MoGe resmi açık ONNX ağırlıkları, lisans ve CPU sözleşmesi doğrulanırsa (3) InstantMesh/TRELLIS.cpp veya diğer açık geometri motorları, yalnız gerçek donanım ve erişim uygunsa. Depth/MoGe görünür yüzey teşhisi, bağımsız tam 360° mesh üreticisi değildir.
- Depth Anything pinned INT8 erişimi HTTP200, 27,258,801 byte, SHA256 doğrulandı; CI 46519302996 kurulumdan sonra signed ConvInteger(10) /patch_embed/proj/Conv_quant operatörü NOT_IMPLEMENTED nedeniyle çıkarımdan önce durdu. 30b0d88 ile aynı immutable model revision'daki UINT8 ve yalnız uyumsuz op halinde FP32 fallback, resmi revision metadata + SHA256 + boyut denetimi. Yeni CI tetikleniyor. Henüz derinlik çıkarımı veya kalite kazanımı doğrulanmadı. Ana dal, canlı, F02 değişmedi; ücretli işlem yok.
