# F01-H08: Gerçek Tesla T4 ve GPU görünürlüğü kapatıldıktan sonra CPU

Forge kaynak revizyonu: `4e7e6faf8a39636ca7d6287e16116dd502a3be41`.
Girdi: [TripoSR çaydanlık örneği](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/examples/teapot.png), SHA-256 `66b0b8f7dd759e97d20665999885e0548f96c95dadee6bf9762ccd877c596b8c`.

- Ücretsiz geçici T4 oturumunda gerçek Forge çıkarımı: katı CUDA modu, `cuda:1`. Ardından ayrı süreçte `CUDA_VISIBLE_DEVICES=""` ile otomatik seçim gerçek CPU üretimini tamamladı. İki işçi de Linux ağ soketi engelinin öz denetimini geçti. Yalnız başlangıç kurulumu internet kullandı.
- İki GLB de 9.850 köşe, 19.700 üçgen, 513.464 bayt; SHA-256 değerleri farklı ve ayrı ayrı doğrulandı. Bağımsız Khronos doğrulamasında her iki GLB'de 0 hata, 0 uyarı. Ham kabul raporundaki `khronos_tested:false` kabul betiğinin kendi kapsamıdır; ayrıca çalıştırılan denetim `khronos.json` dosyasındadır.
- Bu tek soğuk çalıştırmada çıkarım: CUDA 5,29 sn, CPU 20,66 sn. Toplam işçi süresi sırasıyla 37,96 ve 38,38 sn; uçtan uca dört kat hızlanma yok.
- Blender 4.3.2 Workbench, aynı ortografik kamera ayarları ve açı dizisi: ön, sağ, arka, sol, çapraz. Karşılaştırma sayfasında üst sıra CUDA, alt sıra CPU. Siluet ve renk birbirine yakın. Gövde üzerindeki pürüzler iki çıktıda da görülüyor. Bu test kalite iyileştirmesi veya 50 görsellik F01 görsel kabulü değildir.
- Test ortamında Python 3.13 için sistem paketlerini gören, pip'siz venv kullanıldı. Beklenmeyen girdi SHA'sı reddedildi. Hazır ortamın ViT anahtar şeması uyumsuzdu; Forge sürümleri olan Transformers 4.46.3, Tokenizers 0.20.3 ve Hugging Face Hub 0.26.5'e dönülerek çözüldü. Üretim kodu, varsayılanlar ve canlı servis değişmedi.
- Fiziksel GPU çıkarma, iş devam ederken donanım kaybı ve özel GPU'nun sürekli kullanılabilirliği test edilmedi. Hunyuan3D bu çalışmanın kapsamı dışındadır. Kaggle yalnızca geçici test ortamıydı ve oturum kapatıldı.

İndirilen ilk ham kanıt arşivinin SHA-256 değeri:
`443ab4524a3dda8a46f252deaea5c9d86049a001599bd5ee163b8903f12f7d61`.
