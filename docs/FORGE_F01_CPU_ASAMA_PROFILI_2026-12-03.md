# Forge F01 — CPU süre profili ve aynı süreçte model önbelleği

Deneme dalı: `forge-f01-delivery-latency-lab`. Canlı Worker, Astra'nın dalları ve üretim davranışı değiştirilmedi. F01 açık, F02 bekliyor.

## Canlı baz ölçümü: iç içe saatler

Kaynak: [gerçek kullanıcı girdisinin üretim ve indirme çalışması](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/47040706557), job 144028029859 ve Worker'ın sabitlediği [CPU kaynak sürümü](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/tree/91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd/studio/cloud-ai).

- İstek kabulünden hazır durumunun gözlenmesine **236,490 sn**. Boş CPU yuvası için kabulden önce ayrıca beklenmiş; bu süre 236,490 sn içinde değil. İndirme de bu sayının dışında.
- Kernel başlangıcına kadar **35,820 sn** (özel veri aktarımı/sağlayıcı sırası birlikte); başlangıçtan ilk yerel isteğe **31,435 sn** (hazırlık ve servis ayağa kalkması).
- Geometri **alt sürecinin tamamı 105,130 sn**. İçinde model yükleme **20,892 sn** ve ağın ileri geçişi + izoyüzey çıkarımı **30,831 sn** zaten var. Geriye kalan **53,407 sn** tek bir adıma yazılamaz: alt süreç/import, görsel hazırlama/maske, geometri son işlemleri, dosya yazma ve denetim burada henüz ayrı ölçülmemişti.
- İskelet **13,110 sn**, çıktı doğrulama **0,338 sn**, kernel çıktısı rapor saati **186,250 sn**. Rapor saatinden istemcinin hazır durumunu görmesine **50,240 sn**; çıktı yayımlama/keşif, sorgu aralıkları ve teslimat adımlarının ayrı payları bu logdan çıkarılamaz. Dakikayı salt kuyruk veya salt marching cubes'u hızlandırarak çözdüğümüz söylenemez.

## Gerçek yerel A/B: ölçüm eklenince geometri değişmedi

Sabit gerçek TripoSR ve ağırlığı, CPU 4 iş parçacığı, Python 3.11/Torch 2.5.1 CPU, 128 çözünürlük. A ve B ayrı süreçlerde; disk ağırlıkları ve U2NetP kurulu. B yalnızca aşama ölçümünü ekler. Girdiler: Forge'un önceki saydam 2D okçu test girdisi ve TripoSR'ın opak demlik örneği. Özel kullanıcı orijinali yeniden kullanılmadı. Sayılar saniye:

| Girdi | İçe aktarma | Ön hazırlık | Yükleme | İleri geçiş | Yüzey çıkarımı | Yazım + yumuşatma + denetim | generate toplamı (import hariç) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Okçu | 2,047 | 0,032 | 9,390 | 11,784 | 1,957 | 0,144 | 23,307 |
| Demlik | 1,890 | 0,423 | 9,875 | 13,679 | 2,171 | 0,176 | 26,324 |

Dört yeni geometri üretimi (her girdide A ve B), okçu için iki yeni animasyonlu GLB. Her A/B çiftinde hazırlanan PNG, ham ve yumuşatılmış GLB SHA-256 birebir eşit. Okçunun animasyonlu GLB'si de eşit: `811566a25ec857f233bc1e9038e870737e92333521d20637a3f087eca845feff`; 14.076 üçgen, 9.101 köşe, 26 kemik, 5 klip, tüm deformasyon kabul bayrakları olumlu. Statik demlik: 19.700 üçgen, 9.850 köşe, iskelet yok. Dört statik ve iki animasyonlu GLB'de bağımsız Khronos 0 hata/uyarı/bilgi. Blender 4.3.2'de beş açı: okçuda yan derinlik ve yay inceliği hâlâ sınırlı; demlik gövdesi, sapı ve ağzı seçiliyor ancak arka yüzeyde pürüzler ve referansın yönüne bağlı duruş var. Görsel kalite artışı iddiası yok. Yeni üretim editörde/Android telefonda açılmadı; Blender ve doğrulayıcıyla kontrol edildi.

## Değişiklik adayı: model tek süreçte bellekte kalırsa

Aynı işlemde **okçu → demlik → okçu**, araya ikinci girdi girerek çıktı karışması da denetlendi. Üçü de gerçek yeniden üretim. GLB SHA-256'ları kendi soğuk referanslarıyla eşleşti. Okçu için `generate()` toplamı **20,407 → 10,598 sn** (aynı testte **9,809 sn / %48,1** azalma). TripoSR yükleme **9,077 → 0,000119 sn**; toplam değişimin tamamını yüklemeye atfetmiyoruz. Aradaki demlik 11,255 sn; önceki ayrı süreç çalışmasıyla karşılaştırma yalnız gösterge, aynı işlemde soğuk demlik kontrolü yapılmadı. A/B tekrarları arasında ana makine yük farkı olabilir. İskelet ve teslimat bu zamanlara dahil değil; model ağırlığı önceden diskte. Bir kerelik Python import saati her kayıt satırında bilgi için tekrarlanır, toplamlara katılmaz.

ALT3: 128 çözünürlük düşürülmeyecek (görsel risk); önbellekli teslimat yalnız doğrulanan bir sorguyu azaltıyor (model yüklemeyi çözmez); tek süreçte yalnız genel TripoSR ağırlığını tutmak ölçülen kazancı veriyor. Sonraki adım, mevcut ücretsiz kapasitede kalıcı çalışabilen bir CPU süreç denemesi: ısınmış/soğuk aynı giriş, önbellekte yalnız model, iş başına ayrı geçici klasör, eşzamanlılık 1, hata/bellek sınırında temiz yeniden başlatma, iskelet/gerçek editör ve mahremiyet kontrolleri. Kaggle'ın mevcut her iş için yeni süreç yoluna yama uygulanmadı. **Canlı 236,49 sn henüz düşürülmüş olarak ölçülmedi.**

Yerel yeniden üretim: [QA araçları](../verification/f01/cpu-stage-lab/README.md). Siluet/çözünürlük/iskelet kurallarında değişiklik yok.
