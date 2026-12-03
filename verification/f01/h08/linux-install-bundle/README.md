# H08 Linux kurulum paketi ve temiz kurulum testi

Paketin kaynak commit'i: [`fedaf035956413315bbfd0ed4020505838a755fc`](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/commit/fedaf035956413315bbfd0ed4020505838a755fc).
Dosya: `Forge_Studio_H08_Linux_Kurulum.zip`, 99.528 bayt.
SHA-256: `25a9ea96a62c8d5756ea2ea22b1b7d014cb93f50fc4fee14ccbf6a844515dfa4`.
Özel Drive'a kaydedildi ve yeniden indirilerek bayt bayt eşleşti.

ZIP güncel Forge Linux başlatıcısı, NVIDIA ön kontrolü, CPU geri dönüşü,
pinli TripoSR kaynak arşivi, bağımlılık kilidi ve kurulum açıklamasını
içeriyor. Model ağırlıkları, kurulu Python/wheel veya GPU sürücüsü dahil
değil. Eski çalışma ortamı üzerine yazılmadı. Bu Android paketi değil.

Test yeni açılmış ZIP'ten ve boş kurulum dizininden çalıştırıldı.
52 dosya SHA doğrulaması ve 58 Python testi. Dört doğrulanmış model
varlığı ve önceden kurulu CPU Python kullanıldı. Fiziksel GPU kesintisi
ve kalıcı NVIDIA tahsisi yapılmadı. Güncel paket ile pozitif GPU
başlatıcısı birleştirmesi yeniden gerçek karta karşı test edilmedi;
[önceki gerçek T4 tarayıcı kaydı](../remote-browser-t4/README.md) ayrı.

Gerçek Chromium arayüzü, yerel kuyruktan CPU GLB'yi bu turda 64,257
saniyede indirdi. Khronos 0 hata/0 uyarı, dış HTTP isteği 0 ve GLB
önceki referansla bayt eşit. Blender 4.3.2 ile beş açı yeniden
render edildi; her açıda farklı piksel sayısı 0. Test edilen
kurulumun manager.py dosyası ZIP'teki son kesinti düzeltmesiyle aynı.
