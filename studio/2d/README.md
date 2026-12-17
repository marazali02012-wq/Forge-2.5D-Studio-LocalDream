# Forge Studio · 2D üretim denemesi

2D arayüzü ayrı ve bağımsız bir Node süreci olarak çalışır. Mevcut 3D editörünün,
animasyonun ve var olan hizmetlerin kaynakları/deploy'u değişmez. Android
tarayıcıdan açılması için ayrı sürecin yetkili bir HTTPS adresinde çalıştırılması
gerekir; telefon kendi başına SDXL veya FLUX çalıştırmaz.

## Ücretsiz gerçek üretim (Pollinations Classic)

```sh
cd studio/2d
POLLINATIONS_MODE=classic-free node server.mjs
# aynı bilgisayarda http://127.0.0.1:8765 aç
```

- Kapalı varsayılan: `POLLINATIONS_MODE` açıkça `classic-free` seçilmezse
  sağlayıcıya istek yapılmaz. Kredi, API anahtarı, kart veya ücretli API yolu yoktur.
- [Resmî API belgesi](https://gen.pollinations.ai/llms.txt): Sana, tek IP başına
  **45 saniyede 1 görsel**, oran korunacak şekilde en çok **768×768** alana sığar.
  Uygulama aynı süreç için 46 saniye ve tek aktif iş uygular. Teorik üst sınır
  yaklaşık 78/saat; kota, bekleme, servis kesintisi ve ortak çıkış IP'si nedeniyle
  garanti değildir. Toplu üretim sırayla ilerler, 429/başarısızlıkta durur.
- Sınır aşmak için IP, hesap veya anahtar değiştirilmez. Doğrulanmış, uygun ücretsiz alternatif varsa kullanıcı
  izin verirse ve yalnız yerel kota kapısı ilk isteği hiç başlatmadıysa bir kez geçilir. Belirsiz istek tekrar edilmez; ücretli motora geçilmez.
- Classic'te referans ve tohum yoktur. Bazı çıktılarda sağlayıcı filigranı vardır;
  PNG/WebP kaydetme bunu korur. Bu motorun arka plan ayıklaması kapalıdır.
- [Pollinations yardım](https://enter.pollinations.ai/help): şartlar kullanılan
  modele göre değişebilir; ücretsiz olmak ticari kullanım izni değildir. Orijinal
  istemin görsel üstverisine girebileceğini ve bir çıktının bir süre bağlantıyla
  erişilebilir olabileceğini varsay. Özel oyuncu verisi veya gizli referans yollama.
  Canlı örnekleri üretim testi say; filigranlı sonuçları yayımlanacak oyuna alma.
- Fantastik kart, çerçeve, efekt ve sprite sheet seçenekleri tasarım istemleridir.
  Motor tam yazı, kusursuz dizilim, sabit karakter kimliği, temiz alfa veya
  animasyona hazır kareler garanti etmez. Panelin kenar rengi arka plan ayırma
  işlemi AI matting değildir. Görsel denetim gerekir.

## ComfyUI ve model seçimi

[Yetkili ComfyUI sunucusunu bağlama](COMFY-TR.md). Bu, sahibi olduğun veya kullanmaya
yetkili olduğun sunucu için ayrı yoldur. Bağdaştırıcı sözleşme testleri gerçek GPU
üretimi sayılmaz.

| Model | Lisans / pratik fark |
| --- | --- |
| [SDXL 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) | CreativeML Open RAIL++-M kullanım kısıtları; olgun ComfyUI iş akışları ve erişilebilir referans araçları. Bu dalın Comfy iş akışı SDXL içindir. |
| [FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | Apache-2.0 model kartı; 12 milyar parametre, tipik 1–4 adım. Birinci taraf ağırlık dosyalarına erişim için Hugging Face hesabı/onay gerekebilir; CPU ve RAM maliyeti sıfır değildir. Bu dalda etkin değil. |
| [FLUX.1-dev](https://huggingface.co/black-forest-labs/FLUX.1-dev) | Model ağırlıkları ticari olmayan kullanım lisansıyla sunulur; çıktı koşulları ağırlık/servis lisansından ayrı. Ticari sunucu varsayılanı yapılmadı. |
| [Sana](https://github.com/NVlabs/Sana) | Bu dalda yalnız Pollinations Classic tarafından sağlanan motor. Yazılım lisansı, barındırılan modelin ticari kullanım ve görünür filigran koşullarının yerine geçmez. |

Kaggle GPU kotası sabit değildir. [Kaggle ekibinin ücretsiz çalıştırma sınırları](https://www.kaggle.com/discussions/product-feedback/766456)
görsel üretim servisini ve genel servis barındırmayı uygun görmüyor. Kaggle
notebook'u dışarıya açan köprü, tünel veya otomatik arka uç kurulmadı.
FLUX/SDXL ile canlı kalite karşılaştırması yapılmadı; tablo model belgeleridir.

## Telefon erişimi, güvenlik, veri

Yayımdan önce **tek süreçli** kendi HTTPS arka ucuna kurulması gerekir.
Dış erişimde `FORGE2D_HOST=0.0.0.0`, `FORGE2D_PUBLIC_ORIGIN=https://<2d-adresin>`
ve en az 20 karakterlik rastgele `FORGE2D_PASSWORD` zorunlu. Kullanıcı adı
`forge`; parola yalnız sunucu ortamına girilir. TLS'yi ters vekil sağlar ve
doğru Host başlığını korur. Tarayıcı koduna anahtar koyma. Ücretsiz kesintisiz
sunucu veya GPU taahhüt edilmez; ücretli plan otomatik açılmaz.

Panel Türkçe istemi olduğu gibi gönderir. İndirilen PNG/WebP ve kullanıcının
açıkça kaydettiği yerel galeri telefon tarayıcısında kalır. Tarayıcı verisi
silinirse galeri silinir, bu nedenle önemli işleri ayrıca indir. Veriler git'e,
model anahtarı istemciye gitmez. Üretimi durdurmak, uzak işlemi geri alındı
saydırmaz; özellikle bir Comfy işi sıraya zaten girdiyse düğmeye tekrar basma.

## Test

```sh
node --test pollinations.test.mjs comfy.test.mjs
# Diğer güvenlik/arayüz testleri tests/ altında; test fikstürü gerçek üretim değildir.
```

Gerçek görüntü kanıtı, kaynak koddan ve sahte test fikstüründen ayrıdır.

Ayrıntı: [ücretsiz motor denetimi](UCRETSIZ-MOTORLAR.md) ve [model notları](MODELLER-TR.md).
Kişisel Colab için isteğe bağlı defter: [ArenaStudio_SDXL_Kisisel.ipynb](colab/ArenaStudio_SDXL_Kisisel.ipynb).
Colab defteri Studio'ya bir sunucu eklemez. Gerçek GPU oturumu ayrıca gereklidir.

Tarayıcı testleri için Playwright Chromium kurulduktan sonra:
`node ui-tests/mobile.cjs` ve `node tests/assets.cjs`. Var olan Chromium
yolu gerekiyorsa `FORGE_CHROMIUM` ortam değişkenini kullan.

Tiny-SD, doğrulanmış kendi CPU sunucunda isteğe bağlı taslak motorudur:
[CPU kurulumu](CPU-TR.md) · [karşılaştırmalı kalite ölçümü](KALITE-TR.md).
Türkçe kaynak düzenlenebilir İngilizceyle karşılaştırılır; otomatik çeviri
servisine istem gönderilmez.

Telefon için kalıcı erişim seçenekleri ve test şartı: [BARINDIRMA-TR.md](BARINDIRMA-TR.md).
