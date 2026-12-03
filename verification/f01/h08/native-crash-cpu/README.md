# H08: CUDA işçisi rapor bırakamadan çökerse güvenli CPU dönüşü

Bir CUDA işçisi işletim sistemi sinyaliyle sonlanırsa Python
backend-failure.json dosyası yazamayabilir. Eski yönetici, dosya
olmadan GPU görünürlüğünü yeniden kontrol etmeden işi durduruyordu.

Yalnız otomatik aygıt seçimi ve SIGABRT/SIGBUS/SIGSEGV durumlarında,
rapor yoksa aynı CUDA Python ortamı yeniden yoklanır. CUDA paketi
yanıt veriyor ama kullanılabilir aygıt kalmamışsa yalnız mevcut
işin yarım klasörü temizlenir ve bir kez yerel CPU denenir.
CPU dâhil normal yol, zorunlu CUDA ve açık hata raporu kuralları
değişmedi. SIGTERM/SIGKILL, normal hata kodu, GPU hâlâ çalışıyorsa
veya yoklama sonucu belirsizse yeni geri dönüş tetiklenmez.

Test: 58 Python regresyonu. Entegrasyonda gerçek alt süreç SIGABRT ile
sonlandırıldı, GPU yoklama yanıtları taklit edildi. Ardından gerçek
ağsız CPU çıkarımı yapıldı; yarım çıktı yayımlanmadı, GLB önceki
yerel tarayıcı CPU çıktısıyla birebir. Fiziksel kart çıkarılmadı ve
donanım hatası üretilmedi. Canlı sistem, model ayarları ve kalite
kararları değişmedi; F01 açık.

Bağımsız Khronos: 0 hata, 0 uyarı. Blender'da ön, sağ, arka, sol ve
çapraz karelerde önceki CPU referansına göre farklı piksel yok.
