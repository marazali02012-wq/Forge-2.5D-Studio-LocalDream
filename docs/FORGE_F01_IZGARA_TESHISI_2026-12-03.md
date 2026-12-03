# Forge F01: 128 ızgarada kaybolan ince yüzeyler

**Kök neden kısmen ölçüldü: ızgara konumu etkiliyor.** Yarım hücre kaydırma flamingoda bazı boşlukları kapattı ama evde ayrık geometriyi artırdı. Genel ayar yapılmadı.

Flamingo ve evin gerçek stok GLB'leri tekrar üretildi, ikisi de arşiv SHA-256 ile birebir. Aynı model, %85 kadraj, 128, seviye 25. Her birinde aynı gerçek sahne kodu; yarım hücre +X/+Y/+Z (dünya uzayında her eksen +0,0068504), örnekleme ve çıktı köşe dönüşümüyle aynı fiziksel koordinat, aday sınırları eşik altında. Görseller aynı kamerada, (0/90/180°), nötr geometri. Ölçümden önce native alt silüette bulunan ama stokta bir piksel toleransla eksik olan ışınlar sabitlendi.

- Flamingonun 79 eksik ışınında 769 aralık örneği ile 62 ışında yaklaşık tepe >25. Bunların 23'ünde tepe çevresindeki sekiz stok ızgara köşesinin tümü ≤25; aynı noktaya komşu kaydırılmış hücrede 23/23 en az bir köşe >25. Kontrol için 240 stokta görünen ışında bu yerel durum 0/240. 17 eksik ışında örneklenen tepe de >25 değildi. En yüksek değer başka bir derinlikte de bulunabilir; native görüntü ışın boyunca yoğunluğu biriktirir. Bu metodoloji kayıpların tamamını ya da gerçek derinliği kanıtlamaz.
- Yarım hücre ile flamingo alt-native silüet kapsaması üç açıda %89,7→94,2, %92,7→97,8 ve %88,7→92,5. Önceden eksik 79 pikselin 69'una aday erişti, ama 33 daha önce kapsanan piksel kayboldu. Bileşen 13→11, ana ağın alt sınırı −0,368→−0,419; gözle bazı kopukluklar azaldı ancak tamamı bağlanmadı.
- Ev kontrolünde bileşen 4→17; 180° silüet kesişimi %97,03→96,11. Yeni ayrık ufak parçalar nedeniyle bütün sahneyi kaydırma reddedildi. Dört GLB kapalı, ≤12.491 köşe, ≤24.962 üçgen, ≤650.588 bayt. Gerçek R70.34 editörde 4/4 açma/ihraç ve Khronos 8×0/0. Renk, üretim varsayılanı ve canlı değişmedi.

- [Gerçek GLB, örnekleme maskeleri ve görseller](https://drive.google.com/file/d/1RRDbXzp7TlChxwywEV8IL1lkOPIlhreU/view), SHA-256 `ba805770ab88b22786c4519dea129c9f6b013a7330366823a537eedb9d9a0050`.
- [Kaynak ve ölçümler](https://drive.google.com/file/d/13JKDIYGIczLMZTn47wR-JJ9h1-DwYRk0/view), SHA-256 `14a0bcdec7ac645693d2e7d589f376d8fe5ea39d0ed1016137999716e933c281`.
- [Tekrar koşma ve deney sınırı](../verification/f01/grid-phase-lab/RUN.md).

F01 açık. Sırada yalnız gerçek alanın desteklediği ince bölgelerde sınırlı yeniden örnekleme denenebilir; olmayan yüzeyler mekanik köprüyle birleştirilmeyecek ve kalın yerlerin stok ağı korunacak.
