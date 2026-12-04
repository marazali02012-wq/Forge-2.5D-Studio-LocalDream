# Forge → korumalı Upstash: özel bağlantı adayı

Kök neden: canlı editör çapraz kaynak POST öncesi OPTIONS gönderiyor ve Bearer anahtarı kullanıyor. Upstash Basic önizleme OPTIONS 403; dış sağlık yoklaması 401 Basic. Birini diğerinin kimliği gibi göndermek veya Basic korumasını kapatmak çözüm değil.

Aday: `studio/direct-cpu/upstash_relay.py`. Tarayıcı OPTIONS isteğini izinli HTTPS Forge kaynağı için ara servis yanıtlar. Gerçek statik üretim isteği ancak geçerli tarayıcı anahtarıyla gönderilir. Ara servis yalnız sabitlenmiş Upstash HTTPS adresindeki tek rotaya gider, TLS doğrulaması yapar, Basic parolasını ve farklı işçi anahtarını sunucu tarafında ekler. Üretim çalışanı yalnız ikinci anahtarı kabul eder. Yönlendirme izlenmez, tekrar ya da kuyruk yok, tek eşzamanlı üretim, boyut sınırları ve dönen GLB SHA doğrulaması mevcut. Animasyon ve başka işlevler kapsam dışı.

## Pilot kurulumu (canlıya uygulanmadı)

- Upstash'taki ayrı test portunda Basic korumasını açık bırak. Üretim çalışanı `worker` kipinde doğrulanmış yerel Forge CPU çalıştırma dizini ve `FORGE_WORKER_TOKEN` ile başlatılır. `--host` çalışan sürecin gördüğü tam Host olmalıdır; `--upstream-host` Basic korumalı önizleme host adıdır.
- Ayrı, TLS korumalı deneme servisinde `relay` kipi; bağımsız `FORGE_RELAY_CLIENT_TOKEN`, aynı `FORGE_WORKER_TOKEN` ve `FORGE_UPSTASH_BASIC_PAIR` yalnız servis gizli değişkenleri. Hiçbirini HTML'ye, GitHub'a, komut satırı argümanına veya sohbet mesajına yazma. Tarayıcı operatörü yalnız ayrı, sonradan iptal edilecek deneme anahtarını editörün mevcut sunucu anahtarı alanına girer. HTTPS vekilinde 230 sn üzerinde istek sınırı ve geçici pilot erişimi gerekir.
- Otomatik dağıtım yok. Önce ayrı deneme, sonra gerçek canlı editor isteğinin yükleme → GLB indirme süresi. Upstash geçici giriş ve uzak uç doğrulanmadan canlı tamamlandı denmez.

## Kanıt

- Test önce aday modülü yokken kırmızı. İlk yeşil öncesi yerel testte Host alanı bağlantı portuyla geldi ve 403 oluştu; test, vekilin gerçekten geçireceği tam Host ile düzeltildi. Üretim tarafında gevşek Host izni açılmadı. 7/7 otomatik test: geçerli ön izin, ayrı anahtarlar ve tek POST, yetkisiz Origin/Host/anahtar reddi, yanlış rota/dosya, sahte SHA, yönlendirme ve kapı hataları, yapılandırma.
- [Gerçek GLB denemesi](relay-smoke.json): mevcut CPU motoru, yeni sentetik robot girdisi; üç gerçek yerel TCP HTTP sunucusu ve yerel Basic geçit düzeneği. Ön izin 204; tam çıktı 200, 27,663 sn, 489.112 bayt, tek POST. Upstash dış ağı ve canlı editör ölçümü değildir.
- [Khronos 0 hata/0 uyarı](relay-glb-khronos.json). [Dört gerçek Blender görünümü](relay-four-views.jpg): hacim ve yan/arka yüzeyler var; yüzey ve eller yumuşak, oyun görsel kalitesi kabulü değil.
- Önceki doğrudan CPU servisi, editör ve canlı ayarlar değişmedi. Ayrı HTTPS deneme servisi ve Upstash parolasının güvenli sunucu ortamına alınması bekliyor. Public bağlantının Basic koruması kaldırılmadı.
