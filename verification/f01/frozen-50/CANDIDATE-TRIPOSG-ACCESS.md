# Ayrı aday: yerel TripoSG için erişim ve önkoşul kontrolü (04.12.2026)

[Resmî model kartı](https://huggingface.co/VAST-AI/TripoSG) ile [resmî kaynak](https://github.com/VAST-AI-Research/TripoSG) kontrol edildi. Model deposu açık/hesap gerektirmiyor ve sabit anlık sürüm `2c1c516d22d58db486a058d98d31bb6177344e06` kartı MIT. Üç resmî safetensors dosyasının yalnız ilk 1.024 baytı HTTP 206 ile indirildi; geçerli üstbilgi başlangıcı görüldü. Tam dosya indirilmedi, tam SHA veya çıkarım doğrulanmadı. Önceki erişim engelinden farklı olarak bu üç bayt aralığı bugün ulaşılabilir.

| Dosya | Bayt | Yayımlanan LFS SHA-256 |
|---|---:|---|
| Dinov2 | 1.217.522.888 | `399fba97a95f22c36834418bc69373364a99af3a1153da1c0fb31db567c92e23` |
| Akış modeli | 5.758.280.104 | `9192b5923f7b605b394192809aa2ceb73bf0f4009674d8e3b999b45bb97d4bf2` |
| VAE | 970.685.468 | `a2e667c24927a5a35e5f19fcb4c75890e9399aa966b6db8131d7df733a750c8b` |

Toplam 7.946.488.460 bayt. Bu bilgisayarda 7,7 GiB disk boş, ~9 GiB bellek kullanılabilir, swap yok. Tam ham model kurulumu ve geçici dosyalar için güvenli pay kanıtlanmadı; indirme başlatılmadı. Resmî model CUDA ister; daha önceden ayrı ortamda çalıştırılmış CPU sarmalayıcısı vardır, bu bilgisayardaki yeni aday için süre veya kalite kanıtı değildir. Sonraki ayrı deney, yalnız güvenli disk/RAM ile doğrulanabilir veri tipi ve hesap gerektirmeyen ağırlık erişimi varsa bir sabit zor şekille sınırlı. Üretim varsayılanı, stok sonucu ve canlı hizmet değişmedi.
