# F01: ücretsiz geometri motoru erişimi, gerçek deneme

**Ücretsiz yollardan devam kullanıcı kararı.** İki halka açık resmî hizmette aynı Metal Warrior CC0 kesitiyle gerçek üretim komutu denendi; ikisinden de GLB çıkmadı. Ücretli paket açılmadı. Çalışan Forge üretimi, Astra veya canlı hizmet değiştirilmedi.

| Motor | Gerçek işlem | Sonuç |
|---|---|---|
| [VAST-AI TripoSG](https://huggingface.co/spaces/VAST-AI/TripoSG) | Resmî Space durum API'si RUNNING. API denemesinde istek zaman aşımı; normal web arayüzü görseli aldı ve Generate Shape çalıştırıldı. | ZeroGPU worker error / ValueError. Dosya yok. Altta yatan nedeni görmeden lisans, kota veya model hatası diye genellenmez. |
| [Microsoft TRELLIS.2](https://huggingface.co/spaces/microsoft/TRELLIS.2) | Resmî Space durum API'si RUNNING. Aynı gerçek giriş web formuna yüklenip Generate GLB çalıştırıldı. | İstenen 360 saniyelik GPU süresi izinli ücretsiz sınırın üstünde. İş başlamadı, GLB yok. |
| [Microsoft TRELLIS ilk sürüm](https://huggingface.co/spaces/microsoft/TRELLIS) | Salt okunur Space durum kontrolü. | CONFIG_ERROR, üretim istenmedi. |

Mercury ikinci girişine geçilmedi; aynı görselin çeşitli denemeleri farklı girdi sayılmaz. Motor kıyası yapılmış sayılmaz. Mevcut pilot 2 girdi, 0 kalite kabul, F01 açık. Birinci hizmette hata ve ikinci hizmette sınır varken yeni kullanıcı/hesap veya kota etrafından dolaşılmıyor. Her koşulda ücretli servis yok.

[Ücretsiz erişim deneme kayıtları](https://drive.google.com/file/d/1MfDYts2ALUjdNW1F4R4qB0EwuFaLM5f5/view) SHA-256 `ca034b79c8daee94f0a795e85a8f754c7ad35ac5adbf6128ac66fca29df682ce`. [Yerel kanıt](../verification/f01/alternate-engine-access/browser-results.json).

Sırada: ücretsiz ve doğrulanmış GPU erişimi ortaya çıkana dek yerelde görünen/görülmeyen yüzey kalite kabulünü ilerlet. Aynı iki pilotu stoktan gereksiz tekrar çalıştırma. Ek CC0 kaynak ve bağımsız görüntüyle gerçek tek-girdi 3D kontrolünü genişlet; farklı bir motor koşmak mümkünse, aynı sabit girdilerle ayrı raporla.
