# F01 – Canlı Forge → korumalı Upstash ön kontrolü

4 Aralık 2026 UTC. Canlı Render editörü HTTP 200; indirilen mevcut sayfanın CPU düğmesi HTTPS `/v1/generate` isteğine `Authorization: Bearer` ekliyor. Üretim ayarı ya da dosya değiştirilmedi.

Canlı Forge Origin başlığı ile ayrı Upstash test kutusuna rota ön izni (OPTIONS) denendi: `/v1/generate` HTTP 403 ve CORS izin başlığı yok. Sağlık isteği HTTP 401, `WWW-Authenticate: Basic realm="Preview"`. Farklı kimlik doğrulama yöntemleri ve çapraz kaynak ön izni sağlanmadığından tarayıcı bu yoldan üretim başlatamaz. Yük, kullanıcı görseli, parola, token veya canlı üretim işi gönderilmedi.

Kutu içi aynı makine denemesinde 57,063 sn; canlı uçtan uca hız **ölçülmedi**. Bir defalık özel deneme için sonraki aday: kimliği doğrulanmış sunucu tarafı geçişi veya aynı kaynaktan korumalı test editörü. Önizleme koruması kapatılmayacak. Ana dal ve Render dağıtımı değişmedi.
