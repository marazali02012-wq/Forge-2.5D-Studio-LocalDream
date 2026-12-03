# F01-H01: bağımsız CPU kurulum ve gerçek üretim kanıtı
Aktif dalın çalışan TripoSR CPU motoru, sabit upstream kaynak ve doğrulanan ağırlıklarla bağımsız komut satırı kurulumuna taşındı. Mevcut hizmet, canlı dağıtım veya diğer Forge dalı değiştirilmedi.

| Test | Çaydanlık | Kaplumbağa |
|---|---:|---:|
| Kaynak | Met 14358, CC0 | Met 54293, CC0 |
| Kurulum | Hazır CPU Python ortamı, yeni bağımsız runtime | Temiz Python 3.12.16 venv; bağımlılıklar resmi dizinlerden kuruldu, pip check temiz |
| Gerçek çıktı | 23.276 üçgen, 11.642 köşe | 12.524 üçgen, 6.264 köşe |
| Üretim worker süresi | 48,20 sn | 48,14 sn |
| Khronos | 0 hata, 0 uyarı | 0 hata, 0 uyarı |

Her iki üretim sürecinde Linux seccomp IPv4/IPv6 soket açma karşı testi engellendi. İnternet üretim aşamasında gerekli değildi; ilk bağımlılık kurulumu internet kullandı. İlk hazırlama ve GPU süreleri ölçülmedi. `strace` bu ortamda ptrace izin vermedi; kanıt worker'ın yüklediği çekirdek kuralı ve soket karşı testidir. Dört CLI/sabit dosya sözleşme testi başarılı. Beş gerçek Blender açısı incelendi. Kaplumbağada kabuk ve ana silüet, çaydanlıkta kulp ve ağız okunur; tepe düğmesi ayrık ve renkler kaynak kadar canlı değil. Bu, görsel kalite hedefini kapatmaz. H01 CPU kurulum/üretim geçti, H02–H10 açık, fiziksel GPU kullanılmadı.

[Çaydanlık](https://www.metmuseum.org/art/collection/search/14358) · [Kaplumbağa](https://www.metmuseum.org/art/collection/search/54293). İki kaynak fotoğrafının özgün SHA-256 değerleri sabit manifestle eşleştirildi. Kurulum ZIP'i 1,67 GB ağırlığı içermez; doğrulanmış dosyalar install sırasında indirilir veya yerel varlık klasöründen alınır.

[Özel Drive kurulum paketi](https://drive.google.com/file/d/1ZtjfwXrjkpTaEswymYffgtR7Fgycb2uA/view), geri indirilen ZIP SHA-256 `993cbd16d417bf173a53e4608533b3ebb362a11480dc2fbd4c91faf4bcff1073`.
