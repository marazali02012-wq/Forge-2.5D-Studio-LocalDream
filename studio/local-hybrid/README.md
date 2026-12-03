# Forge H01 — bağımsız TripoSR CPU paketi
Linux x86_64, Python 3.11+ ve libseccomp.so.2; test edilen temiz kurulum Python 3.12.16. Çalıştırma için Kaggle, Cloudflare, API anahtarı veya GPU gerekmez. Kaynak motor ve model sürümleri sabit, dört ağırlık/konfigürasyon dosyası SHA-256 ile doğrulanır. GLB statik ve köşe renklidir; rig/animasyon üretilmez.

## Kurulum
Ubuntu/Debian'da önkoşullar: Python ve venv, git (yalnız pakette TripoSR kaynak arşivi yoksa), libseccomp2 ve libgomp1. Paket klasöründe:

```bash
python3 runtime.py install --runtime ./forge-runtime --download-assets
python3 forge-runtime/runtime.py run \
  --runtime ./forge-runtime --image ./resim.jpg --output ./sonuc
```

İlk kurulum sabit TripoSR, DINO konfigürasyonu ve U²-Netp varlıklarını açık kaynak konumlarından indirir. Python CPU paketleri PyTorch CPU dizini ve PyPI'den kurulur. Bu model indirme yolunu çevrimdışı üretimle karıştırma. İlk kurulumda yaklaşık 1,7 GB ağırlık ve Python paketleri için ayrıca disk gerekir. Büyük ağırlık ve wheel dosyaları bu ZIP'e konmadı.

Ağırlık dosyaları zaten elindeyse bir klasöre `model.ckpt`, `config.yaml`, `u2netp.onnx`, `dino-config.json` adlarıyla koy. Yukarıdaki ilk komutta `--download-assets` yerine `--assets ./varliklar` kullan; Python paketleri yine indirilir. Gerekli bağımlılıkları zaten kurulmuş bir CPU Python ortamı varsa isteğe bağlı `--reuse-python /path/to/python` ekle. Bu ikili yöntem kurulum sırasında yeni internet kullanımını önler. Runtime dizini yeni olmalı; var olan kurulumun üstüne yazılmaz.

Çıktılar `sonuc/generated.glb`, `sonuc/input.png` ve `sonuc/report.json`. Sadece yerel PNG/JPEG/WebP girilir, 20 MB / 20 MP sınırı vardır. Çıktı klasörü boş/yeni olmalı. Varsayılan 128 ve dört CPU thread. Her işte sabit ağırlıklar yeniden doğrulanır; CPU worker, IPv4/IPv6 paket soketlerini çekirdekte engeller ve önce gerçek soket karşı testi yapar. Çalışan pipeline'a veya canlı dağıtıma bağlanmaz.

```bash
python3 test_contract.py
```

Linux'ta CPU-only Torch gereklidir. Windows/macOS, fiziksel Android, CUDA, kullanıcı cihazı üzerinden uzaktan iş, çok kullanıcılı kapasite ve H02–H10 bu paketle doğrulanmış değildir.

Upstream: [VAST-AI-Research/TripoSR](https://github.com/VAST-AI-Research/TripoSR/tree/107cefdc244c39106fa830359024f6a2f1c78871). Dağıtım ZIP’indeki `triposr-source.tar` upstream MIT lisansını içerir. CPU motor algoritması Forge aktif daldaki `studio/cloud-ai/cpu_probe.py` ile aynıdır, çalışma yeri ve üretim giriş noktası bu pakete aittir.

## Tarayıcıdan yerel kuyruk (isteğe bağlı)

Tekli tarayıcı komutu değişmedi. Aynı Linux bilgisayarda ayrı tarayıcı profillerinin
işlerini sıraya almak için kurulumdan sonra:

```bash
python3 pkg/local_link.py --runtime ./forge-runtime --queue-directory ./forge-local-queue
```

Tarayıcıda `http://127.0.0.1:8765/` adresini aç. İşler tek üretim işçisinde sırayla çalışır.
Aynı tarayıcı profilinin sekmeleri aynı oturumu paylaşır; ayrı profiller farklı oturumdur.
Aynı tarayıcı profili, adres/port ve kuyruk diziniyle **Yerel işlerim** üzerinden
sayfa/sekme kapansa veya servis yeniden başlasa da işine dön. Tamamlanan işler yaklaşık
24 saat saklanır. Çerez temizlenirse önceki oturum açılamaz; eski sürümde açılmış işler
yeni oturuma taşınmaz. Ctrl+C veya SIGTERM sonrasında o anda çalışan tek üretim
tamamlanabilir; sırada kalanlar yeniden başlatmada ele alınır. Ani süreç/elektrik
kesintisinde yarım inferansın kaldığı adımdan devam etmesi bu özelliğe dahil değildir.
`session.key` özel kuyruk dizininde kalmalı; paylaşma, dışa aktarma veya ZIP'e ekleme.
Kuyruk dizini Linux dosya izinleriyle de özel tutulmalıdır. Bu seçenek internetten,
ağdaki başka cihazlardan veya telefondan bağlantı sağlamaz.

Servis aniden kapanırsa bitmiş GLB'ler ve henüz başlamamış işler korunur.
Yarım iş ikinci kez otomatik başlatılmaz. Önceki üretim süreci hâlâ çalışıyorsa
kuyruk tek işçi kilidini bekler; o süreç bitince yarım iş "Üretilemedi" görünür
ve sıra devam eder. Eski sürümden güncellerken önce yerel servisi normal kapat.
Bu davranış gerçek elektrik/disk kesintisi garantisi değildir.

## CPU RAM ölçümü

`benchmark_queue.py` Linux'ta gerçek model işçisi dahil bellek ölçer.
Doğrulanmış iki fotoğraf denemesinde süreç ağacı yaklaşık 3,94 GiB PSS
ve 3,95 GiB RSS gördü. Bu bir cihazın toplam RAM gereksinimi değildir.
Detaylar ve tekrar komutu: ZIP içindeki `evidence/cpu-memory/README.md`.

## İsteğe bağlı düşük RAM (CPU)

Linux'ta yalnız CPU için `FORGE_CPU_LOW_MEMORY=1` ile başlatılabilir.
Stok ayar varsayılan ve CUDA yolu aynı kalır. Aynı iki fotoğraf ve aynı
dört iş parçacığında örneklenen süreç ağacı tepe PSS'i 4,02 GiB'den
3,00 GiB'ye düştü; çizim dosyaları bayt düzeyinde aynı. 4 GB
toplam RAM'li cihaz veya fiziksel CUDA doğrulanmadı.

```bash
FORGE_CPU_LOW_MEMORY=1 python3 pkg/local_link.py --runtime ./forge-runtime \
  --queue-directory ./forge-local-queue
```

## Tek komutla Linux açılışı

Kurulu bir çalışma ortamı varsa `python3 pkg/launch.py` dört varlığı ve
CPU Python'u doğrular, ardından 127.0.0.1 adresinde yerel arayüzü başlatır.
İlk kurulum için `--assets ./varliklar --reuse-python /path/to/cpu/python`
veya açıkça internetli `--download-assets` kullanılabilir.
`--check-only` servis açmadan kontrol eder; `--queue-directory ./forge-local-queue`
ve `--low-memory` isteğe bağlıdır. Var olan çalışma dizininin üzerine yazmaz.

## Yeni CPython 3.11 ortamına çevrimdışı kurulum

Linux x86_64 üzerinde Python 3.11 ve sistem kitaplıkları hazırsa, ayrı
yerel wheel klasörüyle önceki Python kütüphanelerine gerek kalmaz.
Dört yerel model varlığı yine gerekir. Bu mod paketleri internetten aramaz
ve 54 sürümün her birini SHA-256 ile doğrular.

```bash
python3.11 pkg/launch.py --runtime ./forge-runtime --assets ./varliklar \
  --wheelhouse ./wheelhouse --check-only
python3.11 pkg/launch.py --runtime ./forge-runtime
```

## Dört model dosyasını hazırla

İlk kez resmî kaynaklardan yaklaşık 1,68 GB model dosyasını hazırla:

```bash
python3 pkg/prepare_assets.py --destination ./varliklar --download
```

Daha önce alınmış aynı sürümü ağsız kopyalamak için `--from-directory`,
yalnız SHA ve boyut denetimi için `--verify-only` kullan. Yarım veya bozuk
dosya asıl ada konmaz, mevcut dosya ezilmez. Ağırlıklar ZIP'e dahil değildir.

## İsteğe bağlı NVIDIA ile yerel arayüz

NVIDIA sürücüsü olan Linux bilgisayarda, doğrulanmış CPU kurulumuna
dokunmadan ayrı bir CUDA destekli PyTorch Python ortamı bağlanabilir:

```bash
python3 pkg/launch.py --runtime ./forge-runtime --gpu-python /tam/yol/gpu/bin/python --check-only
python3 pkg/launch.py --runtime ./forge-runtime --gpu-python /tam/yol/gpu/bin/python
```

İkinci komut yerel tarayıcı akışını açar; kuyruk kipi de aynı ayarı alır.
NVIDIA otomatik seçimde kullanılır, GPU yoksa iş CPU'da yürür. Çalışan
bir GPU olmasa bile uyumlu CUDA Python bağlantısı korunur; yönetici her
işte aygıtı yeniden yoklar. Yanlış paket sürümü veya CPU-only PyTorch
GPU seçeneğini devre dışı bırakır, CPU hizmetini kapatmaz. Parametre
verilmezse önceki CPU davranışı ve kontrol çıktısı aynıdır. Başlatıcı
donanım, sürücü ya da ücretli hizmet kurmaz.

## CUDA doğrulama aracı

Kurulu bir CUDA Python ortamında `pkg/gpu_acceptance.py`, zorunlu gerçek
CUDA GLB ve ayrı yazılım-gizleme sonrası CPU GLB kontrolü yapar.
CUDA yoksa hata koduyla durur; GPU başarısı yazmaz. Ayrı CUDA Python'da
TripoSR ViT ağırlıklarıyla doğrulanmış paketler (Transformers 4.46.3,
Tokenizers 0.20.3, Hugging Face Hub 0.26.5) üretimden önce denetlenir.
Sürüm eksikse veya farklıysa hangi sürümün gerektiğini bildirir, çıktı
klasörü açmaz. Paket kurmaz ve CPU çalışma ortamını değiştirmez.
Fiziksel kesinti ve
Khronos/görsel denetim ayrı tutulur. Komut ve kapsam:
`evidence/gpu-acceptance/README.md`.

### İsteğe bağlı takılan CUDA işçisi sınırı

Linux'ta otomatik CUDA/CPU seçiminde GPU işçisi uzun süre yanıt vermiyorsa
yalnız GPU işçisi için ayrıca bir süre sınırı seçebilirsin:

```bash
FORGE_CUDA_TIMEOUT_SECONDS=180 python3 pkg/launch.py --runtime ./forge-runtime --gpu-python /tam/yol/gpu/bin/python --queue-directory ./forge-queue
```

Varsayılan kapalıdır (0); 1–300 saniye kabul edilir. Bu süre GPU
işçisinin çalıştırılmasından itibaren model yüklemeyi ve çıkarımı
kapsar. Süre dolarsa Linux alt süreci durdurulup beklendikten sonra yarım
sonuç silinir ve otomatik mod CPU'da bir kez dener. Zorunlu CUDA modu
CPU'ya dönmez. CPU işçisine bu süre uygulanmaz; mevcut tarayıcı/kuyruk
toplam iş sınırı aynen geçerlidir. Eski çalışma ortamında yeni
`runtime.py` ve `manager.py` bulunmaz; yeni bir dizine kurmak gerekir.
