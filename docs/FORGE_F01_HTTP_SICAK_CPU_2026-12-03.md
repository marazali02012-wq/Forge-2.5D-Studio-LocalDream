# Forge F01 — Sıcak CPU ile yerel uçtan uca A/B

Yalnızca F01 deneme dalı. Canlı servis, Astra dalları ve üretim ayarları değişmedi. F02 açık değil, bekliyor.

## Gerçek A/B, yerel ve tek işlem sırası

Sabit Forge `91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd` HTTP API'si, 128 çözünürlük, dört CPU iş parçacığı. Aynı FIFO: animasyonlu okçu, statik demlik, animasyonlu okçu. Soğukta her iş için yeni API/çıkarım işlemi, diğerinde mevcut API ve aynı model işlemi. Yerel testte altı gerçek TripoSR üretimi; sahte GLB veya hazır model kullanımı yok. Uçtan uca burada yerel FIFO → HTTP → model/iskelet → GLB aktarımı → sağlaması ve diske yazma demek; Kaggle sırası, dağıtım ve gerçek İnternet gecikmesi kapsam dışı.

Üç işlik süre, süreçlerin kapanışı dahil: **110,76 → 70,86 sn** (39,90 sn fark, %36,03). Tek deney, medyan veya üretim SLO'su değil.

| İş | Soğuk POST→GLB başlığı (sn) | Kalıcı POST→GLB başlığı (sn) | Kalıcı yerel FIFO bekleme (sn) | Kalıcı iskelet (sn) |
|---|---:|---:|---:|---:|
| İlk okçu | 31,22 | 39,30 | 0,00 | 5,16 |
| Demlik | 39,26 | 13,91 | 39,46 | yok |
| Son okçu | 38,96 | 17,00 | 53,38 | 4,99 |

Model önbelleği: soğukta 3/3 yükleme; kalıcıda ilk yükleme ve ardından 2/2 isabet. A–B–A sırası iki girdinin birbirine karışmadığını doğruladı. Aynı işin iki GLB SHA-256 değeri eşleşti, okçuda 26 kemik/5 beklenen klip, demlikte sıfır kemik/klip. Tel tesliminden sonra gerçek HTTP gövdesi ve sunucu SHA-256 değeri karşılaştırıldı. Yerel posta aktarım ve doğrulama/yazma süreleri ayrı ölçüldü. Sunucu kapanışında iş dizini kalmadı; kütüphanenin veri içermeyen Torch yardımcı modülü sadece deneme çalışma alanında temizlendi.

## Canlıda neden aynı sonuç henüz yok?

Sabit Kaggle işi zaten yeniden kullanılabilir çıkarım sürecini başlatan API'yi açıyor, ancak tek istekten sonra API'yi kapatıyor. Sonraki işler yeni çekirdek ve yeni kurulum. Deneyin kazancı, aynı işlemi ikinci ve üçüncü gerçek işte açık tutmaktan gelir. Canlı 236,49 saniye ölçümü değiştirilmedi ve süre farkı ona uygulanamaz.

Ücretsiz/ücretli incelemesi: [HF Spaces](https://huggingface.co/docs/hub/spaces-overview) ücretsiz CPU donanımını listelese de yeni Docker/Gradio Space açmak ücretli plan gerektiriyor. [Cloud Run minimum örnek](https://docs.cloud.google.com/run/docs/configuring/min-instances) boşta da faturalandırılabiliyor. Bu deney için alınan üyelik, açık fatura veya yeni dış servis yok.

Sıradaki doğrulama: mevcut ücretsiz ortamda olası kalıcı süreç için arıza/yeniden başlama ve bellek profili. Kullanıcı görseli veya anahtarı depoya yazılmaz. Canlıya geçme kararı verilmeden F01'i kapatma.

## Gerçek editör ve görsel denetim

GitHub'daki canlı dalın R70.34 HTML'si sabit kaynaklardan yerelde derlendi (HTML SHA-256 `1c3cd0cc8ade911e4210f08143c3513862e78fdfea9e00f7feb2f16b93445115`). Tarayıcı çevrimdışı Chromium 141, 800×360; fiziksel Android değil. HTTP'den gelen animasyonlu okçu editörde beş klibi oynattı, beş açıdan incelendi. Editörün tekrar indirdiği GLB HTTP çıktısıyla SHA-256 aynı. Demlik içe alındı ve 19.700 üçgenlik geçerli statik sahne görünür. JS hatası/dış ağ isteği yok. Altı HTTP GLB'de Khronos 0 hata, 0 uyarı ve 0 bilgi. Okçu yan açıdan hâlâ ince; demlik biçimi korunuyor fakat ön sahnede giriş yönü nedeniyle ağzı aşağı ve yüzey dalgalı. Yeni görünüm iyileştirmesi iddia edilmiyor.

İlk kalıcı koşu **daha hızlı değildi** (39,30 sn'ye karşı 31,22 sn). Kazanç, izleyen iki işte; soğuk başlangıcı ve canlı bekleme problemini çözmez. Yerel HTTP isteğinden doğrulanmış dosyaya ayrı süreler, kuyruk ve iskelet dahil [ölçüm kaydında](../verification/f01/http-cache-lab/results/real-http-ab.json). [Test girişleri ve tekrar çalıştırma](../verification/f01/http-cache-lab/README.md).
