# F01: sadece fotoğrafta görünen yüzeye renk ve ayrıntı aktarımı

**Karar:** Görünen savaşçı yüzeyinde ton iyileşti, fakat zırh kabartması ve parmak ayrımı geri gelmedi. Mercury için silüet hizası yeterli değildi, hiç renk uygulanmadı. İki girdi de görsel kalite kabulüne eklenmedi. Varsayılan üretim ve canlı değişmedi.

İki Met CC0 pilot fotoğrafı, önceki stok GLB SHA ve gerçek U2NetP kesitleri ile kullanıldı. Mevcut Forge `forge_color.py` (`d2185e9d…`) ve `forge_orient.py` (`e80a6f60…`) yardımcıları testte kullanıldı; kaynaklar değiştirilmedi. Beş önceden belirlenmiş kamera eğimi, maskeyle silüet kesişimi; minimum IoU 0,80. Uygun köşe ayrıca gerçek z-buffer görünürlüğü, öne bakan normal ve maskenin iç kenar şartlarını geçmeli. Boya tonu kademe ile harmanlandı, geometri/normal/indeks exact. Öncesi ve sonrası aynı lineer 16-bit GLB; sırf RGB kodlama farkı sonuç diye sayılmadı. İki yerel birim testi; yakın yüzey seçimi çizim sırasından bağımsız ve döndürme uzaklıkları korur.

- **Savaşçı:** hizalama 0,9315. 7.405 köşenin 2.555'i görünür renk adayına uygun, kalan 4.850'nin kodlanmış rengi birebir aynı. Fotoğraf tarafında gövde tonu toparlandı ve koyu lekeler azaldı ama kabartma/finger geometrisi geri gelmedi. Arka nötr görüntü RGB farkı 0, silüet beş açıda birebir. Yan açıda önün görünen bir kısmı değişebilir; bu arka yüz renklendirmesi değildir. İki gerçek GLB R70.34'te açılıp ihraç edildi; dört dosya Khronos 0 hata/0 uyarı.
- **Mercury:** en iyi silüet hizası 0,7010. Manuel uzatma/yanlış doku yapılmadı. Renk aktarım deneyi geçmedi, aday dosya yok. Yön veya kamera uyumsuzluğu olabilir; salt silüet puanı kök nedeni izole etmez.

İki farklı görselde tutarlı çözüm ve görünür ayrıntı kazanımı olmadığından üretim adayı yok. 45/50 hedefinin sayaçları değişmedi: 2 pilot denendi, 0 görsel kabul. F01 açık, yeni F02 yok.

- [Görseller ve GLB](https://drive.google.com/file/d/1spwxvIE5rkIfzB4Y5kTZQL4zowWvGDi9/view) SHA-256 `c8c156e24088f523771de0e2b78a29bfc63f6023bc9656758c00048a0e28f0ea`.
- [Kaynak ve ölçümler](https://drive.google.com/file/d/1YfRQ2jmbaZN3gm6xoqA8QooGGlDbdao-/view) SHA-256 `ab9b705f38d81ea609e45e19f3acd513e68f1cf548c1653fd523aed783800077`.
- [Yeniden çalıştırma](../verification/f01/photo-projection-lab/RUN.md).

Sırada aynı iki pilot için erişilebilir, lisansı doğrulanmış farklı motorla gerçek geometri kıyası. Alternatif çıkarım yoksa bunu açıkça kaydet ve mevcut 3D'yi yeniden boyamayı tekrarlama. Stok üretim, Astra ve canlı hizmet değişmez.
