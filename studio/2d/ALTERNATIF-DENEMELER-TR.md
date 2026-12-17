# Filigransız ve 0 TL alternatif kabulü • 17 Aralık 2026

- **Cloudflare Workers AI:** Hesap ekranı oturum istedi. Yetkili Workers Free
  bağlaması ve faturalama sınırı doğrulanamadığı için üretim çağrısı yapılmadı.
  [Free fiyat tablosu](https://developers.cloudflare.com/workers-ai/platform/pricing/)
  10.000 neuron/gün ortak kota bildiriyor. Paid aşımı ücretlendirdiğinden bu
  aday kendiliğinden etkinleşmez. Klein 4B 512×768 kabul edebilecek biçimde
  belgeli; canlı görsel, görünür filigran yokluğu ve pratik kapasite doğrulanmadı.
- **Hugging Face ZeroGPU:** İki ayrı [resmî BFL
  demosu](https://huggingface.co/black-forest-labs/spaces). Tek, anahtarsız test:
  FLUX.1-schnell 512×512 (~31 sn) ve FLUX.2 klein 4B 512×768, seed 83511,
  4 adım, CFG 1, istem genişletmesi kapalı (~32 sn). Her ikisi de kuyruk kimliği
  verdi, olay akışı hata ile kapandı. **0/2 görsel.** Bu süre hata süresidir,
  üretim süresi değildir. Neden görünmedi, kota doldu varsayılmadı. Çıktı
  gelmediği için filigran da doğrulanmadı. [ZeroGPU şartları](https://huggingface.co/docs/hub/spaces-zerogpu).
- **Lisans:** [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B)
  model kartı Apache-2.0. 9B ve Dev modellerinin ağırlık lisansları aynı değildir.
  Model lisansı tek başına çıktının tüm ticari hakları veya filigranı hakkında
  garanti olmaz. [Resmî demo kaynağı](https://huggingface.co/spaces/black-forest-labs/FLUX.2-klein-4B/blob/main/app.py)
  istemi ve sonucu moderasyon yoluna gönderiyor; özel referans yüklenmedi ve
  saklamama garantisi varsayılmadı.
- **Google Gemini:** [Uygulama planı/kotası](https://support.google.com/gemini/answer/16275805)
  ile [görsel API tarifesi](https://aistudio.google.com/docs/pricing) ayrı.
  Aboneliksiz uygulama kullanımı Studio için ücretsiz görsel API hakkı değildir;
  SynthID ve ticari şartlar ayrıca değerlendirilir. API çağrısı yapılmadı.
- **[AI Horde](https://aihorde.net/docs/image/):** Anonim erişim dokümante,
  ama gönüllü işçi kapasitesi, sıra ve dinamik boyut limiti var. Kontrolde aynı
  model kuyruğu yaklaşık 15 dakika tahmin ediliyordu; 512×768 anonim kabulü
  garanti değildi. Tek bağlantı denemesi yanıt alınmadan kesildi; kabul edilmiş
  iş kimliği veya görsel doğrulanmadı, yeniden denenmedi ve pilotta açılmadı.
- **Etkin motor kararı:** Filigranlı Classic doğrulanan ağ seçeneği olarak kaldı.
  Yerel Tiny-SD, kurulu ve doğrulanmış kendi sunucusunda **deneysel taslak**;
  bazı gerçek çıktıları görünür filigransız fakat tutarlı yayın kalitesi değil.
  Görsel üretimi dönmeyen sağlayıcılar entegrasyonda hazır gösterilmez.
  Otomatik geçiş yalnız izin verilmiş, ücretsiz olduğu doğrulanmış motorlar
  arasında ve ilk iş hiç gönderilmemişse bir kez mümkündür; referans aktarılmaz.

Yeni abonelik, kredi alımı, servis dağıtımı veya 3D değişikliği yoktur.
