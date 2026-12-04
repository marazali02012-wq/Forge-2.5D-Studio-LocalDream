# Forge F01 — Canlı GLB için 5 dakika bütçesi

## Canlıda doğrulanan
- Render bağlayıcısında iki Forge hizmeti de statik. Bu deponun [yayındaki Forge R70.34 editörü](https://forge-r70-editor-preview.onrender.com/) dağıtım SHA dc9730cdeca630b61260a123e9568d3555780d23. HTML sunuluyor, /health, /v1/generate, /v1/generate-rig ve /api/jobs aynı hostta HTTP 404. Yayındaki editör ayrı HTTPS adresi ve erişim anahtarı bekliyor. Bu kontrol kullanıcının eski isteğinin harici sağlayıcı günlükleri değildir.
- Mevcut Forge Render alanında doğrulanmış CPU hizmeti yok. [Render ücretsiz plan](https://render.com/pricing) 512 MB; önceki ölçülmüş TripoSR tepe RSS ~3,6 GiB. [Workers sınırları](https://developers.cloudflare.com/workers/platform/limits/) gereği bu Workers modeli değil, kuyruğu taşır.
- **Canlı değişiklik, harcama, yeni hesap veya dışa açma yapılmadı.** F01 açık. Fiziksel Android, gerçek kullanıcı, uzun süre ve çok kullanıcılı canlı kapasite açık.

## Uygulanan ayrı pilot
- FORGE_BOUNDED_WAIT=1: yeni protokol, son 15 saniyede doğrulanmış motordan iş alma denemesi, tek aktif benzersiz iş. 45 sn’de alınmayan isteğin fotoğrafı kuyruktan kaldırılır. Yerel üretim 190 sn’de sonlandırılır ve süreç grubu temizlenir. Sunucu kabulden sonra 280 sn’de sonuç alımını kapatır; geç sonuç eski iş adına onaylanmaz. Tarayıcı yüklemeden SHA doğrulanmış GLB’ye 300 sn bütçe uygular; doğrulanmadan indirme düğmesi çıkmaz. Kullanıcı daha sonra aynı işi takip edebilir, belirsiz otomatik tekrar yok. Bu sınırlar sonuç garantisi değil, saatlerce bekletmeme kurallarıdır.
- ALT3: yalnız eski canlı HTML’ye kısa sayaç eklemek motor sağlamaz ve geçerli işleri kesebilir. Kaggle üzerine yeni tekrar döngüsü kota ve kuyruk belirsizliğini sürdürebilir. Bağlı CPU işçisi, özel HTTPS pilotu ve doğrulanmış GLB teslimi seçildi; mevcut site korunuyor.
- Onaylı bir özel HTTPS pilotuna ve doğrulanmış runtime’a sahip makinede işçi: python3 dot_worker.py --url https://ONAYLI-ALAN --private-pilot-host ONAYLI-ALAN --runtime /path/to/runtime --continuous. Anahtar ayrı güvenli servis sırrıdır, depoya yazılmaz. Sürekli mod işi bitirince bağlı kalır; geçici hatada 30 saniyeye kadar artan arayla dener; yetki/uyumluluk hatasında durur. SIGTERM aktif işlemi temizler.
- Sonraki kabul: uygun ve sürekli açık yetkili makinede özel pilot; gerçek Android ve iki kullanıcıyla uçtan uca test. Canlıya dönük bir başarı sözü verilmedi.

## Gerçek kanıt
- 390×740 dokunmatik Chromium, yerel workerd + SQLite, yeni CPU üretimi ve SHA doğrulanmış indirme: [Muhafız 29,458 sn](guard.json), [Şövalye 29,808 sn](knight.json), [İzci 23,537 sn](scout.json). İzci sürekli çalışan işçiyle üretildi. Üçünde Khronos 0 hata/0 uyarı, dış tarayıcı isteği yok. Bunlar sentetik çizimler ve yerel ölçümler.
- [Gerçek Studio ekranı](knight-studio.png): gelen Şövalye GLB 16.078 üçgenle mevcut R70.34'te açıldı; yüzey/yüz-eller grafik kalite kabulüne ulaşmadı. [İzci indirme ekranı](scout-download.png).
- [Deadline/yetki](clock.json), [bayrak kapalı eski regresyon](legacy.json), [özel HTTPS oturum regresyonu](auth.json). Zaman aşımı testinde workerd saati kontrollü ilerletildi, gerçek CPU başarı süreleri normal saatle ölçüldü. Sürekli işçi bekleme ve hata dönüşü dört Python testi geçti.
