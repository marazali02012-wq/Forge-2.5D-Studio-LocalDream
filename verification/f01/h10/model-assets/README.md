# F01-H10: model dosyalarını SHA-256 ile hazırla

Forge'un CPU motoru için gereken dört dosyanın sürümleri, uzunlukları
ve SHA-256 değerleri sabittir. Hazırlayıcı her dosyayı geçici bir ada
yazar, uzunluk ve SHA-256 eşleşmeden asıl ada taşımaz. Yarım veya yanlış
dosya teslim edilmez. Önceden doğrulanmış dosyalar korunur; hatalı mevcut
dosya otomatik ezilmez. Böyle bir durumda yeni dizine hazırlamak güvenli yoldur.
Başlangıçta doğrulanmış bir klasör varsa ağ gerekmeyen kopyalama modu vardır.

```bash
# İlk kez, resmî kaynaklardan indir.
python3 pkg/prepare_assets.py --destination ./varliklar --download

# Veya eldeki aynı sürüm dosyaları ağsız içe aktar.
python3 pkg/prepare_assets.py --destination ./varliklar --from-directory ./eldeki-dosyalar

# Ağ ve değişiklik olmadan dört dosyayı denetle.
python3 pkg/prepare_assets.py --destination ./varliklar --verify-only
```

Sonraki üretim resmî kaynaklara istek göndermez. Model ağırlığı yaklaşık
1,68 GB ve kurulum ZIP'inin içinde değildir. Daha önce teslim edilen
çevrimdışı wheel paketi ile `pkg/launch.py --assets ./varliklar --wheelhouse ./wheelhouse`
kullanılır. Modeli bir kez hazırladıktan sonra internet gerekmez.
Fiziksel GPU veya Hunyuan çıkarımı bu aşamada doğrulanmadı.

## Doğrulanan sonuç

- Dört dosya resmî kaynaklardan bu oturumda indirildi: üç küçük dosya
  birinci komutta, 1.677.246.742 baytlık ağırlık ikinci komutta. Dört SHA-256
  tam eşleşti. Saklı modelden ayrı yerel içe aktarma da dört dosyada geçti.
- Aynı boyuttaki bozuk ayar dosyası reddedildi ve hedefte dosya oluşmadı.
  Kesik dosya testinden sonra yeniden deneme geçti; var olan hatalı dosya
  üzerine yazılmadı. 46 Python testi.
- SHA'sı aynı içe aktarılmış dosyalarla, ağ soketleri kapalı hazırlıktan
  sonra gerçek düşük RAM CPU GLB üretildi. 50,92 saniyelik işçi süresi;
  kaplumbağa GLB öncekiyle birebir, Khronos 0 hata/0 uyarı. Beş açısı incelendi.

[İndirilen varlıklar](full-official.json) · [Üretim kanıtı](production.json) · [Khronos](khronos.json)
