# H08: NVIDIA CUDA seçeneğini yerel başlatıcıya bağlama

Kök neden: GPU seçeneği yönetici, yerel web hizmeti ve kuyrukta
mevcuttu. Normal launch.py başlatıcısı bu seçeneği almıyor, GPU
yorumlayıcısını hizmete aktarmıyordu. Başlatıcıya isteğe bağlı
--gpu-python eklendi. Çalışan CPU önkoşulu ve GPU seçilmediğindeki
varsayılan davranış aynı. CUDA destekli ve sürüm uyumlu yorumlayıcıda
cihaz görünür değilse ayar korunur; yönetici her işte donanımı kontrol
eder. Uyumsuz veya CPU-only yorumlayıcı GPU'yu etkinleştirmez.

- Python regresyonu 55/55. Uyumlu GPU yolunun yerel hizmete
  iletilmesi ve geçici görünmezlik durumları taklitli birim testleridir.
- Gerçek Chromium: temiz Linux kurulumu, dört SHA doğrulanmış varlık,
  GPU adayı olarak CPU-only PyTorch, yerel kuyruk, gerçek tri-mesh GLB
  indirme. 59,373 saniye, Khronos 0 hata / 0 uyarı, harici tarayıcı
  isteği yok. Kanıtlar: results.json, GLB, ekran görüntüsü ve beş açı.
- Beş açı dengeli silueti gösteriyor; gövdede ve kapakta yüzey
  pürüzleri duruyor. Bu test hız/kalite iyileştirmesi değildir.
- Gerçek Tesla T4 doğrudan motor testi önceki 3f33cb5 kaydında.
  Bu başlatıcının gerçek GPU'lu tarayıcı uçtan uca testi, fiziksel kesinti
  ve kalıcı NVIDIA tahsisi açık. Canlı sisteme dokunulmadı.
