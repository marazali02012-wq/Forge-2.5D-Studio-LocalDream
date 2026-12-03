# F01-H02: Donanım algılama
`python3 studio/local-hybrid/hardware.py --gpu-python /path/to/torch/python` veya pakette `python3 pkg/hardware.py`. Yalnız yerel envanter ve küçük cihaz iş yükü; üretim veya GPU kurulumu yapmaz. CPU affinity/erişilebilen cgroup kota ve bellek bilgilerini ayrı gösterir. CPU Torch, CUDA ve ROCm ayrıdır; başarısız veya zaman aşımına uğrayan GPU probe CPU adayı verir. CUDA adayı için gerçek küçük tensör işlemi gerekir; GPU modeli üretildi anlamına gelmez. ROCm yalnız tespit, üretim adayı değil.

Gerçek bulut bilgisayarda 9 mantıksal CPU erişimi, PyTorch 2.5.1+cpu ve görünür NVIDIA aygıt düğümü yok. Bu ortam cgroup kota/bellek dosyalarını göstermiyor, değer null. 4/4 birim testi (CUDA pozitif ve hatalı durumlar sentetik testtir); fiziksel GPU ve GPU çıkarımı doğrulanmadı. H03 ortak yönetici sırada.

[Drive paketi](https://drive.google.com/file/d/1pV1iIQbBGzAJC6xVLUP4JD6P4g-KRaSv/view), geri indirilen SHA-256 `484f38df6b1027805e152416287ca540d4382398c40cd653dc35296c1178e54c`.
