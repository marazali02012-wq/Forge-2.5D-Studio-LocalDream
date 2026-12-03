# F01-H07: ani yerel süreç kesintisinden sonra kuyruk

**Kök neden:** Yalnız sunucu sürecindeki kilit, sunucu SIGKILL ile kapanınca
serbest kalıyordu. Ayrı oturumda çalışan çıkarım ilişkili kilidi tutmuyordu.
SQLite'ta `running` satırı, yeni işçiyi eski duvar saati eşiğine kadar
bekletebiliyor; eski işçi yaşasa bile yeni işin güvenliği saate bağlıydı.

**Onarım:** Yerel denetçi alt süreç, sunucu ile aynı dosya kilidinin açık
tanımlayıcısını devralır. Çıkarım bitene ya da son tarihte kendi işlem grubu
durdurulana dek ikinci işçi üretim başlatmaz. Yeni sahip kilidi aldığında
yalnız bitirilemeden kalan `running` satırlarını açıkça başarısız işaretler;
bekleyenleri ve teslim edilmiş GLB dosyalarını değiştirmez. Yarım GLB teslim
edilmez veya otomatik tekrar kuyruğa alınmaz. Özel çalışma dizini temizlenir.
Tahsis edilmiş çalışma dizinine kullanıcı dosyası koyma. Güncellemeden önce
eski çalışan servisi normal kapat. Canlı değişiklik yok.

**Sınır:** Yerel Linux süreci, tek işçi, CPU. Fiziksel güç kesintisi, dosya
sistemi/disk arızası, fiziksel NVIDIA kesintisi, Android ve canlı servis
doğrulanmadı. Termal veya disk dayanıklılığı garantisi yok.

## Yeniden çalıştırma

`pkg` altında `python3 -m unittest discover`. İzole uçtan uca test, yalnız
kendisinin açtığı yerel servis sürecini durdurur:

```bash
node pkg/browser_recovery_e2e.cjs /path/to/chromium ./forge-runtime \
  ./teapot.jpg ./turtle.jpg ./evidence-dir
```

Kanıt dizini yeni/boş olmalı. Yerel Playwright, Chromium ve Khronos
gltf-validator gerekir. Met CC0 kaynakları: [çaydanlık](https://www.metmuseum.org/art/collection/search/14358)
ve [kaplumbağa](https://www.metmuseum.org/art/collection/search/54293).

## Doğrulanmış sonuç

32/32 Python testi; ayrıca bekleyen denetçinin zaman aşımı testi geçti.
Gerçek Chromium + TripoSR senaryosunda bitmiş bir çaydanlık, çalışan bir
iş ve sırada ikinci profilin kaplumbağası vardı. İzole sunucu SIGKILL aldı.
Yeniden açılışta eski işin kilidi korunurken sıra paralel başlamadı. Son
durum sırasıyla yarım iş başarısız, bekleyen ve eski tamamlanan hazır.
Yarım işe indirme yok (409), çapraz sahip 3/3 ret (404), dış HTTP 0.
Üç indirme Khronos 0/0; çaydanlık kesintiden önce ve sonra birebir, yeni
kaplumbağa da referans SHA-256 ile birebir. Masaüstü ve 390 px tarayıcı
kareleri ve aynı GLB'nin beş açısı görsel olarak incelendi.

[Ham tarayıcı sonucu](results.json)
