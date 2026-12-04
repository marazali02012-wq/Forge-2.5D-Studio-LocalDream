# F01 — İlk durum sorgusunu erkene al

Aday dal: `experiment/f01-first-poll`. Taban: [602b29c](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/commit/602b29c3c3c472da003c86cc71770345d4669ddc). Canlıya alınmadı.

**Kök neden.** Görsel gönderimi özel veri kümesini oluşturuyor fakat notebook'u
başlatmıyor; Worker, hazır veri kümesini ilk durum GET isteğinde denetleyip
notebook'u gönderiyor. Editör bu ilk isteği sebepsiz yere her zaman 15 sn
bekletiyordu. Bu sağlayıcı sırasından ve çıkarım süresinden ayrı bir adım.

**Değişiklik.** Yalnız yükleme aşamasındaki `dataset` yanıtından sonra ilk
sorgu 3 sn'de. Veri hazır değilse yaklaşık 15. saniyede eski normal noktadan
devam. Diğer aşamalar, hatadan sonra yeniden deneme, iş kotası, kimlik ve
sunucu tarafı GLB kapıları değişmedi. Bir erken GET en fazla bir ek durum
kontrolü oluşturur. Başarısız/uzayan bağlantı kazanç sağlamayabilir.
Sürekli sık sorgu eklemek yerine bir erken kontrol seçildi; sunucuda yeni
arka plan işi açmak ve üretim kalitesini düşürmek gerekmedi.

**Tarayıcı (başlangıç zamanlayıcıları gerçek, sonraki test adımları hızlandırıldı).**
412×915 dokunmatik Chromium, gerçek editör ve Worker, yerel Kaggle ikamesi.

| Senaryo | Uploada kabulden ilk durum yanıtı | Test sağlayıcısına gönderim | Notebook |
|---|---:|---:|---:|
| Önce, veri hazır | 15,042 sn | 15,041 sn | 1 |
| Sonra, veri hazır | 3,033 sn | 3,032 sn | 1 |
| Sonra, veri 8 sn'ye kadar beklemekte | 3,005 sn | 15,041 sn | 1 |

3/3 anahtar ve hesap senaryosu, 32/32 Worker ve 5/5 statik teslim
regresyonu, 58.498 üçgen içe alma, SHA eşleşen GLB indirme. Var olan
zırh GLB'si Khronos 0 hata / 0 uyarı. [Tarayıcı çıktısı](browser.json) ve
[önce/sonra aynı görünüm](editor.jpg). Bu sürüm geometriyi değiştirmez;
referans GLB yeni üretilmiş değildir. Android donanımı, gerçek Kaggle
sırası ve yüklemeden indirmeye 5 dk canlı hedefi doğrulanmamıştır.

Yerel tekrar: editörü üretmek için `node studio/cloud-ai/ai_import_patch.mjs &&
node studio/cloud-ai/connected_patch.mjs && node studio/cloud-ai/clean_phone_ui.mjs`.
Ardından `FORGE_MEASURE_POLL=candidate node verification/f01/worker_editor_qa.mjs Forge_R70_34_Studio.html OUT`;
geç hazır olma için ayrıca `FORGE_QA_LATE_DATASET_MS=8000`.
