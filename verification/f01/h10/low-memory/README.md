# F01-H10: isteğe bağlı CPU düşük RAM yükleme

Amaç çıkarımı ya da GLB'yi değiştirmeden, TripoSR ağırlıklarının RAM'e
yüklenişini değiştirmek. Standart yöntem model ağırlıklarını kopyalıyor.
Aday, aynı doğrulanmış yerel ağırlık dosyasını PyTorch mmap ile açıyor
ve tensörleri ikinci kez kopyalamadan yerleştiriyor. Yalnız CPU için
ve açık seçimle çalışır; CUDA ve mevcut varsayılan değişmedi.

Önceki ayrı deney iş parçacığı ve yükleyiciyi birlikte değiştirmişti.
Bu karşılaştırmada aynı iki CC0 fotoğraf, aynı TripoSR ve ağırlıklar,
128 çözünürlük, 4 CPU iş parçacığı, tek kuyruk işçisi; değişen tek ayar
`FORGE_CPU_LOW_MEMORY`. Sıra stok → aday, üretim süreçleri ayrı; işletim
sistemi disk önbelleği temizlenmedi. Süreler bu makineye ve bu tura aittir.

## Kullanım

Yeni ZIP'ten yerel çalışma ortamını kurduktan sonra:

```bash
FORGE_CPU_LOW_MEMORY=1 python3 pkg/local_link.py --runtime ./forge-runtime \
  --queue-directory ./forge-local-queue
```

Değişkeni kaldırmak veya `0` yapmak standart yükleyiciye döndürür. Bu
ölçüm fiziksel kullanıcı bilgisayarı, Android, GPU ve gerçek 4 GiB RAM sınırı
testi değildir. Daha az süreç belleği, tek başına 4 GB sistem desteği demek değildir.

## Karşılaştırmayı tekrar çalıştır

Aynı iki JPEG'yi aynı sırayla ver. Her iki çıktı dizini önce boş olmalı:

```bash
FORGE_CPU_LOW_MEMORY=0 python3 pkg/benchmark_queue.py --runtime ./forge-runtime \
  --output lowmem-stock --threads 4 teapot.jpg turtle.jpg > lowmem-stock.json
FORGE_CPU_LOW_MEMORY=1 python3 pkg/benchmark_queue.py --runtime ./forge-runtime \
  --output lowmem-candidate --threads 4 teapot.jpg turtle.jpg > lowmem-candidate.json
node evidence/low-memory/verify_glb.cjs
```

Doğrulayıcı yerel `gltf-validator` paketini arar. GLB SHA-256 değerleri
önceki gerçek örneklerle karşılaştırılır.

## Sonuç

- Aynı ayarda örneklenen tepe PSS **4,02 → 3,00 GiB** (`4.217.190 → 3.148.919 KiB`),
  %25,3 azalma. Örneklenen RSS toplamı **4,04 → 3,02 GiB**. Ayrı Linux
  RUSAGE_CHILDREN tek süreç tepe değeri de düşüşü doğruladı.
- 278 stok ve 141 mmap tam bellek örneği; iki motor süreci her kolda görüldü.
- Süre 79,23 → 44,10 sn; tek sıra ve disk önbelleği kontrol edilmediğinden
  bunu genellenebilir hız kazancı sayma. Karar tekrarlanabilir RAM ve GLB
  bütünlüğüne dayanır: aday **isteğe bağlı**, stok varsayılan kalır.
- Dört üretim, her kaynak için stok/mmap ve önceki referans birebir aynı
  SHA-256, dört Khronos 0/0. Aynı GLB'nin beş açısı incelendi. 38 Python testi.

[Stok ölçümü](stock.json) · [Düşük RAM ölçümü](candidate.json) · [GLB kontrolü](khronos.json)
