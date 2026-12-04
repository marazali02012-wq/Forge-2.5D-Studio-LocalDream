# F01 – Upstash Free ARM CPU pilotu

Deney: 4 Aralık 2026 UTC. Taban: `d679319872bdedb9959fba214a94d8cd5afcca2f`.
Ücretsiz Python Box, Linux aarch64, cgroup 2 vCPU / 4 GiB, 10 GB disk.
Kart, ücretli plan, aracı kod yazma hizmeti, GitHub hesabı bağlantısı, canlı
Forge değişikliği veya dış bağlantı açılmadı.

Sürüm: 3.11.14 ARM Python, PyTorch 2.5.1 CPU ve torchvision 0.20.1; mevcut
kilitli Forge CPU model/TripoSR girdileri. x86 başlatıcısı değişmedi;
mevcut `runtime.py` doğrulanmış ARM Python yorumlayıcısıyla çalıştırıldı.
Çıkarım Linux seccomp ağ kapısının özdenetimini geçti. İki iş parçacığı,
128 çözünürlük, aynı, yeni sentetik miğfer görseli; kullanıcı fotoğrafı yok.

| Gerçek deneme | Sonuç |
| --- | --- |
| Yerel komut, kurulum hariç | 79,372 sn, işçi 3.864.584 KiB azami RSS |
| Yetkili HTTP yükleme → GLB, aynı Box loopback | 57,063 sn, HTTP 200, iş 57.062 ms |
| Yetkisiz origin / yanlış anahtar | 403 / 401 |
| Çıktı | 12.002 tepe, 24.000 üçgen, 625.356 bayt, iki dosya aynı SHA-256 |
| Khronos 2.0.0-dev.3.10 | Her iki GLB 0 hata, 0 uyarı |
| Cgroup | Bellek taşması ve OOM kill 0 |

SHA-256: `3f81a325bd9cf720a22b5d6e9d9cb725f237bc956eb51a7838b908775c94ec5c`.

İlk HTTP sağlık yoklaması servis açılırken bağlantı reddi aldı, sonraki
yoklama 200. Aynı kurulum yanlışlıkla yeniden başlatıldığında mevcut
runtime dizinine yazmayı reddetti; özgün iş tamamlandı. Dönen dosya
başlığı, Content-Type ve SHA doğrulandı; teknik doğrulama görsel kalite
kabulü değildir. Görsel çok açılı denetim, fiziksel Android, animasyon,
dış HTTPS ve kullanıcıya açık Forge bağlantısı doğrulanmadı. Ücretsiz
sınır 5 CPU saati/ay; uzun süreli yük ve uykudan dönme ölçülmedi.
Sıradaki adım: kullanıcı onayıyla kimlik doğrulamalı geçici HTTPS pilotu.
