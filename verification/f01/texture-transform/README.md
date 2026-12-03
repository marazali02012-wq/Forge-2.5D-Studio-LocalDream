# F01: Düzenlenen dokulu GLB'yi kayıpsız dışa aktarma (tek statik nesne)
Önceki R70.34 deneyi dokulu orijinali yalnız açıp aynen indiriyordu. Bu aday konum (X/Y/Z), dik eksen yönü ve tekdüze ölçeği ayrı bir GLB'ye kaydeder. Nokta/ağ düzenleme, çoklu nesne, rig düzenleme ve doku boyama kapsam dışı. Özgün dosya ayrı indirilir. Canlı sürüme alınmadı.

- **Kırmızı test:** Önceki çalışan önizleme gerçek dosyayı açtı ama dönüştürme kontrolü yoktu. Yeni test doğru nedenle başarısız oldu (red.log).
- **2/2 gerçek model:** Dansçı ve aslan. Her ikisinde yer değiştirme (0,4/0,2/-0,1), 30° yön ve 1,25× ölçek gerçek tarayıcıda uygulandı. İndirilen çıktı farklı SHA'ya sahipti, dönüşüm matrisi bağımsız beklenen değerlerle eşleşti. Üçgen, köşe, UV ve gömülü JPEG'i taşıyan bütün BIN chunk SHA-256 aynı. Materyal, ağ, erişim ve UV/doku tanımları aynı. **2/2** düzenlenmiş model normal GLB girişinden yeniden açıldı ve doku gösterildi. İki çıktı da Khronos **0 hata, 0 uyarı**.
- **Görsel:** Her iki modelde beş açı öncesi ve sonrası. Renk/doku duruyor; şeklin ince ayrıntısı gelişmiş sayılmaz. Görüntüleyici otomatik kadrajladığı için konum ve ölçek ekran boyutundan değil, kaydedilen matristen doğrulandı.
- **Regresyon:** İki dokusuz düzenleme, iki dokulu orijinal indirme ve bozuk GLB reddi; çevrimdışı ağ isteği yok. 1 gerçek rig, 5 animasyon ve orijinal indirme aynı. Kapatınca indirme linki ve önizleme kaynağı temizlendi. Fiziksel Android/canlı test yapılmadı.

Stok görsel kalite hâlâ 4/26. F01 açık; sıra 27–28 ve geometri/ön plan ayrıntısı. Bu değişiklik bir kalite puanlama deneyi değildir.

[Deneme HTML'si, iki değiştirilmiş GLB ve gerçek testler](https://drive.google.com/file/d/1HSWksDUsLhHVHpDN6EfdEHc9o3PcnEs4/view). Özel Drive geri indirme ZIP SHA-256 `f0903a46588f5f8a4c2da97fb92d184236e5a06f1b443bc46ec6d5bae570bfee`. Önceki adayın kaynağı: [kayıpsız önizleme adayı](../texture-preview/README.md).
