# F01: görsel kalite pilotu, 45/50 kabul hedefi

**Son kullanıcı kararı (3 Aralık): hızdan önce benzerlik ve görsel kullanılabilirlik.** 50 farklı görselden en az 45 PASS hedefi. Deney dalı dışında yazma yok. F01 kapanmadan F02 yok. [Kabul kuralları ve aday defteri](../verification/f01/visual-quality-pilot/QUALITY_GATE.md). İlk iki girdi denendi, iki görsel FAIL, sıfır kabul. 50'lik giriş setinin kalanı henüz sabitlenmedi. Aynı girdi birden fazla çözünürlükte çalıştırılınca tekrar sayılmaz. Teknik GLB açılması görsel PASS değildir.

Met CC0 [A Young Warrior](https://www.metmuseum.org/art/collection/search/197033) ve [Mercury](https://www.metmuseum.org/art/collection/search/205648); kaynak, API lisansı ve SHA ayrı. Aynı 3D sahne kodu, mask/ön işleme, 25 eşik, CPU 128 ve ayrı laboratuvarda 160. 10 native, 20 gerçek mesh renderı (ön yönüne yakın, arka, sağ, sol, çapraz). Aynı renk gösterimiyle karşılaştırma; görsel fotoğraf kalibrasyonu veya görünmeyen yüzeyin doğruluğu iddiası yok.

| Nesne | İlk görünen kayıp | 128 → 160 üçgen | Sonuç |
|---|---|---:|---|
| Savaşçı | Zırh kabartması ve el ayrıntısı maskede seçiliyor, native görünümde silik; meshde yüzde/zırhta ayrıntı geri gelmiyor | 14.810 → 23.876 | Teknik PASS, görsel FAIL |
| Mercury | Yukarıdaki parmaklar ve asa kıvrımları maskede mevcut, native görünümden itibaren birleşik/yumuşak, 160'da da ayrılmıyor | 7.210 → 11.604 | Teknik PASS, görsel FAIL |

160 çözünürlükte fiziksel modelin önemli detayları geri gelmedi; bileşen sayısı 1→2 ve 1→3, boyut 386.336→622.128 ve 188.808→303.164 bayt. Stok ayar korundu. Dört gerçek GLB editöre girdi, ihraçlar dahil sekiz Khronos 0 hata/0 uyarı. Hepsi vertex-color statik; UV/doku bu tur test edilmedi, henüz kalite kazanımı olarak sayılmıyor. Kılıç içeren yeni girdi gerekli; Mercury'nin asası kılıç testi değil. Yüzdeki, parmak ve kabartmadaki kayıp yalnız arka plan maskesi/dışa aktarma hatası değil; native model görüntüsünde de gözüküyor.

**Astra salt okunur:** `aa3bc0c8618dc8e811dbf1298733c85569581b54` görüntüleme kuyruğunda beş klip bekleme ve iki animasyon karesi bekleyip ekran alma. Aynı yöntemi bizim değişmemiş R70.34 editör ve önceki proje okçusunda yerel denedim: 5/5 oynatılabilir klibin orta karesi yakalandı, beş kare SHA farklı, JS hatası ve dış istek 0. Yalnız QA tekniği doğrulandı; yerel bir statik kalite artışı, tüm animasyon döngüsü kabulü veya canlı sonuç değil.

**ALT3:** [TripoSG](https://github.com/VAST-AI-Research/TripoSG) geometri + TripoSR renk mevcut proje yolunda ilk gerçek kıyas adayı. [TRELLIS.2](https://github.com/microsoft/TRELLIS.2) geometri ve malzeme adayı, GPU gereksinimi var. [OpenLRM](https://github.com/3DTopia/OpenLRM) üçüncü aday, bağımlılık lisansları ayrı. [Model ve ortam denetimi](../verification/f01/visual-quality-pilot/ALT_ENGINES.md): yeni iki fotoğrafta alternatif motor çıkarımı henüz yok; TripoSG büyük ağırlıklar ~7,95 GB, bu CPU ortamında hazır cache/NVIDIA yok. Ücretli hizmet açılmadı. Sıradaki aynı iki fotoğrafla açık kaynak motor karşılaştırması, altyapı bulunabiliyorsa. Aksi halde ham hacimde mevcut desenleri UV'ye aktaracak yerel deney, yüz/parmak geometrisini doku ile kapatılmış sayma. Fiziksel Android ve F01 açık.

- [Görseller, GLB ve pilot kayıt](https://drive.google.com/file/d/1GexlSg_VVW1Z4H6VZPvbcA5smT-3A4te/view), SHA-256 `e4e1b248a80bcf7cd7b6674d22b063bf19e262cfa7819e179a59e998d066ba5d`.
- [Kaynak ve ölçümler](https://drive.google.com/file/d/1O5OJ4VJXExKWNZVGjXVdTi9UuLdicAki/view), SHA-256 `3730fd3d1c0a2b1c168067e52a7313565cfc074b849c91ae95a34745459a60d3`.
