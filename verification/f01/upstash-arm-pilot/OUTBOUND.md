# F01 özel pilot: Upstash işçisi dışarıya istek gönderiyor

Geçici Upstash Basic parolasının tarayıcılar arası güvenli aktarımı çalışmadı. Basic'i kaldırmak, parolayı görmek veya hesap anahtarı almak yerine yönü tersine çevirdik. Upstash, HTTPS üzerinden Render pilotuna **işçi anahtarıyla** sorar; ayrı **deneme anahtarına** sahip Forge isteği tek fotoğrafı kısa süre bellekte tutar. İşçi dosyayı bir kez alır, gerçek CPU GLB üretir ve yalnız aynı işin sonucunu HTTPS ile gönderir. Diğer portlar ve Upstash Basic koruması olduğu gibi kalır.

- `FORGE_PILOT_MODE=outbound` ve `FORGE_ACTIVATE_PILOT=1` yalnız ayrı Render servisi. Ayrı tarayıcı ve işçi anahtarları zorunlu. Yalnız mevcut Forge origin, statik yol, tek iş, 220 saniye bekleme; sonuç veya süre aşımında girdi atılır. Hesap verisi ve kullanıcı fotoğrafı yok; yalnız sentetik bir test. İşçi durursa iş tekrarlanmaz, açık hata döner. İşçi en çok bir gerçek iş alır.
- 11 yerel HTTP testi geçti; yeni testler yanlış anahtar, fazla iş, yanlış/tekrarlı sonuç ve işçinin gelmediği süre aşımı kapsıyor. Real uzak ölçüm ayrıca kaydedilir; yerel HTTP sonucu canlı kabul değildir.
