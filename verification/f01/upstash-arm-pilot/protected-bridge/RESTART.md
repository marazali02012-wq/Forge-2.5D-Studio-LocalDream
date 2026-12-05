# Ayrı QA sunucusu yeniden başlatma

- Gerçek ayrı HTTPS ARM GLB: 56,314 sn, Khronos 0/0, motor önceden çalışır durumdaydı.
- Sağlayıcının yalnız 7862 test anahtarı resmî kopyala düğmesinden kısa ömürlü yetkili HTTPS alana aktarıldı. Sadece şifrelenmiş kayıt sunucu ayarına taşındı. Ham anahtar, tıklama linki veya OpenSSL özel anahtarı bu depoda yok. 7860/7861 bağlantıları değişmedi.
- Render `dep-dc9mbfvlk1mc73fp0sr0` yeniden dağıtımı canlı; yeniden başlatmadan sonra HTTPS `/health` `static-cold-v1` döndü ve `/qa/box-setup` 404 oldu. Bu, kilitli bağlantının başlatıldığını ve geçici formun kapandığını doğrular; yeniden dağıtımdan sonra GLB henüz istenmedi.
- Upstash init komutu 7862'yi 7860 ile birlikte başlatıyor. İlk gerçek dış HTTPS GLB soğuk testi 05:25 TSİ, ayrılmış temizlik 05:40 TSİ. Bekleme sırasında kutuya elle girmeden test edilecek. Ana Forge, plan ve ücret durumu değişmedi.
