# F01: Statik CPU hız karşılaştırması ve canlı TripoSG gecikmesi

Canlı statik TripoSG isteği 9. dakikada Kaggle'da hâlâ çalışıyordu.
Daha önceki 236,49 sn bununla aynı iş değildir: [gerçek animasyonlu
TripoSR testi](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/47040706557).
Canlı statik kod soğuk açılışta Python/bağımlılık kurar, SAM2 ve TripoSG
varlıklarını getirir; sonra maske, çıkarım, mobil geometri ve isteğe
bağlı doku işler. Bu aktif istekte aşamaların bireysel süreleri henüz
yok, bu nedenle hangi aşamanın 9 dakikayı tükettiği doğrulanmadı.

## Özel, çevrimdışı hızlı yol ölçümü

Aynı çaydanlıkla dört yeni **gerçek TripoSR CPU** çalıştırması.
2 → 4 → 4 → 2 iş parçacığı; her seferinde yeni süreç, diskte aynı
hazır ağırlıklar, aynı %85 kadraj ve 128 çözünürlük. Tam süreç duvar
süreleri 34,22 / 23,21 / 23,82 / 28,40 sn; medyan 31,31 → 23,51 sn
(%24,9 düşüş). Dört çıktı bit düzeyinde aynı, 19.700 üçgen ve
Khronos 0/0. Aynı GLB beş açıdan görsel olarak incelendi.
Ölçüm hazır model dosyalarını kullanır, bulut kuyruğunu veya TripoSG'yi
ölçmez. Farklı motorun aynı kaliteyi vereceği iddia edilmez.
Mevcut yerel 4 iş parçacığı varsayılanı korunur.

`run_abba.sh` aynı SHA'lı CPU kaynak ve hazır ağırlıklarla tekrarlar;
`summarize_threads.py` giriş, hazırlanmış piksel ve GLB eşitliği
yoksa kaliteyi bozmadan hızlanma iddiasını reddeder.
Sıradaki canlı hız çalışması: TripoSG oturum kurulumu, model çıkarımı
ve son işlemlerin sürelerini ayrı ölç; ön kurulum/sabit ağırlıkları
yeniden kullanabilen işlemci ortamında doğrula. GLB kalite kapısı
kaldırılmaz. Canlı dal, kota ve ücretli hizmet değişmedi.
