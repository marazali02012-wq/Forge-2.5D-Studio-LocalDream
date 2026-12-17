# Arena Kart · Cloudflare REST QA

Bu bağımsız deneme Studio sağlayıcısı değildir. Worker, uygulama veya API anahtarı
oluşturmaz. 6 yerel test yapay yanıtla çalışır; bu paketle gerçek REST denemesi
yapılmadı. Önceki resmi Playground sonucu gerçek ama kare 1024×1024 idi.

## Ön koşul

1. Cloudflare panelinde **aynı hesaba ait Workers Free** planını ve kalan günlük
   ücretsiz kotayı doğrula. Workers Paid veya plan belirsizse çalıştırma. Bu araç
   operatörün verdiği plan/kota teyidini kullanır; hesap ayarını API'den kendi başına
   doğrulamaz. Fiyatı ve altmış nöronluk portre başına güvenlik payını yeniden kontrol et.
2. [Workers AI REST rehberi](https://developers.cloudflare.com/workers-ai/get-started/rest-api/)
   ile yalnız ilgili hesaba ve Workers AI işlemine izin veren kısa ömürlü token
   kullan. HTML, Git, APK, CI logu ve sohbete koyma. Yerel kabukta gizli gir; kamuya açık
   terminal veya log kaydı kullanma. İş bitince değişkeni temizle ve geçici tokenı iptal et.
3. Python 3 ve Pillow gerekir. Kullanılan hesap kimliği ve kota örnek değil, panelden
   doğrulanmış canlı değer olmalı. Önce yalnız ilk portre: kalan kota, kendi komutuna
   `--remaining` olarak yazılır; bu değer tahmin edilmez.

```bash
read -r -p "Cloudflare Account ID: " CLOUDFLARE_ACCOUNT_ID
read -r -s -p "Workers AI token: " CLOUDFLARE_API_TOKEN; printf '\n'
export CLOUDFLARE_ACCOUNT_ID CLOUDFLARE_API_TOKEN
read -r -p "Panelde doğrulanan kalan ücretsiz nöron: " LEFT
python cf_cards.py --verified-free --remaining "$LEFT" --first 1 --count 1 --output portre-qa
unset CLOUDFLARE_API_TOKEN
```

PNG/JPEG/WebP dosyası özgün baytlarıyla saklanır; başka boyut reddedilir. Aynı
çıktı klasörünü kullan. Her POST öncesi bir deneme işareti bırakılır; yanıt belirsizse
yeniden deneme otomatik yapılmaz. HTTP hatası (429 dahil), kota girişinin yeterli olmaması
ve bozuk/yanlış boyutlu yanıt seriyi durdurur. Görsel ilk denetimi geçerse, Free planı ve
kalan kotayı tekrar doğrulayıp aynı klasör ile `--first 2 --count 4` çalıştırılabilir.
Kota günlük hesap geneli; aynı hesabın başka kullanımı da etkiler. Bu testte otomatik
plan yükseltme, alternatif sağlayıcı, kredi alımı veya ücretli tekrar yok.

## Kanıt ve haklar

- [FLUX.2 Klein 4B Cloudflare biçimi ve boyut parametreleri](https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/).
- [Cloudflare fiyat ve Free sınırı](https://developers.cloudflare.com/workers-ai/platform/pricing/).
- [Orijinal model lisansı: Apache 2.0, ticari kullanıma uygun model ağırlıkları](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B). Model lisansı çıktı için
  marka, kişi benzerliği, telif veya ayrı sağlayıcı koşulu garantisi vermez; [BFL hizmet koşulları](https://bfl.ai/legal/terms-of-service)
  ve Cloudflare model sayfası dikkate alınır. Filigran/provenance çıkarılmaz.
- Her portrede özgün dosya, çözünürlük, SHA-256 ve uçtan uca süre kaydedilir. Kuyruk
  süresi ayrı ölçülmüyorsa boş kalır. 96×144 görünüm, yüz, anatomi, ekipman, siluet
  ve görünür filigranı kişi inceler. Test ve hak denetimi bitmeden Studio'ya alınmaz.

`python -m unittest -v`: yalnız yapay yanıtlarla, gizli anahtar ve gerçek ağ çağrısı yok.
