# Ayrı deneme yayını ve geri dönüş paketleri
- Gerçek yayımdaki R70.34 ana HTML HTTPS'ten alındı. Sabit SHA doğrulanmadan paket üretilmez. Ana sayfa aday ve geri dönüş paketlerinde yayımdaki dosyayla bayt bayt aynı.
- Aday 2.941.374 bayt, yalnız ana sayfa ve ayrı 3D deneme sayfası; geri dönüş 1.468.821 bayt, yalnız orijinal ana sayfa. [SHA-256, yollar ve geri dönüş kaydı](release-checksums.json). Statik ZIP'te anahtar ve Render ayarı yok.
- İki ayrı üretim aynı ZIP ve manifest SHA'larını verdi. Her arşivin CRC'si ve iç baytları doğrulandı. 42 birim/regresyon testi geçti; yanlış temel, sınır ve var olan klasöre yazma reddedildi. Arayüz değişmedi, görsel kanıt [önceki gerçek tarayıcı testinde](mobile.jpg).
- Üretim: `python studio/direct-cpu/release/bundle_static_pilot.py PINNED_PUBLISHED_HTML NEW_DIRECTORY`. Her iki ZIP 30 MB altında. Bu iş platforma dağıtım yapmaz.
- Paket hazır, yayın güvenlik kapısı açık değil: gerçek ilk istekte otomatik açılış ve 5 dakika içinde GLB; sonra ana adresin dar kapsamlı canlı provası. Bekleme sırasında üretim isteği yok.
