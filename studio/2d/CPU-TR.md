# Kendi sunucunda Tiny-SD (CPU)

Bu isteğe bağlı bir **özel sunucu taslak motoru**. Telefon tarayıcıdan bağlanır; model telefona yüklenmez. CPU sunucusunun kurulması ve açık tutulması gerekir. Dış üretim API ücreti yoktur; donanım/elektrik/barındırma bedava denemez. Uzak/genel kurulum için erişim kontrolü gerekir.

- [Segmind Tiny-SD](https://huggingface.co/segmind/tiny-sd/tree/cad0bd7495fa6c4bcca01b19a723dc91627fe84f), sabit kaynak commit'i `cad0bd7495fa6c4bcca01b19a723dc91627fe84f`; CreativeML Open RAIL-M koşullarına tabidir. Uygulama ağırlıkları indirmez. Çalıştırıcı bir Diffusers dizini ve üç yerel safetensors ağırlığını gerektirir (`unet/diffusion_pytorch_model.safetensors`, `vae/diffusion_pytorch_model.safetensors`, `text_encoder/model.safetensors`). Sadece doğrulanan kaynaktan, ayrı kurulum ortamında hazırlanmış ağırlıkları kullanın; `.bin` çalışma zamanında açılmaz.
- Doğrulanan Python ortamı: CPU PyTorch 2.6.0, Diffusers 0.32.2, Transformers 4.49.0, Accelerate 1.3.0, NumPy 1.26.4, Pillow 13.0.0, safetensors 0.6.2. İlk kurulum bir işletmeci işidir. API isteği model indirmez veya kurmaz.

```sh
export FORGE2D_CPU_MODE=own-host-tiny-sd
export FORGE2D_CPU_PYTHON=/path/to/private/venv/bin/python
export FORGE2D_CPU_MODEL=/path/to/private/tiny-sd-safetensors
# Yalnız kendi çalışan kurulumunuzu doğruladıktan sonra:
export FORGE2D_CPU_VERIFIED=1
```

- Kenarlar 256–512 px, 8 px adım; yalnız metinden görsel, PNG. Tek üretim sırası; 105 s varsayılan, 120 s üst sınır. Varsayılan 6 CPU iş parçacığı, 12 adım. Desteklenen ortam değişkenleri: `FORGE2D_CPU_THREADS`, `FORGE2D_CPU_STEPS`, `FORGE2D_CPU_TIMEOUT_MS`.
- Seed, aynı kurulum ve ayarlarda karşılaştırılabilir tekrar içindir; karakter kimliğini/tutarlılığını garanti etmez. Referans, gerçek şeffaflık, sprite hücresi hizası ve küçük ikon okunurluğu bu motorla otomatik garanti edilmez.
- CPU motoru ücretsiz kotası dolan dış servisin kısıtını aşmaz: yalnız ayrı, yapılandırılıp doğrulanmış kendi işlem gücünüzde çalışır. Herkese açık / ücretsiz sınırsız servis değildir.

İlk 512×512 Türkçe örneklerde (12 adım) model 39–43 saniyede geçerli görsel üretti, ancak portre, şeffaf çerçeve ve silah brief'lerine uymadı. Bu motor görsel üretim yolunu doğrulayan bir taslak seçeneğidir, üretime hazır oyun varlığı olarak önerilmez.

**Model ve kalite sınırı.** Tiny-SD, SDXL veya FLUX değildir. Yayıncısı 512 karede, Realistic Vision V4.0 üzerinden ve İngilizce altyazılı LAION-Art alt kümesinde eğitildiğini bildirir. Yerel ağırlık başlıklarında UNet 323,38 M; CLIP 123,06 M; VAE 83,65 M tensör elemanı ölçüldü. CLIP sınırı 77 token (özel tokenlar dahil); Türkçe örnek çiftinde sadece son nokta kesildi, ama daha kısa örneklerde de semantik hata görüldü. Yerel varsayılan, 12 adım DPM++ multistep ve CFG 7,5. Model dosyasında safety checker yoktur; bu motor ortak/genel API olarak açılmamalı.

**Dil kontrolü.** Bir sabit-seed karşılaştırmada Türkçe nehir muhafızı isteği ilgisiz genç portresi üretti; doğrudan İngilizce çevirisi yaşlı, turkuaz pelerinli muhafızı yakaladı ama nehir/kalkan anlatımı eksik kaldı. Her iki üretimde geometri, ağırlık revizyonu, adım, CFG, seed ve negatif istem aynıydı; dosya biçimi kaynağı `.bin` ve güvenli eşdeğer safetensors olarak farklıydı. Türkçe metni kullanıcıya gösterilen İngilizce model isteminden ayrı tutmak, bu eski model için test edilmeye değer; tek bölümlük örnek bütün türler veya bütün Türkçe istemler için garanti değildir.
