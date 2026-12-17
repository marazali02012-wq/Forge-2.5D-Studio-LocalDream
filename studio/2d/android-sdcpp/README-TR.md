# Forge Studio: Android ARM64 çevrimdışı CPU denemesi

Bu ayrı kaynak dizini ana Studio, 3D, oyunlar, Pollinations ve Local Dream'i değiştirmez. İzinli bir modelle görüntü üretmek için yerel stable-diffusion.cpp JNI katmanına bağlanır. APK internet/depoya genel erişim izni istemez, sunucu açmaz, model veya ağırlık taşımaz. Android dosya seçicisinden modellenmiş tek dosyalı SD 1.5 GGUF alınır; en çok 2200 MiB uygulama alanına kopyalanır. Alternatif olarak yalnız 1.060.307.606 bayt ve SHA-256 `92e00b860c409f8cfc521a94f779009c6ebd28bf07670bf50e747682ab7b3b72` olan Tiny-SD safetensors kabul edilir. Tiny-SD deneysel taslak motorudur. Güvenilir kaynaktan ve doğrulanmış SHA-256 ile model edin. GGUF başlığı tür kontrolüdür, model lisansı veya güvenlik onayı değildir.

## Model ve telefon

Önce 384×384, sonra 512×512; 512×768 daha ağır. Tohum 83511 varsayılan, değiştirilebilir; Euler 12 adım, CPU. Kamera, model indirme, Vulkan ve üretim sunucusu yok. Model ağırlıkları ve üçüncü taraf model lisansları bu kaynaktan ayrı. Uygulama içi gerçek üretimden önce CPU/Bellek ve süre, ayrıca yüz/arka plan/kontrast kontrolü yap. Modeli değiştirmek için yeniden seç; cihazda önceki model + yeni kopya için yer gerekir. APK kaldırıldığında özel alandaki model de silinir. PNG yalnız dosya seçicisiyle dışa aktarılır.

## Derleme

Kaynak: [stable-diffusion.cpp MIT, 9496c7b](https://github.com/leejet/stable-diffusion.cpp/tree/9496c7b72441f32fc82c5628110cc4a408000b3e); ggml alt modülü `5db9ef67837ac4595b7d1470ef8070bf6c69b0f3`. Geçerli yükleme ve GPU seçimi C55 testi olmadan garanti edilmez.

- JDK 21, Android SDK 36 ve Build Tools 36.0.0, Android NDK r28c, CMake 3.22.1+, Ninja, Python 3.
- Pinned checkout (ağırlık indirmez):
  ```sh
  mkdir -p vendor
  git clone https://github.com/leejet/stable-diffusion.cpp vendor/stable-diffusion.cpp
  git -C vendor/stable-diffusion.cpp checkout 9496c7b72441f32fc82c5628110cc4a408000b3e
  git -C vendor/stable-diffusion.cpp submodule update --init --recursive
  ```
- `JAVA_HOME`, `ANDROID_SDK_ROOT`, `ANDROID_NDK_HOME`, `OUTPUT_DIR` ve **yeni, atılabilir** `LOCAL_DEBUG_KEYSTORE` yollarıyla `./build-qa.sh`. Ayrıca `FORGE_NOTICES_DIR` için CMake kaynak bağımlılıklarının ve Android NDK dağıtım bildirimlerinin tam, gözden geçirilmiş kopyalarını kullan. APK üretim/Play anahtarı kullanılmaz. CMake ile ayrı doğrulanmış JNI derlemesi varsa `FORGE_PREBUILT_JNI` yalnız aynı pinned derlemenin APK'ya alınmasını sağlar.
- Paketleme gerçek `arm64-v8a` JNI ELF, çağrı sembolü ve imza olmadan tamamlanmaz. Bu teknik kontrol telefonda üretim kanıtı değildir. Test sonucu yalnız hazır gerçek cihazla doldurulur.

### Derleme doğrulaması ve RAM

NDK'nın C++ derleyicisi, büyük model sözlüğünün onaltılık dizilerini ayrıştırırken derleme belleğini tüketebilir. `pack_vocab.py` aynı sabit baytları ve sembolleri deterministik olarak üretip assembler üzerinden yükler; sözlük/model davranışını değiştirmez. Bayt doğrulaması ayrı kaynak testiyle yapılır. Bu, telefonun çıkarım RAM kullanımını düşürdüğü anlamına gelmez.

Java giriş/seed/GGUF sınırı testi `tests/CpuPolicyTest.java` ve Android Activity API 36 derlemesi fiziksel telefon testi değildir. Paketleme, her iki paylaşımlı kütüphanenin ELF LOAD hizalamasını en az 16 KiB ve ZIP içindeki yerleşimi ayrı ayrı doğrular. Çıktı PNG'ye komut, dosya yolu veya CLI parametre açıklaması eklenmez.

### Tiny-SD dosyasının kökeni

[Segmind Tiny-SD, sabit model revizyonu](https://huggingface.co/segmind/tiny-sd/tree/cad0bd7495fa6c4bcca01b19a723dc91627fe84f). APK raw Diffusers klasörü, PyTorch `.bin` ya da rastgele bir safetensors dosyasını kabul etmez. Yukarıdaki safetensors SHA değeri, doğrulanan kaynak dosyalarının PyTorch 2.6.0 ile `weights_only=True` CPU okuması, safetensors 0.6.2 ve sabit Diffusers dönüştürme betiği `049dda7d42a748d487f708f9595e196b49d39840` kullanılarak tek dosyalı yarım hassasiyet dönüşümünden geldi. Aynı model adı tek başına yeterli değil; dönüştürme sırası/farklı sürüm karma değerini değiştirebilir. Bu kaynak paket bu ağırlığı sağlamaz. Kullanılabilir bir dosya zaten yoksa telefonda en basit alternatif, boyut sınırına uyan güvenilir tek dosyalı SD 1.5 GGUF'u edinip doğrudan içe aktarmaktır; onun da uyumluluğu ayrıca denenir.

Başka bir laboratuvar ortamındaki Linux x86 Tiny-SD testinde 512×512 gerçek çıktı alınırken 512×768, VAE çözme sırasında PNG oluşturamadan sona erdi; nedeni kesin olarak doğrulanmadı. Android denemesinde bu boyut için parçalı VAE çözme açıldı, ancak cihazda ölçülmedi. Bu APK'nın Android ve 512×768 kabulü değildir. Telefonda önce 384×384 ile başla.
