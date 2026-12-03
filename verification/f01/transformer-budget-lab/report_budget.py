import json
from pathlib import Path
from statistics import median

p=Path(__file__).resolve().parent
r={a:json.loads((p/f"budget-{a}/profile.json").read_text()) for a in (4,6)}
jobs={a:d["jobs"] for a,d in r.items()}
assert all(len(d)==3 and all(x["exact_reference"] for x in d) for d in jobs.values())
assert [x["sha256"] for x in jobs[4]]==[x["sha256"] for x in jobs[6]]
m={a:{"seconds":sum(x["post_to_headers_s"] for x in js),
   "worker_cpu_s":sum(x["worker_cpu_s"] for x in js),
   "pss_gib":max(x["memory"]["peak_pss"]["pss_kib"] for x in js)/1048576,
   "rss_gib":max(x["memory"]["peak_rss"]["rss_kib"] for x in js)/1048576} for a,js in jobs.items()}
labels=("Öz-dikkat","Çapraz dikkat","İleri besleme","Normalizasyon ve kalan")
keys=("self_attention","cross_attention","feed_forward","normalization_residual_other")
vals={a:{key:median(j["transformer_exclusive_s"][key] for j in js[1:]) for key in keys} for a,js in jobs.items()}
faster=(1-m[6]["seconds"]/m[4]["seconds"])*100
cpu_more=(m[6]["worker_cpu_s"]/m[4]["worker_cpu_s"]-1)*100
table="\n".join(f"| {label} | {vals[4][key]:.3f} | {vals[6][key]:.3f} |" for label,key in zip(labels,keys,strict=True))
dom=max(keys,key=vals[4].get)
pretty=dict(zip(keys,labels,strict=True))[dom]
text=f"""# Forge F01: Transformer içi maliyet ve 6 thread bütçesi

Aynı TripoSR 128 CPU, aynı iki gerçek görüntü, iki ayrı soğuk HTTP sürecinde okçu→demlik→okçu. Koşu sırası 4→6; önceki [dengeli 4→6→6→4](FORGE_F01_TRANSFORMER_CPU_2026-12-03.md) hız ölçümü ayrı. Bu yeni koşuya aynı alt aşama ve bellek ölçüm gideri dahil. x86_64, iki kolda da {r[4]["affinity_count"]}/{r[6]["affinity_count"]} mantıksal CPU erişilebilir; sunucu kotası olarak okunmaz.

| Sıcak alt aşama medyanı | 4 thread sn | 6 thread sn |
|---|---:|---:|
{table}

Her iş 16 blok × 3 ayrı çağrı kaydı üretti, toplam 288; iç çağrı süreleri Transformer'a tekrar ilave edilmedi. Bu model ve girdilerde 4 thread ile en yüksek ölçülen pay **{pretty}**. Dört otomatik zaman muhasebesi denetimi: eksik/örtüşen/kapsam dışı çağrı hataya düşüyor, süreler birebir ayrışıyor.

| Üç gerçek istek | 4 thread | 6 thread |
|---|---:|---:|
| İlk HTTP başlıklarına toplam (sn) | {m[4]["seconds"]:.2f} | {m[6]["seconds"]:.2f} |
| Yalnız model worker CPU-saniyesi | {m[4]["worker_cpu_s"]:.2f} | {m[6]["worker_cpu_s"]:.2f} |
| Süreç ağacı örneklenmiş tepe PSS (GiB) | {m[4]["pss_gib"]:.3f} | {m[6]["pss_gib"]:.3f} |
| Süreç ağacı örneklenmiş tepe RSS (GiB) | {m[4]["rss_gib"]:.3f} | {m[6]["rss_gib"]:.3f} |

Süre değişimi %{faster:+.1f} hız yönünde, worker CPU-saniyesi %{cpu_more:+.1f}. CPU-saniyesi worker kullanıcı ve sistem işlem sürelerini birleştirir; ayrı rig/API ve süreç açılışındaki import hariç. Rig/API daha önceki gibi duvar saati ve bellek örneklerine girer. PSS orantılı paylaşılan sayfalar da dahil, sistemin tam belleği/cgroup değil. En uzun örnek boşluğu {1000*r[4]["max_sample_start_gap_s"]:.0f}/{1000*r[6]["max_sample_start_gap_s"]:.0f} ms. 4 GiB sınırı uygulanmadı, hız veya bellek değeri başka bir barındırmaya garantilenmez.

6 gerçek GLB girdi bazında ve önceki SHA-256 referanslarıyla eşit; Khronos 0 hata/uyarı. R70.34 Chromium editöründe okçu 5 açı/5 klip, geri indirilen dosya aynı, demlik statik. Yan silüet ve yüzey detayı değişmedi. 

**Karar:** 6 thread deney adayı olarak korunur; standart 4 thread veya canlı sistem değiştirilmez. Önce ücretsiz hedefte gerçek CPU/RAM bütçesini doğrulamadan daha yüksek kaynak ihtiyacıyla varsayılanı değiştirme. F01 açık, F02 bekler.
"""
(p/"report.md").write_text(text)
(p/"summary.json").write_text(json.dumps({"aggregate":m,"warm_medians_s":vals,"dominant":dom,"latency_change_pct":faster,
   "worker_cpu_cost_change_pct":cpu_more},indent=2)+"\n")
