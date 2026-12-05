# F01 · Tek işlik çevrimiçi telefon testi

- Birincil korumalı Upstash yolu: 01:49:45 UTC, HTTP 503, dosya yok. Bu denemede soğuk açılış kanıtlanmadı.
- Alternatif: aynı ayrı QA Render servisi, özel ve kısa ömürlü tek iş daveti. Ana Forge değişmedi. İşçi dışarı doğru TLS açar; halka açık işçi portu yoktur. İstemci ve işçi yetkileri ayrıdır. Relay fotoğrafı bellekte tutar; işçi onu kapalı geçici dizinde işler. Davet oturumu yalnız bir üretimi alabilir.
- Kök neden (alternatif bağlantıda): Python http.client doğrudan DNS üzerinden çözemedi. urllib ortamın yapılandırılmış HTTPS bağlantısını kullanır; sertifika doğrulaması korunur, yönlendirme izlenmez. Mevcut anahtarlar yayımlanmadı.
- [Dış HTTPS gerçek test](result.json): yeni fixture fotoğrafından 37,137 sn'de GLB (HTTP 200, 372.732 bayt, 14.284 üçgen, Khronos 0 hata/0 uyarı). İkinci işçi sahibi için hazır; yetkisiz/studio 303, davet sayfası 200. Kullanıcının fiziksel telefondan kendi fotoğraf denemesi henüz doğrulanmadı.
- 44 regresyon geçti. Önceki [tarayıcı görsel kabulü](../fresh-photo/REPORT.md) aynı arayüzü iki yeni GLB ile yerelde doğruladı. Geçici işçi kapanınca bu yol sürekli servis değildir. Ana yayın/kalıcı hız/kalite kabulü açık.
