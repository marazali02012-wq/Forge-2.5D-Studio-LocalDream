# H08–H10: fiziksel GPU, yerel motor adaptörü ve ölçülmüş CPU kapasitesi

## H08: fiziksel test açık
Bu makinede CUDA destekli PyTorch ve görünür NVIDIA aygıtı yok; bağlı tek bilgisayar bulut Linux ortamı. Daha önce enjekte edilen CUDA hatasında gerçek CPU GLB üretildi fakat fiziksel GPU kesilmedi. Bu dosya GPU kurulum veya kesinti onayı değildir.

## H09: bağımsız, isteğe bağlı Hunyuan3D-2 şekil adaptörü
Varsayılan yerel TripoSR CPU/auto değişmedi. Hunyuan şekil adayı yalnız açık seçim, kullanıcının seçtiği yerel CUDA Python, yerel ağırlık/konfigürasyon ve önceden kesilmiş şeffaf PNG/WebP ister. `--engine-assets` altında `hunyuan3d-dit-v2-0/config.yaml` ve `model.fp16.safetensors` olmalı. İşçi IP ağ erişimini Linux seccomp ile kapatır. Ağırlık indirme veya dış üretim API'si yok. Bu aşama yalnız çıkıntılı gerçek mesh kontratını doğrular, doku üretmez. Devreye almadan önce modelin lisans koşullarını ve sağlanan yerel paket sürümlerini doğrula.

```bash
python3 forge-runtime/manager.py --runtime ./forge-runtime \
  --engine hunyuan-shape --engine-assets ./yerel-hunyuan --gpu-python /path/to/cuda/python \
  --image ./seffaf.png --output ./hunyuan-sonuc
```

Üç adaptör sözleşme testi ve eksik varlıkta gerçek komut reddi geçti. **Hunyuan çıkarımı ve kalite kazanımı doğrulanmadı**: yerel ağırlıklar ve CUDA yok. Hazır mesh, harici GPU alanı veya stok motorla eşdeğer gibi gösterilmedi. [Resmî Hunyuan şekil örneği](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/examples/shape_gen.py) · [Yerel model çözümleme](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/hy3dgen/shapegen/utils.py).

## H10: bu makinedeki ölçüm
Kaynaklar CC0 Met [çaydanlık](https://www.metmuseum.org/art/collection/search/14358), [kaplumbağa](https://www.metmuseum.org/art/collection/search/54293), [kedi](https://www.metmuseum.org/art/collection/search/191965), [sürahi](https://www.metmuseum.org/art/collection/search/14494). Dört ayrı sahip eşzamanlı gönderir; tek yerel işçi sırayla dört gerçek GLB üretir. İşçi 4 CPU iş parçacığı (9 mantıksal CPU erişimi). Çıktı süreleri yalnız bu bulut Linux bilgisayarı ve bu girdiler için geçerlidir; gerçek çoklu GPU ve halka açık kapasite ölçümü değildir.

**Gerçek ölçüm:** 4/4 GLB başarılı, tek worker, toplam **99,26 saniye**. İş bazında **28,75 / 22,10 / 25,46 / 22,92 saniye**; sıra kabulü eşzamanlı, üretim sıralı. Khronos 4/4 dosyada 0 hata, 0 uyarı. Kaplumbağa ve çaydanlık önceki GLB'lerle birebir; kedi ve sürahi beş yeni Blender açısından incelendi, ince dokular/kabartmalar hâlâ zayıf. Örnek PSS kaydı alt süreçleri güvenilir yakalamadı, bu çalışmadan RAM kapasitesi çıkarılmaz.

## Paket
ZIP içindeki `pkg/README.md` CPU kurulumu, `evidence/h06/README.md` yerel tarayıcı, `evidence/h07/README.md` yerel sıra ve bu rapor H08–H10 içindir. Model ağırlıkları dahil değildir; ilk kurulum doğrulayarak indirir veya yerel varlıkları kullanır. H10 **yerel CPU için ölçüm ve paket tamam**. CUDA ve fiziksel geçiş (H08), gerçek Hunyuan (H09), kullanıcı cihazı ve halka açık ölçek açık. Canlı/Dot dalı değişmedi.

[Özel Drive kurulum ve yük paketi](https://drive.google.com/file/d/1MHR0tqpa8zvu-FKg8rFmNzdqWstmMU8c/view); geri indirilmiş SHA-256 `5a1831709a4975a30f4716f26485174e19b5cb84ef92378425f59ecac1a4e5c9`.
