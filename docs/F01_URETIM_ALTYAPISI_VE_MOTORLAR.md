# F01 — Ücretsiz üretim altyapısı ve 3D motor karşılaştırması

Tarih: 2026-11-28. Kaynaklar birincil kaynaktır (model kartı, lisans metni, resmî README veya
belge). "Gerçek test" sütunu yalnız bu depoda kanıtı olan çalıştırmaları gösterir; araştırma
bulgusu test sonucu sayılmaz.

## 1. Motorlar

| Motor | Lisans (doğrulanan) | Donanım (resmî) | Forge'da gerçek test | Durum |
| --- | --- | --- | --- | --- |
| TripoSR | MIT ([model kartı](https://huggingface.co/stabilityai/TripoSR)) | ~6 GB VRAM; CPU yolu Forge'da mevcut | Evet: HARD10 CPU (CI 46104582666) | Korunuyor. İnce yapıda zayıf: tavuskuşu kuyruğu ve kafe kişisi girdi maskesinde kayboldu. |
| TripoSG | MIT, kod ve ağırlık ([model kartı](https://huggingface.co/VAST-AI/TripoSG), revizyon `2c1c516d`) | Resmî yol CUDA (DiffDMC); Forge CPU yolu ekledi | Evet: Kaggle T4 (savaşçı, 183,8 sn), bu sunucunun CPU'su ve Kaggle CPU; HARD10'da 7 vaka | **Varsayılan motor**: kapalı, manifold çıktı, özel ve ücretsiz çalışır, mobil kapıyı doğrudan geçer. İnce yapıda TRELLIS.2'nin gerisinde. |
| TRELLIS.2 | MIT ([model kartı](https://huggingface.co/microsoft/TRELLIS.2-4B)) | En az 24 GB VRAM'li NVIDIA GPU, yalnız Linux, A100/H100'de doğrulanmış ([README](https://github.com/microsoft/TRELLIS.2)) | **Evet**: ZeroGPU Space, kullanıcının ücretsiz HF kotası, aynı Forge BiRefNet kesimi. Bisiklet 49,3 sn (298.053 üçgen), tavuskuşu 71,2 sn (297.366 üçgen); [karşılaştırma](../verification/f01/evidence/engine-compare-triposg-trellis2.jpg) | Bisiklette en iyi ince yapı: ayrı ispitler, sepet teli, zincir. Tavuskuşunda yelpaze tek tek tüy dilimleri, ama yandan düz kartlara benziyor. PBR dokulu GLB. Bisiklet GLB'sinde 1 Khronos hatası (sıfır uzunlukta normal). Kaynaşık köşelerden sonra 1.158 nonmanifold kenar, 2 açık kenar, 139 bileşen: Forge mobil kapısından önce onarım gerekir. Ücretsiz T4/CPU'da çalışmaz; günlük 5 dk kota ile 2-4 model. Görsel üçüncü tarafa gider. |
| Hunyuan3D 2 / 2.1 / 2mini | Tencent Hunyuan Community License: AB, Birleşik Krallık ve Güney Kore'de geçersiz; aylık 1 milyonun üzerinde aktif kullanıcı için ayrı izin gerekir ([lisans](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE)) | Yalnız şekil için 6 GB, şekil ve doku için 16 GB VRAM ([README](https://github.com/Tencent-Hunyuan/Hunyuan3D-2)) | Hayır | Bölge kısıtı nedeniyle Forge'un genel dağıtımı için riskli. Teknik olarak T4'e sığar. |
| Stable Fast 3D | Stability AI Community License; HF'de kapılı (gated: auto) ([model kartı](https://huggingface.co/stabilityai/stable-fast-3d)) | ~6 GB VRAM; resmî CPU arka ucu var ([README](https://github.com/Stability-AI/stable-fast-3d)) | Hayır. Bu dalın ana listesinde sonuç kaydı yok; eski `forge-r58`/`forge-r59` dalları incelenmedi. | Lisans kabulü ve HF anahtarı gerekiyor. |

Arka plan ve maske:

| Model | Lisans | Kullanım |
| --- | --- | --- |
| BiRefNet (`ZhengPeng7/BiRefNet`, `e2bf8e44`) | MIT | Forge yumuşak alfa maskesi (`forge_mask.py`) |
| SAM2.1 hiera tiny (checkpoint SHA-256 `7402e0d8…`) | Apache-2.0 | Konuyu bölen kapatan nesneyi geri bağlama (kafe masası) |
| RMBG-1.4 | Ticari olmayan kullanım | Yalnız TripoSG'nin resmî ön işleminde, karşılaştırma amacıyla. Forge'un yeni yollarında kullanılmıyor. |

## 2. Ücretsiz altyapı

| Seçenek | Gerçek durum (2026-11-28) | Forge entegrasyonu |
| --- | --- | --- |
| Kaggle T4 ×2 | Haftalık 30 sa kota. Özel iş ~2 sa kuyrukta bekledi, sonra ~6 dk GPU ile tamamlandı. Çıktı önceki elle üretimle bit düzeyinde aynı (GLB SHA-256 `bca8b2a0…`). | Var (`FORGE_KAGGLE_ACCELERATOR=gpu`). |
| **Kaggle CPU oturumu** | Kuyruk yok, hemen RUNNING. GPU kotası değişmedi (4.561,6 sn önce ve sonra). | **Yeni** (`FORGE_KAGGLE_ACCELERATOR=cpu`). |
| Sunucu CPU'su | 4 vCPU'da float32 TripoSG (ölçüm bölüm 3'te) | **Yeni** (`FORGE_LOCAL_TRIPOSG=1`). |
| Hugging Face ZeroGPU | Kota: anonim 2 dk/gün, ücretsiz hesap 5 dk/gün, PRO 40 dk/gün ([belge](https://huggingface.co/docs/hub/spaces-zerogpu)). Bu bulut ortamının IP'sinde anonim kota 0 sn. İlk denemelerde geçerli anahtar yoktu; kullanıcı okuma anahtarı oluşturup `x-hf-authorization` başlığıyla (gradio_client'ın kullandığı başlık) kaydedince çalıştı. | ÇALIŞIYOR: TRELLIS.2 iki gerçek üretim. Görseli üçüncü tarafa gönderdiği için yalnız herkese açık veya izinli görseller için uygun. |
| Google Colab | Otomasyon API'si yok; ücretsiz GPU garanti değil, en fazla 12 sa ([SSS](https://research.google.com/colaboratory/faq.html)). | Elle çalıştırılan R2 not defteri mevcut (kullanıcı T4'te doğruladı). Bu bulut oturumundan Google oturumu açılamıyor. |

## 3. Ölçümler

| Vaka | Altyapı | Süre | Ham çıktı | Mobil kapı | Kanıt |
| --- | --- | --- | --- | --- | --- |
| Savaşçı (özel) | Kaggle T4, otomatik iş | 183,8 sn (model yükleme dahil) + ~2 sa kuyruk | 1.905.082 yüz, GLB `bca8b2a0…` | Geçti: 59.050 üçgen, 27/27 bileşen, en büyük sapma %0,16450 | Yalnız sayısal (özel) |
| Bisiklet (CC0) | Bu oturumun sunucusu, 4 vCPU, float32 | 55 dk: difüzyon 27,6, yoğun ızgara 19,1, 512 bandı 8,3 | 730.036 yüz, 118 bileşen, kapalı, Khronos 0/0 | Geçti: 58.494 üçgen, 118/118, en büyük sapma %0,146 | [görüntü](../verification/f01/evidence/hard10-bicycle-triposg-cpu.jpg), [json](../verification/f01/evidence/hard10-bicycle-triposg-cpu.json) |
| Tavuskuşu (CC0) | Bu oturumun sunucusu | 48,4 dk | 669.516 yüz, 97 bileşen, kapalı, Khronos 0/0 | Geçti: 59.014 üçgen, 97/97, en büyük sapma %0,196 | [görüntü](../verification/f01/evidence/hard10-peacock-triposg.jpg), [json](../verification/f01/evidence/hard10-peacock-triposg.json) |
| Kafe (CC0), canlı editör zinciri | Kaggle CPU oturumu | 3,46 sa | 1.667.972 yüz, 483 bileşen, kapalı, Khronos 0/0 | Geçti: 58.620 üçgen, 483/483 | [görüntü](../verification/f01/evidence/hard10-cafe-kaggle-cpu.jpg), [zincir](../verification/f01/evidence/hard10-cafe-live-chain.jpg), [json](../verification/f01/evidence/hard10-cafe-kaggle-cpu.json) |
| Zırh (CC0) | Kaggle CPU toplu | 3,47 sa | 517.566 yüz, 3 bileşen, kapalı, Khronos 0/0 | Geçti: 59.000 üçgen, 3/3, en büyük sapma %0,024 | [görüntü](../verification/f01/evidence/hard10-armor-triposg.jpg), [json](../verification/f01/evidence/hard10-armor-triposg.json) |
| Ejderha (CC0 gravür) | Kaggle CPU toplu | 3,92 sa | 739.718 yüz, 10 bileşen, kapalı, Khronos 0/0 | Geçti: 59.000 üçgen, 10/10, en büyük sapma %0,036 | [görüntü](../verification/f01/evidence/hard10-dragon-triposg.jpg), [json](../verification/f01/evidence/hard10-dragon-triposg.json) |
| Savaşçı (özel), BiRefNet ile yeniden | Bu oturumun sunucusu | 56,7 dk | 1.692.252 yüz, 8 bileşen | Geçti: 59.012 üçgen, 8/8, en büyük sapma %0,058 | Yalnız sayısal (özel) |

Hassasiyet A/B (aynı gizli temsil, 32³/64³ duman ızgarası): bf16 çözücü 2,6 kat hızlı, ama
37→34 bileşen ve en büyük sapma %15,2 verdi; reddedildi. 1024³ çıkarım (derinlik 10)
float32 ızgaralarla 15 GB RAM'e sığmıyor; 24 GB üzeri RAM veya GPU gerekiyor.

Kaggle CPU oturumları kuyruksuz başlıyor ve kurulumu yaklaşık 4 dakikada bitiriyor. Üretim
süresi bu sunucudan uzun; kesin süreler tamamlanan işlerle eklenecek.

## 4. Kalıcı, ücretsiz ve güvenli canlı altyapı (araştırma, 2026-11-28)

Bu bölüm araştırmadır; hiçbir hesap, Space, Worker veya ücretli hizmet açılmadı. Şu an
çalışan uçtan uca zincir bu bulut oturumundaki geçici sunucudur ve kalıcı canlı sistem
değildir.

Resmî belgelerden bugün doğrulanan kısıtlar:

| Hizmet | Doğrulanan durum | Kaynak |
| --- | --- | --- |
| Hugging Face Gradio/Docker Space | "Gradio and Docker Spaces run on compute and require a paid plan to create: PRO for personal accounts". Ücretsiz hesap artık işlem yapan (CPU Basic dahil) Space açamıyor. | [Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview) |
| Hugging Face statik Space | "Static Spaces are free for everyone." | [Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview) |
| Hugging Face ZeroGPU Space barındırma | Ücretsiz kişisel hesap, e-postası doğrulanmış ve 30 günden eskiyse en fazla 2 ZeroGPU Space barındırabilir; yalnız Gradio SDK. | [ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu) |
| ZeroGPU kullanım kotası | Anonim 2 dk/gün, ücretsiz hesap 5 dk/gün, PRO 40 dk/gün; ilk GPU kullanımından 24 saat sonra sıfırlanır. Kota dışı ek kullanım yalnız PRO'da ve ücretli. | [ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu) |
| Cloudflare Workers Free | Günde 100.000 istek, istek başına 10 ms CPU, 128 MB bellek, 100 MB istek gövdesi, Worker başına 64 değişken/gizli anahtar. | [Workers limits](https://developers.cloudflare.com/workers/platform/limits/) |
| Kaggle | CPU oturumu kuyruksuz başladı ve GPU kotası harcamadı (bu depoda ölçüldü). GPU haftalık 30 sa; ücretli ölçekleme alanı belirsiz olduğu için GPU kabulü kapalı (bölüm 2). | Bu depo, `kaggle_provider.py` |

Önerilen mimari (kullanıcı onayı ve hesap gerektirir, henüz kurulmadı):

1. **Ön yüz**: Forge Studio HTML'i statik barındırmada (GitHub Pages veya ücretsiz statik
   HF Space). Anahtar içermez.
2. **Özel yol (varsayılan)**: ücretsiz Cloudflare Worker yalnız güvenli aracı olur: Kaggle
   anahtarını şifreli gizli değişken olarak tutar, Forge erişim anahtarı ve boyut/tür
   sınırıyla görseli alır, kullanıcının Kaggle hesabında özel veri kümesi ve CPU oturumu
   açar, durumu sorgular, çıktıyı geri verir. Ağır iş Worker'da değil: mobil LOD ve kalite
   kapısı Kaggle not defterinin içinde koşmalı (şu an geçici sunucuda koşuyor; taşınması
   bu yolun ön şartı). Süre: CPU'da model başına 3-4 sa; GPU yalnız ücretli ölçekleme
   kapalılığı doğrulanınca.
3. **Hızlı yol (yalnız üçüncü tarafa gönderilmesine izin verilen görseller)**: ZeroGPU.
   TRELLIS.2 (Microsoft Space) ve TripoSG; kullanıcının ücretsiz HF hesabı 30 günden eskiyse
   kendi ZeroGPU Space'inde Forge'un TripoSG hattı (BiRefNet maske + TripoSG + mobil kapı)
   barındırılabilir. Günlük 5 dk kota: kabaca TRELLIS.2 ile 4-5, TripoSG ile daha fazla
   model (TripoSG ZeroGPU süresi henüz ölçülmedi).
4. **Güvenlik**: anahtarlar yalnız platform gizli değişkenlerinde; HTML'de, depoda veya
   tarayıcıda yok. Worker'da kaynak (origin) izin listesi, erişim anahtarı, istek sınırı,
   görsel türü/boyutu denetimi; Kaggle veri kümeleri özel.

Karar gereken noktalar: Cloudflare hesabı (ücretsiz, Workers Free), HF hesabının ZeroGPU
barındırma şartını karşılayıp karşılamadığı, özel görsellerin yalnız Kaggle yolunu
kullanması.

## 5. İzinleri uygun mobil LOD adayları

| Kütüphane | Kaynak lisans | Bu denemedeki rolü |
| --- | --- | --- |
| VTK 9.3.1 | BSD-3-Clause ([Kitware](https://kitware.github.io/vtk-website/about/license.html)) | Topoloji korumalı ve hacim korumalı quadric azaltma, yüzey mesafesi ve kesişim teşhisi. |
| trimesh 4.5.3 | MIT ([lisans](https://github.com/mikedh/trimesh/blob/main/LICENSE.md)) | GLB okuma ve yazma, bağlı bileşen ve topoloji ölçümü. |
| meshoptimizer | MIT ([üst proje lisansı](https://github.com/zeux/meshoptimizer/blob/master/LICENSE.md), [denenen Python paketi](https://pypi.org/project/meshoptimizer/0.2.30a0/)) | Var olan köşeleri kullanan indeks azaltma. İki ham HARD10 çıktısında kenar sayısı sınırı geçmedi. |
| OpenMesh | BSD-3-Clause ([RWTH Aachen](https://www.graphics.rwth-aachen.de/software/openmesh/license/)) | Olası yerel kenar çökertme adayı. Bu turda çalıştırılmadı. |
| PMP Library | MIT ([lisans](https://github.com/pmp-library/pmp-library/blob/main/LICENSE.txt)) | Olası yerel yeniden üçgenleme adayı. Bu turda çalıştırılmadı. |

Mevcut araştırma yolundaki [MeshLib ticari lisans şartı](https://meshlib.io/documentation/License.html) ve [PyMeshFix 0.18.1 AGPLv3](https://pypi.org/project/pymeshfix/0.18.1/) nedeniyle yeni aday ayrı bir komut olarak durur. Ticari dağıtıma kabul için motor ve tüm çalışma zamanı bağımlılıkları ayrıca gözden geçirilmeli. Bu ölçümde kesişim teşhisi ortak köşe indeksi olmayan üçgen çiftlerini kapsar. Yayımlanmış tam topoloji kabulünün yerine geçmez.

## 6. TripoSG CPU hızı: darboğaz ölçümü ve kalite kaybısız kazanç (2026-11-28)

Aşamalar ayrı ölçüldü (aynı girdi, tohum 42, 50 adım, float32; "sunucu" = bu oturumun 4 vCPU'su):

| Aşama | Sunucu, bisiklet | Kaggle CPU, sandalye | Not |
| --- | --- | --- | --- |
| Ağırlık yükleme | 0,3-0,5 sn | ~4 dk kurulum (venv, paketler, ağırlık indirme) | Sunucuda ağırlıklar yerel; Kaggle'da her oturum yeniden indiriyor |
| Difüzyon (50 adım, CFG) | 1.654 sn | 5.070 sn | Toplam sürenin ~%45'i; kalite koruyan hızlandırma için bf16 A/B sürüyor |
| Yoğun ızgara 256³ (16,8 M sorgu) | 1.145 sn | 4.394 sn | **Gereksiz hesap**: çoğu nokta yüzeyden uzak |
| İnce bant 512 | 497 sn (7,2 M sorgu) | 2.099 sn (8,1 M) | Yüzey yakınında, gerekli |

Hiyerarşik çıkarım A/B, aynı gizli temsilden (difüzyon tekrar edilmedi): 128³ yoğun ızgara + 256 ve 512 bantları.

| Vaka | 256³ (upstream) | 128³ + 2 bant | Çıktı |
| --- | --- | --- | --- |
| Bisiklet (ince ispitler) | 1.642 sn | 743 sn (−%55) | **Bayt düzeyinde aynı GLB** (`0b24f7e8…`) |
| Saat (en geniş bant, 18 M sorgu) | 2.364 sn | 1.637 sn (−%31) | **Bayt düzeyinde aynı GLB** (`a7e8ce03…`) |

Bu nedenle `triposg_cpu.py` varsayılanı `--dense-depth 7` oldu (sunucu, Kaggle CPU oturumu ve Worker paketi aynı dosyayı kullanıyor). Kalite değişmediği için sınırlar ve kapılar aynen geçerli. Tahmini toplam: sunucuda bisiklet ~55 → ~40 dk; Kaggle CPU'da yoğun ızgaradan oturum başına ~1 saat tasarruf. Toplu üretim: Kaggle CPU oturumları kuyruksuz ve paralel (hesap başına eşzamanlı sınır Kaggle'a bağlı); ağırlıkların Kaggle veri kümesi olarak tekrar kullanımı kurulumdan ~3 dk kazandırır, henüz uygulanmadı. GPU (Kaggle T4, ~3 dk) ücretli ölçekleme belirsizliği nedeniyle kapalı; ZeroGPU ücretsiz kotası günde 5 dk ve kuyruğu garanti değil (2026-11-28 23:05 TSİ denemesinde "60 sn içinde GPU yok").
