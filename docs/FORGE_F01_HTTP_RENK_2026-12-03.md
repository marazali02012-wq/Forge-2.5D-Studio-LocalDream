# F01 / 16-bit TripoSR renk adayı, gerçek yerel HTTP

**Doğrulandı, etkinleştirilmedi.** Varsayılan kapalı. Kaynak API/Worker, editör, canlı servis ve diğer dallar değiştirilmedi. Deney kodu yalnız doğrulama dizininde; üç doğrulanmış 128 TripoSR statik dosya dışında uygulama yok.

Pinned CPU kaynak dosyaları SHA ile doğrulandı ve özel yerel kopya kullanıldı. Fark tek geri alınabilir çağrı. Aday için deney bayrağının tam `1` olması, 127.0.0.1 bağlantısı, 128 ve statik üretim yolu gerekir. Kullanıcıdan veya harici sağlayıcıdan gelen GLB alma yok. Rig, 192, aktarılan GLB, LOD, bilinmeyen SHA, dönüştürülmüş dosya ve editör boyut kapısı dışında orijinal yol korunur. Rig ve 192 koşullu dal kontrolü yapıldı; bu koşuda gerçek model üretilmedi. Dört guard testi ilk eksik modül hata kontrolünden sonra geçti; sözdizimi kontrolü geçti. Kapalı HTTP gerçek 3/3 stok SHA exact; açık 3/3 kompakt SHA exact. İki set de gerçek R70.34 editörde açıldı ve yeniden dışa aktarıldı. Altı giriş + altı ihracın Khronos sonucu 0/0; gerçek önce/sonra WebGL2 ve ışıksız renk görüntüsü kaydedildi.

| Girdi | Kapalı/Açık (bayt) | Yerel HTTP kapalı/açık (sn) |
|---|---:|---:|
| At (soğuk) | 394.988 / 425.288 | 30,19 / 30,60 |
| Büst (sıcak) | 428.724 / 461.620 | 15,60 / 18,54 |
| Demlik (sıcak) | 513.496 / 552.908 | 15,85 / 20,31 |

Tek sıralı denemedeki süre farkının çoğu çıkarım/yükleme aşamasında; renk düzeltmesinin uçtan uca maliyeti olarak yorumlanamaz. Çekirdek dönüşüm + SHA doğrulaması sıcak yerel ölçümde 2,35–3,91 ms medyan (41 tur/model; I/O ve editör kapısı hariç). WebGL2 ekranında bronz ve kırmızı tonun daha doygun olması önceki native ölçümle tutarlı. Geometri değişmedi, yeni ayrıntı iddiası yok. Android ya da canlı sistem test edilmedi. F01 açık; F02 bekliyor.

- [Gerçek HTTP GLB ve editör görselleri](https://drive.google.com/file/d/1Few8ZsxpFI-QFfdLTuRYqhm6YhYNsE25/view), SHA-256 `83ae5bf0a42a9047a184c2820a228d6690b98cc043ede0da047e5485261728af`.
- [Kaynak ve ölçümler](https://drive.google.com/file/d/15Eg8dk11jAHfs9b80NFwVw5Ff3m_ZlLf/view), SHA-256 `e081fd38789984557119c8f802f7da6beb009053c88d563b1cb163c192c92c86`.
- [Tekrar koşma](../verification/f01/http-color-lab/RUN.md).

Sırada: önce hiç kullanılmamış gerçek girdilerde kodlama ve köken güvencelerini sınamak. Bu üç SHA'yı tutan örnek test genel üretim kabulü değildir.
