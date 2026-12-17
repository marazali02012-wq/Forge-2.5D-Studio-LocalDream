# Arena Kart · Horde / Workers AI 512×768 kabul planı

Durum: 0 gerçek iş gönderildi. Ücretsiz kayıtlı Horde anahtarı ve kullanım planı doğrulanmış Workers AI erişimi yok. Ana Studio, 3D sistem ve diğer sağlayıcılar değiştirilmedi.

## Adaylar ve güvenlik

- AI Horde: öncelik model referansında lisansı Apache-2.0 görünen FLUX.1-schnell Compact; ayrıca etkin işçi, exact model kimliği ve üretim ayarları koşudan önce doğrulanır. [Orijinal model lisansı](https://huggingface.co/black-forest-labs/FLUX.1-schnell). [Horde REST](https://haidra-org.github.io/AI-Horde/how-to/extended_image_frontend/) için yetkili kayıtlı anahtar ve `shared:false` şart; anonim servis anahtarı kullanılmaz; gönüllü işçilere yalnız özgün genel istemler gönderilir. Boyut düşürme, ücretli alternatif ve otomatik yeniden deneme kapalı.
- Cloudflare: [FLUX.2 Klein 4B](https://developers.cloudflare.com/workers-ai/models/flux-2-klein-4b/) aday; [orijinal model Apache-2.0](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B). Kullanılacak uç noktanın boyut ve ücret hesabı ilk isteğin ön koşulu. [Workers Free](https://developers.cloudflare.com/workers-ai/platform/pricing/) seviyesi ve kalan günlük nöron canlı doğrulanmadan çağrı yok. Workers Paid ve ücretli model geri dönüşü hiçbir koşulda seçilmez. Model lisansı üçüncü taraf haklarının veya filigran durumunun garantisi değildir.
- Token/anahtar yalnız yetkili sunucu gizli değişkeni veya güvenli kimlik girişi; sohbet, GitHub, APK, tarayıcı depolama ve log yok. Ücretli sağlayıcıya otomatik geçiş yok. Hesap bilgilendirmesi dışında kayıt açılmadı.

## Beş sabit sahne

Her iki tarafta **512×768**, tek portre, ortak kadraj ve aynı İngilizce istem. Seed 83511–83515 yalnız model destekliyorsa sabitlenir; farklı model ve sampler'lar arasında aynı seed aynı resim demek değildir.

1. **Köz Büyücüsü:** One full-body ember mage, copper-trimmed red cloak, one amber crystal staff, warm forge light.
2. **Ayaz Muhafızı:** One full-body frost sentinel, steel-blue layered armor, one clearly visible ice-edged shield, soft winter light.
3. **Zehir Eczacısı:** One full-body poison alchemist, bronze half mask with eyes visible, olive leather coat, one clearly visible green glass flask.
4. **Kök Ustası:** One full-body root shaman, weathered bark armor, amber vine staff, warm forest light.
5. **Tunç Zanaatkârı:** One full-body bronze artificer, tool belt and brass shoulder plates, one glowing lantern, quiet workshop.

Ortak son ek: “Head to toe, both boots visible, clear face, readable silhouette, simple background, original fantasy card illustration, no lettering, no border.” Önce sağlayıcı başına bir iş; doğrulanmış ücretsiz kapasite yeterliyse kalan dördü sıralı.

## Ölçüm

Kayıt: sağlayıcı/model/sürüm, istem numarası, gönderim, ilk işlem, bitiş, dosya boyutu ve SHA-256, çıktı en-boy, görünür filigran, yüz/eller/ekipman/siluet ve 96×144 okunurluk. Başlama durumu API'de yoksa kuyruk ile işlem ayrı ölçülmedi diye yazılır. Beş iş bitmeden ortalama yok. Model hakkı ve uygulama koşulu doğrulanmadan, kalite kabulü geçmeden motor Studio'ya eklenmez.