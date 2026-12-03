# H08: ücretsiz NVIDIA seçenekleri ve taşınabilir tarayıcı kabulü

**Sürekli ve ücretsiz GPU doğrulanmadı.** Çalışan bağımsız CPU yolu
varsayılan kalır. Hiçbir yeni hesap, faturalama veya sağlayıcı bağlantısı
açılmadı; fotoğraf, anahtar veya depo kimlik bilgisi gönderilmedi.

| Seçenek | Resmî dayanak ve karar |
|---|---|
| Lightning AI Studio | [Faturalama](https://lightning.ai/docs/platform/overview/faq/billing): uygun hesaplara promosyon kredisi, GPU krediden harcanır. [Ücretsiz plan](https://lightning.ai/pricing): CPU Studio mevcut. Yetkili, özel ve kredili ortam bulunursa kısa GPU denemesi için ilk alternatif; hesap/kota ve Forge üretimi burada doğrulanmadı. |
| Kaggle | [Notebook belgeleri](https://www.kaggle.com/docs/notebooks). Önceki özel Tesla T4 testi Forge için kanıt, sürekli hizmet değil. |
| Hugging Face ZeroGPU | [ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu): Gradio ve dinamik GPU çağrısı, kota. Mevcut ayrı süreçli Forge başlatıcısının doğrudan alternatifi değil; uyarlama ve gerçek test gerektirir. |
| Modal | [GPU gereksinimi](https://modal.com/docs/guide/gpu): geçerli ödeme yöntemi gerekiyor. Ücretsiz kredi reklamı kart gereğini kaldırmıyor; kurulmadı. |
| Oracle Always Free | [Ücretsiz kaynaklar](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm): NVIDIA GPU sunmuyor. CPU seçenekleri NVIDIA testini çözmez. |

## Sağlayıcıdan bağımsız GPU kabulü

Bir Linux x86-64 çalışma ortamında hazır Forge runtime, ayrı CUDA Python,
Chromium, Playwright ve Khronos glTF validator gerekir. Test hesabı
oluşturmaz, ağ portu yayımlamaz, servis yalnız 127.0.0.1'e bağlanır.

```bash
node browser_backend_acceptance.cjs cuda /yol/chromium ./forge-runtime /yol/gpu/bin/python ./ornek.png ./yeni-sonuc
```

CUDA modunda aygıt ön kontrolü geçmeden çıktı dizini açılmaz; gerçek
tarayıcı yükleme ve indirmesi, kuyruk durumu, bayt/SHA eşitliği, aygıt
adı ve Khronos doğrulanır. CPU'ya dönmüş çıktı CUDA kabulü sayılmaz.
CPU regresyonu için `cpu` modu ayrı çalışır; görünürlüğü kapatmak fiziksel
kesinti değildir. Araç canlı sisteme veya üretim motoruna dokunmaz.

## Bu turdaki test

- Gerçekte NVIDIA aygıtı olmayan Linux ortamında CUDA kipi kod 1 ile
  durdu ve çıktı klasörü açmadı.
- CPU kipinde gerçek Chromium kuyruktan gerçek GLB indirdi: 35,458 sn,
  513.496 bayt, Khronos 0/0; dış HTTP isteği yok. GLB, önceki beş açı
  görsel denetimi yapılan referansla bayt eşit; tarayıcı ekranı incelendi.
- Yeni test aracının pozitif CUDA çalıştırması daha yapılmadı.
  [Önceki doğrudan gerçek T4 tarayıcı kanıtı](../remote-browser-t4/README.md)
  ayrıdır. Fiziksel kesinti açık. F02 veya canlı servis başlatılmadı.
