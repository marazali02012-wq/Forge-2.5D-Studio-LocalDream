# F01 — Gerçek tarayıcı HTTPS ve Upstash indirme testi

5 Aralık 2026 UTC. Ayrı Render HTTPS pilotu `dep-dc9lj259el5s73eq7pv0`, kod `5b842133cc14c1f7d011ce2bc9bad44825347b86`, Upstash Free ARM CPU. Kullanıcı cihazından dosya okunmadı: ayrı deneme sayfasının içine gömülü aynı sentetik PNG (SHA c3be5bb4a9bd3eb8a0fbe0bb81a996206352a4fb4cc8a4923f545cb23ee6531c). Normal Forge canlı editöründeki dosya yükleme onayı bu testin parçası değildir, onun yerine geçmez.

- Tarayıcıdaki gerçek düğmeye tıklama → tamamlanmış Chrome indirmesi **53,210 saniye**. Sayfanın kendi sayacı: indirme başlatılana dek **53,13 saniye**.
- İndirilen dosya: **372.732 bayt, 14.284 üçgen**. SHA-256 `3a52c98feec7d160474e3322fe4df3ddcc884b1ef8507770d5f1b5a7d095c3e5`. Aynı görüntünün 62,437 sn önceki dış HTTPS koşumuyla dosya birebir eşleşti. Khronos 0 hata/0 uyarı.
- Korumalı Upstash giriş portu değiştirilmedi; tek işçi ayrı anahtarla dışarıya bağlandı. Canlı Forge dağıtımı, kullanıcı fotoğrafı, fiziksel Android, animasyon, soğuk başlangıç ve sürekli yoğun trafik kabulü açık.
- [Doğrulanmış aynı GLB'nin özel ZIP'i](https://drive.google.com/file/d/1DUY9GCZixNoyX3rVGR0WK5xpvZIrajPT/view?usp=drivesdk), ZIP SHA-256 `7e3dc036b2d22f881c02461806c9e18844aba85b9b643f8d50e52ce043c8287a`.
