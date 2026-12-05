# F01 özel pilot: Upstash işçisi dışarıya istek gönderiyor

Geçici Upstash Basic parolasının tarayıcılar arası güvenli aktarımı çalışmadı. Basic'i kaldırmak, parolayı görmek veya hesap anahtarı almak yerine yönü tersine çevirdik. Upstash, HTTPS üzerinden Render pilotuna **işçi anahtarıyla** sorar; ayrı **deneme anahtarına** sahip Forge isteği tek fotoğrafı kısa süre bellekte tutar. İşçi dosyayı bir kez alır, gerçek CPU GLB üretir ve yalnız aynı işin sonucunu HTTPS ile gönderir. Diğer portlar ve Upstash Basic koruması olduğu gibi kalır.

- `FORGE_PILOT_MODE=outbound` ve `FORGE_ACTIVATE_PILOT=1` yalnız ayrı Render servisi. Ayrı tarayıcı ve işçi anahtarları zorunlu. Yalnız mevcut Forge origin, statik yol, tek iş, 220 saniye bekleme; sonuç veya süre aşımında girdi atılır. Hesap verisi ve kullanıcı fotoğrafı yok; yalnız sentetik bir test. İşçi durursa iş tekrarlanmaz, açık hata döner. İşçi en çok bir gerçek iş alır.
- 11 yerel HTTP testi geçti; yeni testler yanlış anahtar, fazla iş, yanlış/tekrarlı sonuç ve işçinin gelmediği süre aşımı kapsıyor. Real uzak ölçüm ayrıca kaydedilir; yerel HTTP sonucu canlı kabul değildir.

## Dosya seçmeden tarayıcı denemesi
Ayrı aktif HTTPS pilotunda `/qa/synthetic`: sayfada yerleşik sentetik pilot PNG (SHA c3be5bb4a9bd3eb8a0fbe0bb81a996206352a4fb4cc8a4923f545cb23ee6531c). Kullanıcının cihazındaki dosyalara erişmez. Tek tıklama yalnız ayrı geçici tarayıcı anahtarıyla üretim ister; anahtar saklanmaz. GLB SHA doğrulamadan indirme tetiklenmez. Gerçek tarayıcı indirmesinin tamamlanma süresi ayrıca ölçülür. Bu sayfa, canlı Forge’un dosya yüklemesi ya da canlıya dağıtım değildir.

## Canlıya geçiş önkoşulu
İşçi bağlantı kurmadıysa veya son yetkili yoklaması 12 saniyeden eskiyse, yeni statik isteğin gövdesini işe almadan 503 döner. Kuyruk oluşmaz; mevcut hizmet/çıktı değişmez. İşçi yokken önceki aday süre aşımına kadar bekliyordu. 13 yerel test geçti: başlangıçta yok, heartbeat bayat, işçi geldikten sonra kopma, tek iş/çift sonuç, kimlik ve TLS geçit regresyonları (TLS sağlayıcı ayrıca dış test). Bu özellik kalıcı işçi, paylaşılmamış kullanıcı anahtarları ve uzun süreli yük testi ihtiyacını kaldırmaz.
