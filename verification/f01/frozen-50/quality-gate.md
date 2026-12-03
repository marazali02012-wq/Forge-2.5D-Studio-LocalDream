# Forge Studio F01: önceden kayıtlı görsel kabul ölçütü

- Beş sınıf, 10 bağımsız girdi/sınıf: insan, hayvan biçimi, ev eşyası, mekanik nesne, bileşik/ince detay. İlk zor pilot (0/4) ayrıca raporlanır; bu ileriye dönük 50 edinim içinde sayılmaz.
- Görseller model görülmeden seçilir. Her girdi için köken, lisans, SHA-256, görünür iki ayırt edici özellik ve sabit sıra kaydedilir. Sonuç veren/veremeyen girdi çıkarılmaz. F01 hedefi 45/50 kullanılabilir; işlenmemiş girdi ne başarılı ne başarısız.
- Sabit kamera/ölçek: fotoğraf yönü, sol, sağ, arka, çapraz. Kaynakta görünmeyen arka ayrıntısı birebir kabul şartı olmaz; arka-yan hacmi kırık/çökmüş olmayacak. Varsa aynı nesnenin ikinci müze görünüşü yalnız referanstır.
- Kabul = fotoğraftan kopmayan silüet/oranlar + görünür ayırt edicilerin korunması + kritik kopma/yapışma/hacim sorunu olmaması + gerçek editör içe/dışa ve Khronos. Eksik üretim, reddedilmiş input veya teknik olarak geçerli çamur model başarı değildir.
- Maske, native ve GLB kusur hücreleri ayrı. Tek görüşlü, tarihî müze nesnelerine ağırlık veren teşhis seti. Modern günlük kullanıcı fotoğrafı, Android başarımı veya ticari hazır olma kanıtı değildir.
- Kaynak ilkesi: The Met Open Access, https://www.metmuseum.org/policies/image-resources ; resmî API https://metmuseum.github.io/ ; her kayıtta isPublicDomain=true ve gerçek JPEG baytları.
