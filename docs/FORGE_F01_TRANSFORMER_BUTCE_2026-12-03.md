# Forge F01: Transformer içi maliyet ve 6 thread bütçesi

Aynı TripoSR 128 CPU, aynı iki gerçek görüntü, iki ayrı soğuk HTTP sürecinde okçu→demlik→okçu. Koşu sırası 4→6; önceki [dengeli 4→6→6→4](FORGE_F01_TRANSFORMER_CPU_2026-12-03.md) hız ölçümü ayrı. Bu yeni koşuya aynı alt aşama ve bellek ölçüm gideri dahil. x86_64, iki kolda da 9/9 mantıksal CPU erişilebilir; sunucu kotası olarak okunmaz.

| Sıcak alt aşama medyanı | 4 thread sn | 6 thread sn |
|---|---:|---:|
| Öz-dikkat | 4.042 | 3.126 |
| Çapraz dikkat | 1.833 | 1.414 |
| İleri besleme | 5.248 | 3.492 |
| Normalizasyon ve kalan | 0.236 | 0.245 |

Her iş 16 blok × 3 ayrı çağrı kaydı üretti, toplam 288; iç çağrı süreleri Transformer'a tekrar ilave edilmedi. Bu model ve girdilerde 4 thread ile en yüksek ölçülen pay **İleri besleme**. Dört otomatik zaman muhasebesi denetimi: eksik/örtüşen/kapsam dışı çağrı hataya düşüyor, süreler birebir ayrışıyor.

| Üç gerçek istek | 4 thread | 6 thread |
|---|---:|---:|
| İlk HTTP başlıklarına toplam (sn) | 66.60 | 54.45 |
| Yalnız model worker CPU-saniyesi | 177.01 | 198.57 |
| Süreç ağacı örneklenmiş tepe PSS (GiB) | 3.657 | 3.658 |
| Süreç ağacı örneklenmiş tepe RSS (GiB) | 3.688 | 3.688 |

Süre değişimi %+18.2 hız yönünde, worker CPU-saniyesi %+12.2. CPU-saniyesi worker kullanıcı ve sistem işlem sürelerini birleştirir; ayrı rig/API ve süreç açılışındaki import hariç. Rig/API daha önceki gibi duvar saati ve bellek örneklerine girer. PSS orantılı paylaşılan sayfalar da dahil, sistemin tam belleği/cgroup değil. En uzun örnek boşluğu 255/195 ms. 4 GiB sınırı uygulanmadı, hız veya bellek değeri başka bir barındırmaya garantilenmez.

6 gerçek GLB girdi bazında ve önceki SHA-256 referanslarıyla eşit; Khronos 0 hata/uyarı. R70.34 Chromium editöründe okçu 5 açı/5 klip, geri indirilen dosya aynı, demlik statik. Yan silüet ve yüzey detayı değişmedi. 

**Karar:** 6 thread deney adayı olarak korunur; standart 4 thread veya canlı sistem değiştirilmez. Önce ücretsiz hedefte gerçek CPU/RAM bütçesini doğrulamadan daha yüksek kaynak ihtiyacıyla varsayılanı değiştirme. F01 açık, F02 bekler.
