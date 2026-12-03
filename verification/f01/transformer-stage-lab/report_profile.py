"""Summarize the four rotated real HTTP sequences."""
import json
from pathlib import Path
from statistics import median

root=Path(__file__).resolve().parent
tags=("profile-4","profile-6","reverse-6","reverse-4")
data={tag:json.loads((root/tag/"profile.json").read_text()) for tag in tags}
all_jobs=[j for item in data.values() for j in item["jobs"]]
assert len(all_jobs)==12 and all(j.get("exact_reference",True) for j in all_jobs)
for k in range(3):
    assert len({v["jobs"][k]["sha256"] for v in data.values()})==1
def total(tag,stage=None):
    if stage is None:
        return sum(j["post_to_headers_s"] for j in data[tag]["jobs"])
    return sum(j["exclusive_stage_s"][stage] for j in data[tag]["jobs"])
def values(num):
    return [j["exclusive_stage_s"] for tag in tags if data[tag]["threads"]==num for j in data[tag]["jobs"] if j["cache"]=="hit"]
a,b=(values(n) for n in (4,6))
a1,b1,b2,a2=map(total,tags)
changes=[(1-b1/a1)*100,(1-b2/a2)*100]
verdict="İki sırada da %5 eşiğini geçti: yalnız yerel hız adayı olarak tutulur." if min(changes)>=5 else "İki sırada da %5 eşik şartı karşılanmadı. Varsayılanı değiştirme."
print("header",a1,b1,b2,a2,changes)
fields=["worker_preprocess","checkpoint_load","image_encoder","transformer","triplane_upsample","marching_grid_and_mesh","rig","download"]
labels=["Ön işlem","Ağırlık yükleme (sıcak)","Görsel kodlama","Transformer","Triplane büyütme","Ağ şekli çıkarımı","Rig (yalnız animasyonlu)","GLB indirme"]
def metric(items,name):
    x=[i[name] for i in items if name!="rig" or i[name]>0]
    return median(x)
table="\n".join(f"| {name} | {metric(a,key):.3f} | {metric(b,key):.3f} |" for key,name in zip(fields,labels,strict=True))
transformer=[x["transformer"] for x in a]
text=f"""# Forge F01 CPU darboğazı: aşama ölçümü ve 4↔6 thread

Gerçek TripoSR CPU, sabit okçu/demlik ve 128 grid. Dört bağımsız localhost dizisi, sıra 4→6→6→4; her dizi soğuk okçu, sıcak statik demlik ve sıcak okçu. 9 mantıksal CPU görünen x86_64 ortam; kontrol/kota garantisi olmayan bu test üretim hizmeti hız testi değildir. Ağırlıklar yerel, disk önbelleği temizlenmedi. [PyTorch thread ayarı](https://docs.pytorch.org/docs/stable/generated/torch.set_num_threads.html) yalnız deney kopyasında değişti.

| Sıcak aşama medyanı | 4 thread (sn) | 6 thread (sn) |
| --- | ---: | ---: |
{table}

- **Darboğaz:** 4 thread ile sıcak işlerde Transformer {min(transformer):.2f}–{max(transformer):.2f} sn; hacimden ağ çıkarma ve görüntü kodlamadan daha büyük. Detokenize, diğer forward gideri, export/doğrulama, alt süreç başlatma/IPC ve HTTP artığı JSON'da ayrı. Süreler birbirine eklenmiş iç içe ölçümler değil; 5 sözleşme testi örtüşmeyi veya eksik ölçümü reddeder.
- **Toplam:** Üçer isteğin HTTP başlığına kadar süreleri sıra 1'de {a1:.2f} → {b1:.2f} sn (%{changes[0]:.1f}), ters sırada {a2:.2f} → {b2:.2f} sn (%{changes[1]:.1f}). Sadece iki eşleştirme, canlı ölçeklenme ya da ortalama kullanıcı süresi değil. Canlı kuyruk/Kaggle, RAM/4 GiB kotası ve aynı anda birden fazla kullanıcı ölçülmedi.
- **Test ve görsel:** Girdi sırasındaki üç çıktı her kolda önceki exact SHA'larla eşleşti; 12 gerçek GLB Khronos 0 hata ve uyarı. Okçu gerçek R70.34 Chromium editöründe beş açı ve beş klip, animasyonlu GLB yeniden indirmede bit eşit, demlik statik. Geometri/renk, ince yan görünüm ve demlik yüzey kalitesi değişmedi.
- **Karar:** {verdict} Canlı, Astra ve diğer proje dalları değişmedi. F01 açık; F02 yok. Sonraki adım: Transformer içinde öz-dikkat, çapraz dikkat ve ileri besleme sürelerini örnekle; varsayılanı bozmadan bütçeye göre ölçümlü seçenek geliştir.
"""
(root/"report.md").write_text(text,encoding="utf-8")
(root/"profile-summary.json").write_text(json.dumps({"totals_s":dict(zip(tags,(a1,b1,b2,a2),strict=True)),
   "pair_gains_pct":changes,"kept_as_local_candidate":min(changes)>=5,
   "baseline_warm_transformer_s_range":[min(transformer),max(transformer)]},indent=2)+"\n")
