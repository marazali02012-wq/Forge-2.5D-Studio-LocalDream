# ComfyUI / SDXL: kendi sunucunla yedek motor

## Kaggle kararı

**Kaggle ücretsiz kaynaklarını Studio'nun görsel üretim servisi olarak bağlamıyoruz.**
Kaggle ekibi görsel üretim hizmetlerini, genel servis barındırmayı ve LLM
uç noktalarını ücretsiz hesaplama kaynaklarına uygun görmediğini ve bu kullanımın
durdurulabileceğini bildirdi. Bu nedenle tünel, herkese açık ComfyUI adresi,
arka planda açık tutma veya kullanım kotasını dolaşma kurulumu yok.

- [Kaggle ekibinin açıklaması](https://www.kaggle.com/discussions/product-feedback/766456)
- [Resmî GPU kullanım sayfası](https://www.kaggle.com/docs/efficient-gpu-usage):
  haftalık kota yaklaşık 30 saat, talep ve kaynak durumuna göre daha yüksek olabilir.
- [Notebook belgeleri](https://www.kaggle.com/docs/notebooks):
  hızlandırıcı panelden seçilir; kısıtlar güncel hesap ekranından doğrulanır.
- [Kullanım şartları](https://www.kaggle.com/terms)

Notebook ortamını politika kapsamındaki ML geliştirme işlerinde kullanmak ayrı
bir konu; Studio servis barındırması için buradan bir izin çıkarılamaz.

## Sahibi olunan bir ComfyUI makinesi varsa

1. [ComfyUI resmî kurulum kılavuzunu](https://docs.comfy.org/installation/manual_install)
   kullan. Varsayılan gibi yalnızca loopback dinlet; doğrudan internete açma.
   ComfyUI'nin kendi arayüzü ve tam API'si Studio kullanıcılarına sunulmamalı.
2. [Stability AI'nin SDXL 1.0 Base dosyasını](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/sd_xl_base_1.0.safetensors)
   lisansını kontrol ettikten sonra `ComfyUI/models/checkpoints/` altına koy.
   [Model lisansı](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/main/LICENSE.md)
   kullanım/dağıtım kısıtları içerir; “her görsel koşulsuz ticari” anlamına gelmez.
3. Studio'nun sunucu oturumu aynı makinede değilse, zaten sahibi olduğun
   makineyi yalnızca doğrulanmış özel ağda veya HTTPS üzerinden erişilebilir
   **kimlik doğrulamalı** bir ağ geçidine bağla. Ağ geçidi başlıktaki Bearer
   anahtarını denetlemeli, sadece `POST /prompt`, `GET /history/<id>`,
   `GET /view` yollarını Studio sunucusuna açmalı. Referans modu açıkken yalnız
   bu listeye `POST /upload/image` da eklenir. Diğer istemcilerin, tünellerin,
   CORS'un ve ComfyUI yönetim uçlarının halka açılmasına gerek yok.
   Ayrı origin için HTTPS zorunlu. Aynı makinedeki loopback HTTP yalnızca
   erişimi kısıtlanmış bir ağ geçidi için kabul edilir.
4. Bilgileri sadece **Studio sunucusunun gizli ayarlarında** tanımla:

   ```dotenv
   COMFY_ENABLED=1
   COMFY_BASE_URL=https://render.example.invalid/
   COMFY_API_TOKEN=<gateway-onayli-uzun-rastgele-anahtar>
   COMFY_CHECKPOINT=sd_xl_base_1.0.safetensors
   COMFY_TIMEOUT_MS=90000
   COMFY_IMG2IMG=0 # Özel referans iş akışı için isteğe bağlı 1
   ```

5. Studio 2D sayfasını telefondan açıp ComfyUI / SDXL seç. Telefonda model
   indirmeye gerek yok; üretim makinesinin açık ve erişilebilir olması gerekir.

## İş akışı, maliyet, güvenlik ve test

- Güvenilir sunucunun stock SDXL düğüm grafiği: CheckpointLoaderSimple →
  CLIP + latent → KSampler → VAE → SaveImage. İstemci Comfy grafiğini, model
  dosyasını, URL'yi, iş kimliğini veya çıktı yolunu seçemez. [ComfyUI API](https://docs.comfy.org/development/comfyui-server/comms_routes)
  · [Resmî API örneği](https://github.com/comfyorg/comfyui/blob/master/script_examples/websockets_api_example.py).
- Varsayılan yol metinden PNG üretir. Yalnız özel, sahibinin denetimindeki
  sunucuda `COMFY_IMG2IMG=1` seçilirse referans akışı açılır: PNG/JPEG/WebP
  (en çok 2 MiB, 4096 piksel kenar ve 8.388.608 toplam piksel) →
  LoadImage → merkezden kırparak ImageScale → VAEEncode → SDXL
  (0,55 denoise). Bu akış karakter kimliğini sabitlemez, alfa/şeffaflık
  üretmez; girdi/istem ComfyUI diskinde veya iş geçmişinde kalabilir.
  Yalnız paylaşmaya yetkili olduğun görselleri kullan; operatör ayrı saklama
  politikası uygulamalı. Çıktı hâlâ PNG, WebP dönüştürmesini Studio yapabilir.
  Türkçe komut olduğu gibi gider; SDXL Türkçe anlama kalitesi garanti edilmez.
  Tek işte tek resim, 256–1536 boyutlar (64 katı) ve en fazla 1.572.864 piksel.
  Sağlayıcı işinde filigran kaldırılmaz. Negatif komut çıktı garantisi değildir.
- Modelin indirilmesi ile çalıştırma maliyeti farklıdır. Kendi GPU'su olan
  kullanıcıda çağrı başı servis bedeli yok; donanım, elektrik ve ağ maliyeti
  ayrıdır. Açık ve çalışan bir sunucu yoksa bu seçenek hazır sayılmaz.
- Sunucu-başına sırayı sınırlayın; istemcinin beklemeyi bırakması ComfyUI'nin
  sıraya aldığı işi otomatik silmez. Zaman aşımı veya bağlantı kesilmesinden sonra
  aynı isteği otomatik yeniden göndermeyin. Dosyalar ComfyUI çıkışında saklanır;
  yalnızca iş sahibi erişsin, ayrı güvenli imha/saklama süresi uygulayın.
- `node --test studio/2d/comfy.test.mjs`: Sözleşme ve güvenlik testleri.
  Bunlar gerçek GPU veya üretilmiş görsel testi değildir. Kendi güvenilir sunucu
  ve dosyanız hazır olursa, gerçek test için 1024×1024 bir özgün portre başlatıp
  çıkan PNG'yi açın; süreyi, çözünürlüğü, görsel kalitesini ve maliyeti kaydedin.
