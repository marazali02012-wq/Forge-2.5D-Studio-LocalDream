# Forge F01: ince parçalar, 128 ağ çıkarım eşiği

**Karar: 25 korunur.** Eşik 20 bazı alt parçaları uzattı fakat bacakları bütünüyle bağlamadı. Eşik 30 yüzey taşmalarını azalttı ancak daha fazla bacak parçası kaybetti. Canlı motor ve varsayılanlar değişmedi.

Önceden onaylı TripoSR flamingo ve ev girdileri, aynı CPU %85 kadraj ve 128 çözünürlükte üretildi. Aynı gerçek sahne kodundan eşikler 20/25/30. 25 çıktılar iki arşiv SHA ile birebir. Her modelin üç aynı kamerasından nötr geometri renderı karşılaştırıldı. Native motorun görünür alt silüetinde ana gövdeye bağlı parçanın kapsama oranı: sabit ışınlar, kaynak ekran alanı alt %40, bir piksellik tolerans. Fiziksel doğruluk veya fotoğrafa kusursuz eşleşme değildir.

| Flamingo | 20 | 25 | 30 |
|---|---:|---:|---:|
| Ağ bileşeni | 11 | 13 | 14 |
| Ana bileşen en alt z | −0,391 | −0,368 | −0,329 |
| Alt referans ana gövde kapsama, 0° | %74,65 | %74,65 | %74,65 |
| Alt referans ana gövde kapsama, 90° | %73,33 | %70,77 | %65,13 |
| Alt referans ana gövde kapsama, 180° | %63,25 | %62,65 | %60,84 |

20'nin 0° ve 180° bütün silüet kesişimi yaklaşık üçer puan düştü; alt bölge referans dışı pikseller 8→21 ve 12→29. 30'un 90° konumunda alt referans bütün ağ kapsaması %94,87→%86,67. Evde büyük silüet değişmedi (en büyük stok farkı 0,43 puandan küçük); 30 bileşen sayısını 4'ten 9'a çıkardı. Altı model kapalı, ≤12.207 köşe, ≤24.410 üçgen ve ≤636.012 bayt. R70.34 çevrimdışı editörde 6/6 açma/ihraç, 12 GLB Khronos 0 hata/0 uyarı, 18 nötr GLB renderı. Kamera ve renk sabit, native hacimde görülen ince çizgiler meshde tam bağlı değildi. 20/30 varsayılan yapılmadı; fiziksel cihaz/live ve F01 kabulü açık.

- [Görsel ve GLB ZIP](https://drive.google.com/file/d/16Vttqm9eLyTPIN6UmxZrkCfKW-f65BQk/view), SHA-256 `f88c216bbf1559c63d0580220a8c072dc459e836db272f41df98e355aafb49f4`.
- [Kaynak ve ölçümler ZIP](https://drive.google.com/file/d/1lmoYfO_ozMAY7qNYqkPtAJA9hZ1L53jd/view), SHA-256 `caadaf4154c30ec1512b445c3d8c44d21cc02efddb9ffd1bc476bd61724cd637`.
- [Tekrar koşma](../verification/f01/thin-threshold-lab/RUN.md).

Sırada: ince parçanın yoğunluğu 128 örnek ızgarasının arasında mı kalıyor, yoksa sürekli alanda da geçerli ağ yüzeyi oluşturacak yoğunluk yok mu? Yeni bir eşiği üretime almadan önce aynı sahnede bunu ölç.
