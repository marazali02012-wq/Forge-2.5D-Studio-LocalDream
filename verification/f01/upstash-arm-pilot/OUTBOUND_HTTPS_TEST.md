# F01 — Gerçek dış HTTPS / Upstash ARM kanıtı

5 Aralık 2026. Ayrı ücretsiz Render pilot dağıtımı `dep-dc9ldhgu01pc73ahdosg` (kod `2888d428fcc18cd8c8dee5fac06157397bd7059e`), Upstash Free ARM CPU işçisi dışarıya doğrulanmış HTTPS ile bağlandı. Basic koruması kaldırılmadı, geçici parola taşınmadı. Ayrı anahtarlar; tek, sentetik pilot görseli; canlı Forge dağıtımı ve kullanıcı verisi değişmedi.

- Ayrı Render HTTPS sağlık 200, route `outbound-pilot`; gerçek Forge kökenini belirten OPTIONS **204** (doğrudan Basic Upstash önce 403).
- Tek yetkili HTTPS POST → 200 statik GLB: **62,437 saniye**, 372.732 bayt, 14.284 üçgen, 1 çizim.
- SHA-256 `3a52c98feec7d160474e3322fe4df3ddcc884b1ef8507770d5f1b5a7d095c3e5`, Khronos 2.0.0-dev.3.10: 0 hata, 0 uyarı. İşçi günlüğü `OUTBOUND_CONNECTED` ve `WORK_ACCEPTED` gördü.
- Bu ölçüm gerçek ağ isteğidir, tarayıcıdaki Forge GLB indir düğmesine kadar ölçüm değildir. Canlı editör R70.34 açıldı; test görseli seçiminde dosya onayı/aktarım bekliyor. Boşta kalkış, fiziksel Android, animasyon, yük ve kalıcı hizmet kabulü yok.
