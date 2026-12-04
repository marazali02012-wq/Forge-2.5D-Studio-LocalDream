# Kart eklemeden özel Forge pilotu

Mevcut Cloudflare hesabında Zero Trust Free, 0 USD görüntülese de
kart ve ücretsiz sınırı aşan kullanıma ödeme onayı istedi. Kart
eklenmedi, onay kutusu seçilmedi, abonelik etkinleştirilmedi.
Mevcut Worker'lar, alan adları ve canlı Forge değiştirilmedi.

Bu yüzden deneme Worker’ında uygulama içi alternatif giriş var.
Özel host tanımlanmadığında Worker dış erişime 503 verir. Sadece
belirlenmiş tek HTTPS alanında giriş ekranı açılır; oturum olmadan
editör, iş listesi ve GLB görünmez. Yanlış alan, HTTP, geçersiz
veya süresi geçmiş imza ve başka web kökeninden POST reddedilir.
İşçi kimliği uygulama kimliğinden ayrıdır. Giriş anahtarı, işçi
anahtarı ve imza sırrı üç farklı 32 bayt rastgele sırdır.
Tarayıcı oturumu Secure/HttpOnly/SameSite=Strict ve 20 dakikadır.
Çıkış tarayıcı çerezini kaldırır; ele geçirilmiş anahtar varsa
imza sırrı döndürülerek tüm mevcut oturumlar geçersiz kılınmalıdır.

Bu Cloudflare Access veya kullanıcı hesabı yönetimi değildir;
sadece tek sahipli küçük pilot girişidir. Dışarıda yalnız giriş
sayfası görülebilir; model ve görsel özel kalır. Sıfır ücret ve
ücretsiz planda kalındığının gerçek panelde denetimi harici
yayından önce zorunludur. Başlatıcının kabul ettiği dış adresin
onaylı host olarak ayrıca verilmesi gerekir.

- Yerel Workerd'de taklit HTTPS host: geçersiz, değiştirilmiş,
  süresi dolmuş ve yinelenen çerez reddi; aynı köken ve işçi
  yetkisi ayrı. Bu bağlantı testinde önceki **gerçek CPU GLB**
  referans dosyası kullanıldı.
- 390×740 Chromium testinde yanlış anahtar reddi, geçerli anahtar
  ile editör ve çıkış denetlendi. Yerel Workerd arkasında site
  adı taklit edildi; fiziksel Android veya dış Cloudflare testi değil.
- Doğrudan yerel kuyruk regresyonunda **yeni gerçek CPU GLB**
  44,35 sn içinde teslim edildi, önceki referansla SHA-256 aynı,
  Khronos 0 hata/0 uyarı. Kesinti ve sıra korumaları geçti.
- Uzak pilot açılmadı. Ayrı Worker + SQLite Durable Object için
  yalnız bu test kaynağına uygun yayımlama erişimi ve onaylı
  ücretsiz hesap gerekir. Canlı dağıtım akışı kullanılmaz.

Dış pilot örnek ortam: `FORGE_AUTH_MODE=private-pilot`,
`FORGE_PILOT_HOST=<onaylanan-tek-https-host>`.
`EDITOR_TOKEN`, `WORKER_TOKEN` ve `FORGE_PILOT_SESSION_SECRET`
sır olarak kaydedilir; repoya yazılmaz. İşçide
`--private-pilot-host <onaylanan-host>` yalnız bu mod için
kullanılır. Örnek Wrangler yapılandırmasında bütün dış rotalar
kapalıdır.

## Dış rotası kapalı hazırlık paketi

Kısıtlı yayın erişimi tamamlanana kadar, Python 3.11+ ile yalnız
pilot modüllerini yeni bir dizine kopyala:

```sh
python3 prepare_pilot.py /tmp/forge-private-pilot-new
python3 -m unittest -v test_prepare_pilot
cd /tmp/forge-private-pilot-new
npx --yes wrangler@4.171.0 deploy --dry-run --config wrangler.toml --outdir build
```

Hazırlayıcı canlı adı, workers.dev, önizleme, özel rota, farklı hesaba
veya başka Worker'a bağlama ve yapılandırma içinde sır verilmesini
reddeder. Dosya SHA-256 değerleri `pilot-manifest.json` içindedir.
Hazırlayıcı ve kuru çalışma hiçbir şey yayımlamaz. Kontrol 3 test,
8 yanlış yapılandırma ve Wrangler SQLite bağlantısı ile geçti.
Kod değişikliği yalnız paketleme aracında: GLB ve ekran yeniden
üretilmedi; mevcut görsel kanıt önceki testten, fiziksel Android yok.

Dışarıya açmadan önce yalnız Forge deposu için yetkili GitHub
bağlantısı, ayrı pilot Worker, Workers Free doğrulaması ve ayrı sırlar
gereklidir. Mevcut canlı Forge dağıtımı kullanılmaz. Dış cihaz
ve gerçek donanım kesintisi kabulü hâlâ açıktır.

## İlk yayın için dar yetki

Dashboard'da Workers Free doğrulandı. GitHub entegrasyonu yalnız
Forge deposuyla sınırlı. Cloudflare'ın otomatik derleme anahtarı
diğer servisleri ve bütün bölgeleri de kapsıyor; kullanılmaz.

Deney dalındaki `forge-private-pilot-bootstrap.yml` yalnız
`forge-r70-surface-lab` push olayında çalışır. GitHub'da
`forge-private-bootstrap` ortamı yalnız bu dala izin vermeli;
geçici Workers oluşturma anahtarı repo sırrı değil, bu ortamın
sırrı olmalı. İlk çalıştırma istek dosyası olmadan sadece paket
doğrulamasıdır. Uzaktan oluşturma ancak açık istek dosyası, geçici
anahtar, doğru hesap ve route-disabled paketle mümkün. Önce CI'da
gerçek kuru çalışmayı gör; sonra yalnız bir kapalı Worker oluştur
ve geçici hesabı kapsayan yetkiyi kaldır. Bu kayıt yayın kanıtı değildir.
