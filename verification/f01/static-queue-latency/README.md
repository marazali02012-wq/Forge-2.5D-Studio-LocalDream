# F01 statik Kaggle kuyruğu ile üretimi ayır

Canlı iş 17. dakikada hâlâ GLB sunmuyordu. Eski Worker statik iş için
`QUEUED` (proto3'te eksik veya 0) ve `NEW_SCRIPT` durumunu `running`
olarak çeviriyordu. Dolayısıyla “model üretiyor” yazısı gerçekten
çıkarım başladığını kanıtlamaz. Üretim sayacı yalnız notebook'un çalıştığını
gösterse bile Python/bağımlılık kurulumunu, ağırlık indirmeyi, çıkarımı ve
son işlemi tek başına ayıramaz. Bu işin süre dağılımı henüz elde edilmedi.

Deney dalı: iki bekleme durumu artık kuyruğu, `RUNNING` çalışan oturumu
gösteriyor. Geri kuyruğa düşen/önceden yanlış etiketlenmiş iş aynı kimliği
koruyor; ikinci notebook açılmıyor.

İsteğe bağlı `FAST_STATIC_DELIVERY=1` yalnız atomik koordinatörle ve
sağlayıcı `COMPLETE` bildirdikten sonra mevcut rapor, mobil kalite kapısı
ve GLB bütünlük denetimini **aynı durum isteğinde** çalıştırır. Kapalı
varsayılanda ve koordinatörsüz durumda davranış değişmez. Normal 15 sn
tarayıcı aralığında en çok bir sonraki kontrolü bekletmez, motoru veya
kuyruğu hızlandırmaz. Dosya geç görünürse eski güvenli doğrulama tekrarına
kalır; bozuk dosya yayınlanmaz. Kalite kapısı veya kota gevşetilmedi.

- Yerel Worker regresyon: 32 başarılı senaryo. Yeni test eksik/0
  QUEUED, RUNNING, NEW_SCRIPT, tekrar sıra ve tamam durumlarını izledi;
  sadece tek notebook gönderimi.
- Ayrı 5 senaryo: açık/kapalı/koordinatörsüz, geç çıktı ve yanlış SHA.
  Hazır örnek GLB tesliminde SHA değişmedi. Kaggle test ikamesi,
  gerçek Kaggle hız ölçümü değildir.
- Gerçek R70.34 tarayıcı regresyonu: telefon boyutlarında hesap/anahtar
  yolları, gerçek örnek GLB içe alma ve dokulu GLB indirme.
- Gerçek yerel CPU hızı [ABBA deneyi](../static-speed-abba/README.md):
  TripoSR 23,51 sn medyan; TripoSG'nin bu makinede aynı sürede çalışacağı
  ya da aynı kalitede olduğu anlamına gelmez.
- Canlı Worker, üretim isteği ve fiziksel Android değişmedi.
