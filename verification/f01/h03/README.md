# F01-H03 — CPU/CUDA ortak üretim yöneticisi adayı
Tek CLI, aynı TripoSR algoritması ve sabit ağırlıklar. Varsayılan `auto` yerel sağlıklı CUDA varsa seçer, görünür/çalışır CUDA yoksa gerçek CPU yolunu kullanır. `--device cuda` doğrulanmış aygıt yoksa hatayla çıkar; GPU yapılmış gibi bir dosya üretmez. Dönüşüm, ağ engeli ve GLB doğrulaması aynı işçi içinde yürür. Hata sırasında geçici klasör genel sonuç olarak yayımlanmaz.

```bash
python3 pkg/runtime.py install --runtime ./forge-runtime --download-assets
python3 forge-runtime/manager.py --runtime ./forge-runtime --device auto --image resim.jpg --output sonuc
```

Ayrı, yerel ve uygun CUDA bağımlılıkları kurulu bir Python için `--gpu-python /path/to/python` verilebilir; bu seçenek donanım veya sürücü kurmaz. NVIDIA CUDA üretimi gerçek donanımda bekliyor. Fiziksel GPU yokluğu kontrolü ve beş yönlendirme birim testi geçti. Mevcut bulutta `auto` seccomp ile ağ kapalı gerçek kaplumbağa GLB üretti; **12.524 üçgen**, H01 GLB SHA-256 birebir (önceki beş açı bu birebir dosyaya da uygulanır), Khronos 0 hata/0 uyarı. Zorunlu CUDA gerçek komutu dosya oluşturmadan reddedildi. CUDA üretimi pozitif test edilmedi; **H03 aday**, tam hibrit kabulü açık. H04 fiziksel CUDA işe başladıktan sonra hata/kota durumunda CPU'ya geçiş ayrı testtir; bu aday o durumu başarılı saymaz.

[Özel Drive adayı](https://drive.google.com/file/d/1TbDlgUAMR9Q7zvZgTopP09M-iV26UyCR/view), geri indirme SHA-256 `da2cfe762dc0a289b18c3ebef317e1f9d5659e52682cc55a779e682a57d76cdd`.
