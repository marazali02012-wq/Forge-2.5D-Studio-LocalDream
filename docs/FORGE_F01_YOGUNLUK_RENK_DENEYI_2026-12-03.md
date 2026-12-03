# Forge F01 yoğunluk gridinde renk hesapları

[Sabit TripoSR akışı](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/tsr/system.py) 128³ hacim noktasında yoğunlukla birlikte renk yolunu da çalıştırıyor; şekil çıkarımı bu renkleri kullanmıyor. Deney yalnız o çağrıdaki RGB biriktirme ve aktivasyonu atlıyor. Dört çıkışlı dekoder aynı kalıyor; gerçek renk ayrı olarak yalnız ağ köşelerinde aynı yöntemle hesaplanıyor. Aynı iskelet, çözünürlük ve kullanıcı çıktısı.

| Girdi | Eski medyan (sn) | Aday medyan (sn) | Kazanç |
| --- | ---: | ---: | ---: |
| Okçu | 2.007 | 2.249 | %-12.06 |
| Demlik | 1.690 | 1.724 | %-2.02 |

8 eşli sıcak ağ çıkarma; her girdide iki kapalı ve iki açık, karşılıklı dengeli sıra. Aynı gerçek görüntüden üretilen sahne kodu her çifte yeniden kullanıldı. Nokta sırası, yüzler ve köşe renkleri 8/8 birebir. Bu ölçüm görüntü kodlama ve iskelet süresini içermez.

Üç gerçek HTTP üretiminin başlığa kadar toplamı **65.09 → 57.35 sn**; süreç ağacında örneklenmiş tepe PSS **3.652 → 3.658 GiB**. Tek HTTP çifti, önce kapalı sonra açık ayrı soğuk süreç; çalışma zamanı gürültüsü ve işletim sistemi disk önbelleği mümkün. Üç GLB çifti girdi bazında ve önceki referansla SHA-256 birebir; Khronos 0 hata/uyarı. R70.34 gerçek editörde beş açı ve beş klip; animasyonlu indirme birebir, demlik statik. İnce yan profil ve demlik yüzey kusurları değişmedi.

**Karar:** İki örnekte birden %5 sıcak çıkarım kazanımı ve HTTP koşusunda en çok %3 gerileme eşiği karşılanmadı. Aday bütünleştirilmedi. Varsayılan kapalı. Ana/Astra dalları, canlı sunucu ve Android değişmedi. F01 açık, F02 bekler.

## Kopyasız ikinci seçenek
Ara yoğunluk kopyasının maliyetini ayırmak için ikinci adayda dilim olduğu gibi bırakıldı. Yeni 8 eşli sıcak ölçümde yine geometri/topoloji/köşe rengi birebir. Okçu 2,132 → 2,111 sn (%1,0 daha hızlı), demlik 2,206 → 2,282 sn (%3,5 daha yavaş). İki modelde ortak fayda yok; bu aday için ek HTTP deneyi yapılmadı. İlk adayın tek HTTP koşusundaki fark tekrarlı çıkarım testinde doğrulanmadığı için hız kazanımı olarak kabul edilmedi.

**Sırada:** Modelin görüntü kodlayıcısını, Transformer adımını ve ağ çıkarımını ayrı ölç. En maliyetli adım için kayıpsız, gerçek girdiyle doğrulanabilir bir seçenek seç. Önceki 128 çözünürlüğü, renklendirme ve model/rig bütçeleri korunur.
