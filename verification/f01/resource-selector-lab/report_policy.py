import json
from pathlib import Path

p=Path(__file__).resolve().parent
data={k:json.loads((p/k/"selector.json").read_text()) for k in ("default","two-cpu","unknown-budget")}
assert [x["chosen"]["threads"] for x in data.values()]==[4,2,4]
assert all(x["chosen"]["loader"]=="stock" for x in data.values())
for i in (0,1):
    assert len({x["jobs"][i]["sha256"] for x in data.values()})==1
for d in data.values():
    assert d["actual_os_budget"]["cpu_quota_threads"] is None
    assert d["actual_os_budget"]["ram_ceiling"] is None
    assert all(x["threads"]==d["chosen"]["threads"] for x in d["worker"])
labels={"default":"Varsayılan","two-cpu":"Gerçek 2 CPU affinity, deneme isteği","unknown-budget":"Normal affinity, deneme isteği"}
table="\n".join(f"| {labels[k]} | {d['actual_os_budget']['affinity']} | {d['chosen']['threads']} | {d['chosen']['loader']} |" for k,d in data.items())
(p/"report.md").write_text(f"""# Forge F01: CPU/RAM bütçesi bilinmiyorsa hızlı ayar açılmaz

| Yerel koşu | İşletim sisteminin erişilebilir CPU sayısı | Worker gerçek CPU iş parçacığı | Ağırlık yükleyici |
| --- | ---: | ---: | --- |
{table}

Her koşuda iki gerçek HTTP üretimi: animasyonlu okçu (26 kemik, 5 klip) ve statik demlik. Altı GLB SHA-256 girdi bazında ve önceki gerçek referansla birebir; Khronos 0 hata/uyarı. Gerçek R70.34 Chromium editöründe beş açı/klip, statik demlik ve animasyonlu indirme aynı. Yan profil veya yüzey kusuru çözülmedi.

**Gerçek ortam:** Linux cgroup v2 üyelik satırı var ama kullanılabilir CPU/RAM sınırı bağlaması yok. Bu yüzden hiçbir koşuda 6 iş parçacığı veya mmap açılmadı. İki CPU sınırı `taskset` ile gerçek CPU affinity, 4 GiB bellek veya iki vCPU kota testi değil. Ayrı karar kontrolünde operatör bayrağı varsayılsa bile okunamayan gerçek CPU kotası 4/stok seçti; bu işlem 6 thread sunucusu başlatmadı. 11 kontrollü test: üst/alt grup, hatalı süre, kesirli CPU, düşük/okunamayan bellek, gölgelenmiş mount, çelişen üyelik, opt-in kapalı ve uyumlu görünür hiyerarşi. Kontrollü pozitif seçim gerçek hedefte açıldı sayılmaz. [Linux cgroup v2 kılavuzu](https://docs.kernel.org/admin-guide/cgroup-v2.html) kaynak kuralı.

**Karar:** Standart yol korunur. 6 thread + mmap bir önceki testte yerel aday; ancak kapsamı doğrulanmış kaynak sınırı ve ayrı gerçek kota testi olmadan dağıtım yok. Canlı ve Astra dalları değişmedi. F01 açık, F02 bekler. Erişilebilir sonraki F01 işi: lisansı doğrulanmış yeni görsellerde yan/arka hacim ve ayrıntı başlangıç kalitesini ölç.
""")
