"""Build the report after both two-CPU runs verified the same pinned models."""
import json
from pathlib import Path

a=json.loads(Path("../memory-study-baseline-2cpu/memory.json").read_text())
b=json.loads(Path("../memory-study-mmap-2cpu/memory.json").read_text())
assert a["arm"]=="baseline" and b["arm"]=="mmap"
rows=[]
for label,x,y in zip(("Soğuk okçu","Sıcak demlik","Sıcak okçu"),a["jobs"],b["jobs"],strict=True):
    assert (x["sha256"],x["vertices"],x["triangles"])==(y["sha256"],y["vertices"],y["triangles"])
    rows.append((label,x["post_to_headers_s"],y["post_to_headers_s"],x["memory"]["peak_pss"]["pss_kib"]/1048576,y["memory"]["peak_pss"]["pss_kib"]/1048576))
p0=max(r[3] for r in rows);p1=max(r[4] for r in rows)
s0=sum(r[1] for r in rows);s1=sum(r[2] for r in rows)
pct=100*(1-p1/p0)
table="\n".join(f"| {name} | {old:.2f} | {new:.2f} | {mem0:.3f} | {mem1:.3f} |" for name,old,new,mem0,mem1 in rows)
Path("report-2cpu.md").write_text(f"""# Forge F01: iki mantıksal CPU üzerinde gerçek model üretimi

`taskset -c 0,1` ile API, üretim ve rig ağacı bu x86_64 makinede iki mantıksal CPU'ya sınırlandı; çıkarım iş parçacığı sayısı iki. Önce mmap adayı, ardından eski yükleyici çalıştı. Her koşu ayrı soğuk API ile başladı. Aynı okçu, demlik, okçu; 128 grid. Model dosyaları yerel diskte ve çekirdek önbelleği zorla sıfırlanmadı. Bu bir barındırma hizmetinin hız testi değildir.

| İş | Eski saniye | Aday saniye | Eski tepe PSS (GiB) | Aday tepe PSS (GiB) |
| --- | ---: | ---: | ---: | ---: |
{table}

İlk HTTP başlığına süreler; üç isteğin toplamı **{s0:.2f} → {s1:.2f} saniye**. En yüksek örneklenmiş PSS **{p0:.3f} → {p1:.3f} GiB** (%{pct:.1f} düşüş). Bu yalnız bir tekrar ve sıradan etkilenebilir; kalıcı uçtan uca hız kazanımı onaylanmadı. Ölçüm aralığı 180 ms, en uzun gözlenen aralık sırasıyla {a['max_sample_start_gap_s']*1000:.0f}/{b['max_sample_start_gap_s']*1000:.0f} ms. Örnekleme gerçek kısacık tepeyi veya tüm işletim sistemini ölçmez.

Çıktılar önceki dört iş parçacıklı referansla ve birbirleriyle byte-exact. Altı GLB Khronos 0 hata/uyarı; R70.34 gerçek editörde beş açı/beş klip, kayıpsız animasyonlu indirme ve statik demlik. İnce yan yüzey ve dalgalı demlik detayı değişmedi.

Bu ortamda cgroup bellek kontrol ağacı ve kullanılabilir kullanıcı systemd oturumu yok; 4 GiB sınırı uygulanmadı. İşlem adres alanı sınırını gerçek RAM kotası olarak kullanmadık. Canlı hizmete ve Astra'ya dokunulmadı, F01 açık. Sonraki yerel deney: yoğun grid sorgusunda kullanılmayan renk tamponunu oluşturmayıp yalnız köşelerin rengini üretmek; gerçek GLB ve süre değişimi olmadan kabul yok.
""",encoding="utf-8")
print(s0,s1,p0,p1,pct)
