# F01-H08: Süre sınırında kapanan GPU işçisinden CPU'ya dönüş

Kök neden: CUDA işçisi hata vermeden beklerse önceki sistem yalnız
toplam tarayıcı/kuyruk zaman aşımında işi durduruyor ve CPU'ya
geçecek fırsat bırakmıyordu. İsteğe bağlı işçi süresi ekledim; sıfır
veya ayarlanmamışsa eskisi gibi çalışır. Yalnız otomatik TripoSR'de
CUDA alt işleminin bu belirli zaman aşımı tek CPU denemesini
tetikler. Zorunlu CUDA, bir CPU işi veya başka bir zaman aşımı bu
geçişi başlatmaz. Dış toplam sınır ve güvenlik kuralları değişmedi.

Testte GPU'nun hazır olduğu taklit edildi, test işçisi gerçek bir
alt süreç olarak uyudu. İki saniyelik sınırda alt sürecin sonlandığı
ve işletim sistemi tarafından toplandığı, yarım çıktının
yayımlanmadığı ve ayrı gerçek ağsız CPU işinin geçerli GLB ürettiği
kontrol edildi. Bu fiziksel GPU arızası veya yeni GPU doğrulaması
değil. Üretim kalitesi ve F01 sırası değiştirilmedi.

62 Python testi geçti. Gerçek CPU işçisi bu denemede 45,69 saniye
sürdü; 19.700 üçgen, GLB SHA önceki doğrulanmış CPU referansıyla aynı.
Khronos 0 hata/0 uyarı. Blender'da ön, sağ, arka, sol ve çapraz
incelendi: şekil tanınabilir, önceki gövde ve kapak pürüzleri devam
ediyor. Üretim işçisinin Linux ağ engeli öz denetimi geçti.
