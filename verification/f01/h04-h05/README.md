# F01 H04/H05 — kontrollü GPU hatasından gerçek CPU ve çevrimdışı GLB
Ortak yönetici, yalnız auto modunda seçilen CUDA işçisi doğrulanmış aygıt yokluğu veya CUDA bellek yetersizliği bildirirse özel yarım çıktıyı temizler ve CPU'yu bir kez çalıştırır. Zorunlu CUDA, bozuk girdi, doğrulanmamış model ve bilinmeyen istisnalar otomatik CPU başarısı olarak gösterilmez. Aktif bulutta fiziksel GPU yok; gerçek GPU kesintisi ve harici kota ölçülmedi.

- **H04 yazılım testi:** 4/4 yeni birim testi. Açıkça enjekte edilen CUDA OOM kontrolü sonrası **gerçek** CPU çıkarımı çalıştı; yarım çıktı silindi. Kaplumbağa GLB'si (12.524 üçgen) temiz H01 çıktısıyla bayt düzeyinde aynı; SHA-256 `3190969d2c89c427d3d49281043f877ae55f766ed67d370628cb1fa11ee670ae`. Önceki beş açı ve Khronos 0/0 aynı dosya için geçerlidir. Enjekte edilen hata fiziksel GPU veya gerçek kota testi değil.
- **H05 geçti:** [H01](../h01/README.md) temiz Linux Python 3.12 kurulumu, iki gerçek model, [H03](../h03/README.md) ortak üretim yolu ve H04 CPU yeniden denemesi. Linux seccomp ile IPv4/IPv6 erişimi yoktu. Kaggle/Cloudflare veya dış üretim sağlayıcısı kullanılmadı. İlk Python/paket hazırlığı internet gerektirebilir.
- H03'ün pozitif CUDA üretimi, H06 kullanıcının cihazı, H07 kullanıcı kuyruğu, H08 fiziksel kesinti, H09 alternatif motor, H10 yük/kapasite açık. Canlı Forge, Dot dalı ve ücretli hizmetler değişmedi.

Güncel adayla `python3 pkg/runtime.py install --runtime ./forge-runtime --download-assets`; sonra `python3 forge-runtime/manager.py --runtime ./forge-runtime --device auto --image resim.jpg --output sonuc`. Ağırlık ZIP'e dahil değildir; ilk kurulum indirir veya `--assets` ile mevcut dosyaları doğrular. Linux paketi varsayar.

[Özel Drive paketi](https://drive.google.com/file/d/1RwH85jyG0gRs-HSaBPwDU0s_GzsJdhW4/view), geri indirme SHA-256 `936144c74076a040d2b51c217c32159908245eb9c49887a449ca441874625f59`.
