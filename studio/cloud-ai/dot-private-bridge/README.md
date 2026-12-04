# Forge Studio ↔ Dot özel bağlantı pilotu

**Kartsız giriş alternatifi:** [Güvenlik, kanıt ve yayın durumu](CARDLESS.md).

**Güncel pilot:** [Kesinti denetimi, sayısal kapasite ve yayın kapısı](HARDENING.md).
Aşağıdaki süreler ilk pilotun ölçümleridir; güncel sonuçlar ayrı kayıtta.

**Yerel doğrulama, Cloudflare'a dağıtılmadı.** Canlı çalışma dalındaki
Forge Worker doğrudan Kaggle iş akışını kullanıyor; değiştirilmedi.
Bu ayrı kuyruk uygulaması Cloudflare Durable Object/SQLite içindir.
Yerelde gerçek Workerd (Miniflare), 390×740 Chromium ve Dot'un
doğrulanmış gerçek Forge TripoSR CPU kurulumu ile çalıştırıldı.

- Tarayıcıdan fotoğraf yükleme → Dot kapalıyken bekleme → Dot'un giden
  istekle işi alması → ağdan yalıtılmış CPU çıkarımı → tarayıcıdan GLB.
  Dot üzerinde dışarı açık port yok.
- Gerçek CPU işçisi 34,59 sn, Dot işçisinin başlatılmasından tarayıcı
  indirmesine 42,94 sn. 513.496 bayt; Khronos 0 hata/0 uyarı.
  İndirilen dosya önceki doğrulanmış CPU referansıyla bayt eşit.
- Uygulama ve işçi için ayrı gizli anahtar; yetkisiz roller, yanlış iş
  izni, bozuk/iri görüntü ve sonuçtan önce indirme reddedildi.
- Eş zamanlı üç talepte aynı fotoğraf tek iş; eş zamanlı üç işçi
  başvurusundan yalnız biri izin aldı. Ayrı yerel testte Workerd
  yeniden başlatıldığında bekleyen iş SQLite'da duruyordu.
- Pilot tek kullanıcı; en fazla altı açık iş ve 48 saklanan kayıt, fotoğraf ve GLB başına
  1,5 MB, çalışma izni 6 dk. İşçi hazır olduğunda giden bağlantıyla
  tek iş alır. Geçici üretim dizini kapatılır; başarılı veya başarısız
  işler kaynak fotoğrafı siler. Kuyrukta kalma ve sonuç üst süresi
  24 saat olarak tasarlandı; 24 saatlik gerçek bekleme testi yapılmadı.
- Fiziksel Android, mevcut Forge editörüne ekleme, dış HTTPS bağlantısı
  ve 7/24 tahsis yok. Ayrı erişim korumalı Cloudflare test adresi
  oluşturulmadan uzaktan kullanılmaz. Var olan dağıtım iş akışı
  mevcut canlı Worker'ı güncellediği için çalıştırılmadı.

## Yerel tekrar

Node.js 22+, Python 3.11+, destekli Chromium ve kurulmuş doğrulanmış
Forge Linux runtime dizini gereklidir. Örnek görsel TripoSR'nin
resmî çaydanlık PNG'sidir. Test rastgele yerel anahtarlar üretir,
gerçek hesabı veya kullanıcı görselini kullanmaz.

```sh
npm ci --ignore-scripts
npx playwright install chromium --only-shell
node private_bridge_e2e.cjs /forge/runtime /ornek/teapot.png /yol/headless_shell ./yeni-kanit
node queue_restart_test.cjs /ornek/teapot.png
```

Dış özel pilot ancak ayrı Worker ve sahibiyle sınırlı Cloudflare Access
koruması doğrulanırsa gerekir. Örnek Wrangler dosyası doğrudan dış
yayın açmaz. Ayrı asgari yetkili erişim ile yalnız test adı kullanılır.
İşçi anahtarı HTML'ye, GitHub'a veya Drive'a yazılmaz.

Uygulama ve dosya hikâyesi için tartışma: [Cloudflare Durable Objects SQLite](https://developers.cloudflare.com/durable-objects/best-practices/access-durable-objects-storage/).
