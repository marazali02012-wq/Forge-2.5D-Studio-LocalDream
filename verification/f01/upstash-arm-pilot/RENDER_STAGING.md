# Ayrı Render HTTPS pilotu

`python3 studio/direct-cpu/render_upstash_pilot.py` Render'ın `PORT` ve tam servis Host ayarını kullanır. Canlı Forge servisine eklenmez. Ücretsiz ayrı örnek, otomatik deploy kapalı, pip paketi yok. Gizli değerler, hazır değilse üretim izni yok; `/health` yalnız `active:false`, POST ve OPTIONS 503. İş üretimi veya dış bağlantı yapılmaz.

Üretimi etkinleştirmek için Upstash Basic koruması açık kalmalıdır. `FORGE_UPSTASH_HOST`, `FORGE_UPSTASH_BASIC_PAIR`, `FORGE_WORKER_TOKEN`, `FORGE_RELAY_CLIENT_TOKEN` ayrı test servisinin gizli değişkenleri olur; `FORGE_ACTIVATE_PILOT=1` ancak hepsi ve test işçisi hazırsa açılır. Kullanıcının Upstash hesap parolası değil, yalnız bu önizlemenin geçici Basic parolası gerekir. Anahtar/parola sohbet veya GitHub üzerinden aktarılmaz. Gerçek uzak test bitiminde pilotu kapat ve geçici erişimi kaldır.

9/9 yerel HTTP testi: relay kimlik ayrımı ve 7 regresyon; eksik/hatalı yapılandırma için varsayılan red/503 ve tam açık yapılandırma seçimi. Başlatıcı gerçek üretim veya ölçüm değildir.
