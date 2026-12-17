# Android Local Dream bağlantısı · geliştirme denemesi

**Yayına veya oyuna hazır özellik değil.** Bu klasör ana Forge Studio paneline, bulut sunucusuna, Pollinations'a ya da 3D tarafına bağlanmaz. Local Dream kodu, uygulaması, model ağırlığı veya lisanslı malzemesi burada paketlenmez. Upstream v2.8.1’in lisansı CC BY-NC 4.0; ticari entegrasyon/dağıtım, model ve çıktı hakları ayrı değerlendirilmeden bu yol üretime açılmaz.

## Kendi Android telefonunda, yalnız yerel deneme

1. Local Dream’in kendi resmî uygulamasında CPU ile çalışan bir SD 1.5 modelini yükle ve aç. Snapdragon NPU veya GPU hızlandırması varsayılmaz. İndirilecek modelin lisansı, alanı ve RAM gereksinimi ayrıca kontrol edilmeli.
2. Bu ayrı klasör aynı telefonda Termux altında durmalı. Termux'ta Node.js kurulmuşsa klasörde `node companion.mjs` çalıştır. Açılan adresi **aynı telefonda** tarayıcıya yaz. Adresin sonundaki yerel oturum anahtarını paylaşma. Uygulamayı başka telefona, Wi-Fi ağına veya internete açma.
3. Yerel motoru kontrol et → komutu yaz → 384 × 384 hafif deneme, 512 × 512 kare veya 512 × 768 portre → **Telefonda üret**. 77 token aşılırsa istemci, kırpılmış bir sonuç doğurmamak için üretmeden durur. Çıktı zaman aşımı en fazla 10 dakika; istek kendiliğinden tekrarlanmaz. CPU kullanır; fiziksel telefon hızı ve kalitesi ölçülmedi.
4. Üretim bitince PNG’yi indir (tarayıcı destekliyorsa WebP’ye de dönüştürebilirsin). Deneme bittiğinde Termux’ta Ctrl+C ve Local Dream modelini kapat. İki uygulamayı aynı anda bellekte tutamayan telefonlarda arka planda model kapanabilir; o durumda doğrudan Local Dream uygulamasından üret.
5. **Basit alternatif:** Local Dream’in kendi ekranında üret, PNG dışa aktar. Bu dosyayı Android dosya seçicisinden elindeki tasarım/varlık düzenleyicisine al. Bu manuel yol ana Forge Studio panelinin Local Dream’e otomatik bağlı olduğu anlamına gelmez.

Bağlantı: yalnız telefonda `127.0.0.1:8786` (tarayıcı paneli) ve `127.0.0.1:8081` (Local Dream’in kendi API’si). LAN, uzaktan proxy, ADB ve otomatik bulut geçişi yok. Telefon modeli açmadan hizmet hazır sayılmaz. Forge yardımcı uygulamanın kendi oturum anahtarı, Local Dream motoruna iletilmez. Local Dream’in kendi yerel API’si L7 kimlik doğrulama sağlamadığından güvenilmeyen başka uygulamalardan yalıtılmış sayılmaz; LAN dinleme seçeneğini açma.

## Denetim

`node --test companion.test.mjs localdream.test.mjs` yalnız yerel HTTP ve protokol örnekleriyle (fixture) çalışır. Host/Başlangıç bağlantı noktası/origin/oturum doğrulaması, sabit loopback, yönlendirme reddi, sınırlar ve geçersiz akıştan dosya çıkmaması test edilir. **Sonuç native Android testi değildir.** Fiziksel kabul: model adı ve cihaz, yükleme ve çizim süresi, RAM/batarya, çözünürlük ve PNG kalitesi kaydedilmeli.

Kaynak: [Local Dream HTTP API](https://ld.chino.icu/features/http-api), [v2.8.1 kaynak kodu](https://github.com/xororz/local-dream/blob/a7666f6198412a58c6eb1eacc28828aa40c7d7ae/app/src/main/cpp/src/main.cpp).
