import json
from pathlib import Path

d=Path(__file__).resolve().parent
data={f:json.loads((d/f/"profile.json").read_text()) for f in ("a1","b1","b2","a2")}
labels={"a1":"4 / stok, ilk","b1":"6 / mmap, ilk","b2":"6 / mmap, ikinci","a2":"4 / stok, ikinci"}
stats={}
refs=[j["sha256"] for j in data["a1"]["jobs"]]
for label, r in data.items():
    pairs=(r["threads"],r["loader"])
    assert pairs==((4,"stock") if label.startswith("a") else (6,"mmap"))
    j=r["jobs"]
    assert len(j)==3 and [v["sha256"] for v in j]==refs and all(v["exact_reference"] for v in j)
    assert r["affinity_count"]==data["a1"]["affinity_count"]
    stats[label]={"http_s":sum(v["post_to_headers_s"] for v in j),
      "cpu_s":sum(v["worker_cpu_s"] for v in j),
      "pss_gib":max(v["memory"]["peak_pss"]["pss_kib"] for v in j)/1048576,
      "rss_gib":max(v["memory"]["peak_rss"]["rss_kib"] for v in j)/1048576}
def drop(a,b,k):
    return (1-stats[b][k]/stats[a][k])*100
gain=[{k:drop(f"a{i}",f"b{i}",k) for k in ("http_s","cpu_s","pss_gib","rss_gib")} for i in (1,2)]
accepted=all(x["http_s"]>=5 and x["pss_gib"]>=10 for x in gain)
rows="\n".join(f"| {labels[k]} | {v['http_s']:.2f} | {v['cpu_s']:.2f} | {v['pss_gib']:.3f} | {v['rss_gib']:.3f} |" for k,v in stats.items())
decision=("İki hız/bellek eşiği de iki sırada geçildi: yalnız yerel aday korunur."
          if accepted else "Her iki eşte hız ve bellek eşiği geçilmedi; birleşik ayar varsayılan yapılmaz.")
text=f"""# Forge F01: 6 iş parçacığı ve mmap birlikte

Aynı iki gerçek görsel (okçu ve demlik), sabit 128, aynı CPU ve model dosyaları, dört ayrı soğuk HTTP süreci; her kolda üç üretim. Sıra 4/stok → 6/mmap → 6/mmap → 4/stok. {data['a1']['affinity_count']} mantıksal CPU'ya erişen x86_64 yerel ortam; model dosyaları önceden hash doğrulandı, işletim sistemi disk önbelleği zorla temizlenmedi.

| Koşu | İlk HTTP başlıklarına toplam sn | Model worker CPU-saniyesi | Süreç ağacı tepe PSS (GiB) | Tepe RSS (GiB) |
| --- | ---: | ---: | ---: | ---: |
{rows}

- **İki eş:** Duvar süresinde azalma %{gain[0]['http_s']:.1f} ve %{gain[1]['http_s']:.1f}; tepe PSS'te azalma %{gain[0]['pss_gib']:.1f} ve %{gain[1]['pss_gib']:.1f}. Model worker CPU maliyet farkı aday eksi eski: %{(-gain[0]['cpu_s']):+.1f} ve %{(-gain[1]['cpu_s']):+.1f}. Bu CPU-saniye ayrı API/rig süreçlerini içermez. Bellek API+worker+rig ve yardımcı süreçlerin eş zamanlı örneklenmiş değeri; tüm işletim sistemi ya da cgroup kotası değildir.
- **Doğrulama:** Dört ayrık zaman muhasebesi testi ve yanlış CPU/yükleyici eşleşmesini reddeden komut. On iki gerçek GLB önceki doğrulanmış referansa birebir, Khronos 0 hata/uyarı. R70.34 gerçek editör beş açı/beş klip, animasyonlu GLB indirince byte eşit, demlik statik. Önceki ince yan görünüm ve demlik yüzey kusurları değişmedi.
- **Karar:** {decision} Varsayılan 4 iş parçacığı + stok, Astra ve canlı sunucu değişmedi. Gerçek 4 GiB konteyner sınırı, uzaktaki CPU kotası, canlı süre ve çoklu kullanıcı açık. F01 açık, F02 bekler.
"""
(d/"report.md").write_text(text)
(d/"summary.json").write_text(json.dumps({"arms":stats,"pair_reductions_pct":gain,"keep_local":accepted},indent=2)+"\n")
