# F01 — 03/07 özgün dosya kurtarma ve TripoSR sonucu

- Drive test arşivi gerçek dosya olarak geri alındı. ZIP SHA-256 `049a6d3b45631a52fecb10f7c43415f96ded3ca9192d531ac1a059a6dd577442`, kilitli JSON SHA-256 `fff2aa01f24a577491844f372966953ac58f119358a5b0cfc0fa7e71ca1166d5`. Arşivde **50/50 kaynak dosyanın SHA-256'sı eşleşti**. URL'de sonradan dönen bayt kullanılmadı. 03 ve 07 için tam özgün iki görüntü arşivden alındı. Bu 50 görsel doğrulaması üretim başarısı değildir.
- **03 / ev_esyasi-01, [The Met 14358](https://www.metmuseum.org/art/collection/search/14358), görsel ret.** Kulp boşluğu, emzik ve kapak ana şekli tanınır. Sarı-yeşil yüzey ve kabartma çamurlaşıyor; 3 küçük ayrık parça (toplam 24 üçgen) var. 23.276 üçgen. GLB SHA `51554d5e90c677b3e1494443970bca57fbc0e75ab0b736051e4da4140c214669`.
- **07 / hayvan-02, [The Met 307751](https://www.metmuseum.org/art/collection/search/307751), görsel ret.** Alçak gövde ve üst bombelik korundu. Öndeki oyulmuş ayak/kol gövdeden yeterince seçilmedi; taş yüzeyi düzensiz kabartmaya döndü. 20.464 üçgen, tek kapalı parça. GLB SHA `fff1f1db91362f4dc9b7ba325cb270d8421a97be7905547604de7bff3690b8f2`.
- Aynı TripoSR CPU 128, %85 kadraj. Ön, çapraz, sol, sağ, arka Blender renderı incelendi, R70.34 gerçek aç/kaydet 2/2; dört Khronos denetimi 0 hata ve 0 uyarı. Stok toplamı **0/7 tam görsel kabul**, 43 girdi henüz denenmedi. Yerel kanıt; canlı, Android, varsayılan motor ve F02 değişmedi.

Özel kanıt ZIP'i yerel/uzak SHA-256: `30416760abc9e13f56e36633f24240da1be36f2b17a2ab847b74e4d41b347271`.
