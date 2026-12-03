# F01: U²-Netp ile BiRefNet-lite maske A/B

Met 54293 kaplumbağa ve 15549 sürahi, aynı açık lisanslı iki fotoğraf. Değişen tek değişken arka plan maskesi: A mevcut U²-Netp, B ücretsiz BiRefNet General Lite. B maskesi ayrı CPU sürecinde hazırlanıp aynı TripoSR 128 zincirine girdi. %85 kadraj, model ağırlığı, kameralar ve editör değişmedi. Birlikte çalıştırılan önceki süreç sinyal 9 ile kesildi; maske ve motoru ayrı çalıştırmak gerçek modeli tamamladı. Kesinti sonrası yalnız son B koşulunun eksik açıları tamamlandı; daha önce üretilen B GLB SHA-256 tekrar üretimde doğrulandı.

- **Kaplumbağa:** Giriş maskeleri %97,27 örtüşüyor. İki GLB de kuyruk ve kabuğu koruyor. B'nin öndeki bir ayağı daha kalın; beş açı üzerinden açık ve tekrar eden bir kazanım yok.
- **Sürahi:** Giriş maskeleri %98,93 örtüşüyor ve ikisinde de kulp boşluğu görülüyor. B'nin çapraz 128 modelinde boşluğun bir bölümü ağla kapanıyor. Ön yeşil yapraklar daha parlak görünse de bu geometri kaybını telafi etmiyor. Yerel kusur, nihai ağda belirginleşiyor; yalnız maske hatası diye genellenemez.
- Dört gerçek statik GLB ve her biri için beş native/ağ açısı. Dört R70.34 çevrimdışı aç/dışa aktar testi geçti, sekiz Khronos denetimi 0 hata/0 uyarı. 4/4 model tek kapalı bileşen. B, köşe sayısını kaplumbağada 6.264→6.464, sürahide 14.072→14.884 yaptı.
- **Karar:** U²-Netp varsayılanı korunuyor. Bu bir maske adayı A/B testidir; 45/50 genel kalite puanı veya Android/canlı doğrulaması değildir. Ücretli hizmet, canlı, Astra ve F02 değişmedi.
- BiRefNet-lite açık ağırlık SHA-256: `5600024376f572a557870a5eb0afb1e5961636bef4e1e22132025467d0f03333`. [rembg](https://github.com/danielgatis/rembg) · [BiRefNet-lite model kartı](https://huggingface.co/ZhengPeng7/BiRefNet_lite)

Özel Drive ZIP'i yerel ve uzak SHA-256: `934c4109faca73160d40f59ade7870fcf6e3414b900ea5d78443bee4581a8526`.
