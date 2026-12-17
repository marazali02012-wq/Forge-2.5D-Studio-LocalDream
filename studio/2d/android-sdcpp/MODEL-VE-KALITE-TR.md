# Arena Kart 2D · model ve kalite kabulü

Yalnız portre üretimi. Ana Studio entegrasyonu, ticari dağıtım ve fiziksel C55 doğrulaması ayrı kapılardır.
 
| Aday | Dosya ve lisans | Kanıt |
| --- | --- | --- |
| stable-diffusion.cpp / ggml | MIT; bildirimleri korunur | Motor sabit kaynak sürümü; Android CPU hedefi ayrı |
| Segmind Tiny-SD FP16 | Açık kaynak model revizyonu, CreativeML Open RAIL-M; dönüştürülmüş tek dosya 1.060.307.606 bayt | Linux x86_64 üzerinde aynı motorla gerçek 512×512 PNG |
| SD 1.5 FP32 temel ayna | Open RAIL-M; EMA-only safetensors yaklaşık 4,27 GB | SHA yayıncı aynasında kayıtlı; bu çalışmada çalıştırılmadı |
| İkinci taraf SD 1.5 Q8_0 GGUF | Open RAIL-M; yaklaşık 1,76 GB, üçüncü taraf dönüşüm | İndirme tamamlanmadı; telefon uyumu, bellek ve kalite ölçülmedi |
 
Kuantizasyon dosyayı küçültebilir; hız, RAM veya üretim kalitesi bu tablodan çıkarılamaz.
Open RAIL-M sahiplik/çıktı lisansı veya sınırsız kullanım garantisi değil. Motor, model ve
görsel haklarını ayrı kontrol et; Studio'ya Local Dream kodu/ikilisi eklenmez. Model ilk
seferde resmî/güvenilir kaynaktan edinilir; ardından tamamen yerel çalışmada sunucu kotası
yok, ama telefon belleği, ısınma ve süre sınırları var.
 
Kaynaklar: [motor](https://github.com/leejet/stable-diffusion.cpp/tree/9496c7b72441f32fc82c5628110cc4a408000b3e),
[Tiny-SD](https://huggingface.co/segmind/tiny-sd/tree/cad0bd7495fa6c4bcca01b19a723dc91627fe84f),
[SD 1.5](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5),
[GGUF](https://huggingface.co/second-state/stable-diffusion-v1-5-GGUF),
[Realme C55](https://www.realme.com/global/realme-c55/specs).
 
## Ölçüm ve kabul
 
- Fiziksel Realme C55, önce 384×384; sorun yoksa 512×512 ve 512×768. Modeli bir kez
  içe al, uygulamayı tamamen kapat, uçak modunda yeniden açıp üret, dosyayı yeniden aç.
  Soğuk süreyi ve toplam/tepe uygulama belleğini erişilebildiği ölçüde kaydet;
  ölçülmeyen değer boş kalır. Isınma, kapanma ve doğrulanmış cihaz bilgisi ayrı yazılır.
- Sabit seed 83511 ve eşdeğer TR/EN tarif, aynı model, boyut, sampler ve adım sayısı.
  Android'de serbest otomatik çeviri hazır değil; İngilizce örnek düzenlenebilir.
- 512×768 dosya ve 96×144 görünümde aydınlık yüz, ayırt edilen ekipman, temiz dış hat,
  sakin fon ve düzgün anatomi. Görünür filigran aranır. Anlaşılmaz ekipman reddedilir.
- C55'in Mali-G52 GPU'su test edilmedi; Vulkan ayrı aday. Seçilen ggml başlatıcısı Vulkan 1.2
  ve 16 bit depolama desteği arar. Android sürümü ve GPU adı yeterli kanıt değildir.
 
## İlk gerçek masaüstü kanıtı
 
Linux x86_64 CPU, Tiny-SD FP16, 6 iş parçacığı, 512×512, seed 83511, 16 DPM++2M adım:
128,042 sn soğuk başlangıç dahil, tepe işlem RSS 1906,5 MiB. Yüz ve turkuaz pelerin
görülüyor, kalkan belirsiz, nehir yok. Tam Arena Kart kabulü değil. Android APK ayarları ve
donanımı bu ölçümle aynı değil. 0 TL üretim sağlayıcısı ücreti.

**512×768 gerçek çıktı:** Aynı Linux x86_64 CPU ve Tiny-SD, seed 83511, 8 DPM++2M adım,
VAE döşemeli: 193,964 sn ve 1150,7 MiB tepe RSS. Döşemesiz koşu VAE aşamasından sonuca
ulaşmadı; neden kesin değil. Görünür filigran yok. Dikey örnekte yüz/el bozulması ve belirsiz
kalkan var; Arena Kart varlığı olarak reddedildi. Adım sayısı ve çözme yöntemi farklı olduğu
için yukarıdaki sayılar hız/RAM A/B karşılaştırması değildir.

## ARM64 APK statik doğrulama

com.forgestudio.sdcpp, 0.1-cpu-test, versionCode 1, min Android API 26, hedef API 35.
APK: 51.569.761 B, SHA-256
`38265b9fb9bf184b0c3e2d49381b4b861520542d451526a6ac2dcdd7f5333a3d`.
QA sertifikası SHA-256
`e2ebd651b9edaf8d8ba37fc95f710bdc4ae223fb8b76f54acf067d54a8ecee5f`.
İmza v2/v3, ZIP/ELF 16 KiB hizası, gerçek JNI sembolü, yalnız arm64-v8a, sıfır
manifest izni ve pakette ağırlık olmaması doğrulandı. Uygulama telefon ölçümünde süre ve
süreç açıldığından beri tepe RSS değerini gösterir. Android'de gerçek üretim ve ısı testi
yapılmadı. Vulkan derlenmedi. Telefon testi ve görsel eşiği geçmeden ana Studio'ya alınmaz.

Android 2D QA paketi FFmpeg alt süreci başlatmaz; video yolu kapalıdır. Upstream sözlük
başlıklarının sekizi C++ derleme belleğini azaltmak için aynı baytlarla assembler üzerinden
eklenir; bağımsız akışla 8/8 SHA doğrulandı. Bu, telefondaki model belleğinin ölçümü değildir.
