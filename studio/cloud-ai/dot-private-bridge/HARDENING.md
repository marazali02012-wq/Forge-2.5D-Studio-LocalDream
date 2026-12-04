# Özel Forge–Dot pilotu: kapasite, kesinti ve yayın kapısı

Yerel gerçek test: Miniflare/Workerd + Chromium 390×740 + Forge CPU.
Fotoğraf kuyruğa alındı; sayfa yenilendiğinde yalnız iş kimliği kaldı.
Anahtar saklanmadı. Dot açılınca aynı iş alındı ve 39,01 sn içinde
GLB tarayıcıya ulaştı (CPU işçisi 28,88 sn). Khronos 0 hata/0 uyarı,
dış tarayıcı isteği yok, referans GLB ile bayt farkı yok. Açıkça
onaylanan kuyruk silme işlemi indirilen dosyayı silmedi.

## Ne zaman bekler, ne zaman reddeder?

- **6 açık iş, 1 çalışan iş, 48 saklanan kayıt.** Sonuçlanan iş açık
  sırayı doldurmaz. 7. açık iş 429 alır; aynı fotoğraf tekrar
  gönderilirse mevcut iş aynen döner. 48 toplam sınırına gelince 24
  saati dolan kayıtlar temizlenir veya sahibi sonuçlanan kaydı açıkça
  silerek yer açar. Açık işler silinemez. Eski GLB'ler sessizce ezilmez.
- En çok 1,5 MB/girdi ve 1,5 MB/GLB. Yuvada kaynak veya sonuç olmak
  üzere 48 × 1,5 MB = 72 MB saf dosya verisi, geçici tek çıktı
  yazımında 73,5 MB'a kadar; SQLite metadatası, geçmişi ve tarayıcı
  kopyaları bu hesaba dahil değildir.
- Bir iş için GPU/CPU yerel çalıştırma üst sınırı 300 sn; iş izni 6 dk.
  Dot kesilirse alarmda iş tekrar sıraya alınır. İkinci izin de dolarsa
  iş başarısız olur; eski izin dosya okuyamaz, sonuç yazamaz veya işi
  iptal edemez. Bu kayıp senaryolarında Workerd test saati ilerletildi;
  gerçek 6 dakika ve 24 saat beklenmedi. Fiziksel GPU kesilmedi.
- En son iki basit CPU örneğinden 40–65 sn/iş varsayılırsa, **Dot
  açıkken** altı iş yaklaşık 4–6,5 dk. Bu altı gerçek ardışık iş
  ölçümü değil. İki hız sınırına takılan altı işin hesap üstü
  6×2×6 dk = 72 dk, yalnız Dot zamanında iş alırsa. Dot kapalıysa
  bitiş süresi garanti edilemez. 24 saat sonunda geçici kayıt silinir.
- `dot_worker.py --max-jobs 6` hazır işleri sıralı alır.
  Varsayılan bir iş, sürekli çalışan servis değildir. İşçi bağlantı
  hatası alırsa durur; operatör yeniden başlatır. Bir işin izni
  bitene kadar başka işçi o işi üstlenemez.

## Cloudflare hesabı ve güvenli yayın

- [Workers günlük istek sınırı](https://developers.cloudflare.com/workers/platform/limits/)
  ve [Durable Objects ücretsiz istek bütçesi](https://developers.cloudflare.com/durable-objects/platform/pricing/)
  100.000/gün. Bu uygulamaya özel ayrılmış kota değil, hesap başına
  bütçedir. İstek sayısı model üretim adedi değildir. Bir işçi her üç
  saniyede sorgularsa 1.200/saat; tarayıcı sıradayken 8 sn'de bir
  450/saat, üretimde 3 sn'de bir 1.200/saat. Bir işçi ve bir tarayıcı
  24 saat boyunca sürekli en sık aralıkta sorgulasa 57.600 sorgu;
  yükleme, indirme, alarm ve diğer uygulamalar ayrıca sayılır.
  Pilot gerçekte süre ve iş sayısı ile duruyor; bu 24 saat açık servis
  veya garanti edilen ücret hesabı değildir.
- Çalışan CPU Dot'ta; fotoğraf/GLB aracısı Cloudflare olur. Cloudflare
  kapalıysa aracı durur. [Cloudflare Access servis anahtarı](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/)
  ayrı bir HTTPS test adresinde gerekir. İşçi token, Access ID ve
  Access secret ayrı ortam değişkenleridir. HTTP uzak adres, eksik
  Access ve yönlendirme reddedilir. Anahtarlar tarayıcıya, kaynak
  depoya veya test kanıtına yazılmadı.
- Gerçek Cloudflare dağıtımı, mevcut Forge Üret düğmesi ve fiziksel
  Android test edilmedi. Canlı Worker'a ve kullanıcı verilerine
  dokunulmadı. Dış test için ayrı, sahibiyle sınırlı adres gerekir.

## Tekrar komutları

Önce aynı dizindeki README.md'deki bağımlılıklar. Sonra:

```sh
node queue_failure_test.cjs /ornek/teapot.png
node queue_restart_test.cjs /ornek/teapot.png
python3 -m unittest -v test_dot_worker.py
node private_bridge_e2e.cjs /forge/runtime /ornek/teapot.png /yol/headless_shell ./yeni-kanit
```
