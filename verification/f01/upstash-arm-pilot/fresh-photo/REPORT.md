# Forge Studio F01 · Yeni fotoğraf → yeni GLB kabulü

**Yerel TLS Chromium + gerçek TripoSR CPU:** İki bağımsız fotoğraf yüklemesi, iki farklı model dosyası. Ana Render sayfası bu sürümle değiştirilmedi. Fiziksel Android ve sağlayıcı uyanması bu testin kapsamı değildir.

- Kök neden: P02 çevrimdışı paketi hazır modeli açıyordu; canlı R70.34, üretim yönlendirmesi olmadan statik kalıyor. Ayrı pilotun 5 MiB sınırı ayrıca gerçek telefon JPEG'ini reddetti.
- F01 üretim ekranı boş model alanıyla başlar; hazır model veya hazır GLB bağlantısı yüklemez. Kök sayfanın HTML SHA-256 değeri birebir korundu: `1408ee749aba12de378078d47395bcbfd2803f28015e7b39bb5c7dbc09b63516`.
- Büyük JPEG istemcide EXIF uygulanarak en çok 2048 piksele küçültülür. Orijinal diskte değiştirilmez; JPEG seçim üst sınırı 20 MiB, sunucu sınırı 5 MiB korunur. Diğer iki biçimin sınırı değişmedi. JPEG hazırlığı ölçülen üretim süresine değil, fotoğraf seçimine dahildir.
- Bu HTTPS pilotu dosyayı ancak yanıtın SHA-256 değeri kendi hesapladığıyla aynıdır ve GLB editörde ayrıştırılırsa indirilebilir yapar. Bilerek yanlış SHA başlığı döndürülen gerçek yanıt HTTP 200 olsa da indirme düğmesi açılmadı.

| Test fotoğrafı | Seçilen → yüklenen (bayt) | Üret ve indir | Gerçek GLB |
| --- | ---: | ---: | --- |
| Kamera JPEG / 393 px | 5944816 → 920391 | 20.227 sn | 563676 bayt, 21628 üçgen |
| Flamingo PNG / 320 px | 93420 → 93420 | 20.732 sn | 280836 bayt, 10728 üçgen |

- İki HTTP 200, iki ayrı GLB SHA-256, editörde ikisi açıldı; Khronos hata/uyarı 0/0. [Makine kaydı](browser-result.json). 42 Python regresyonu ve iki Node sözdizimi kontrolü geçti.
- [Saha fotoğrafı yükleme ekranı](phone-0.jpg) · [Flamingo yükleme ekranı](phone-1.jpg) · [Ön, yan ve arka](angles.jpg).
- Görsel denetim: Oyuncak silueti ve renkleri önde tanınabilir, yandan hacim şişkin ve arka sade. Flamingo ince bacakları kesik ve alt gövde biçimi bozulmuş. Bu teknik üretim kabulüdür; görsel kalite kabulü değildir.
- Test girdileri: [TripoSR'un sabit sürüm örnekleri](https://github.com/VAST-AI-Research/TripoSR/tree/107cefdc244c39106fa830359024f6a2f1c78871/examples), `captured.jpeg` ve `flamingo.png`. Kullanıcı fotoğrafı veya teslim edilmiş hazır bir GLB kullanılmadı.
- Tekrar: `python -m unittest discover -s studio/direct-cpu -p 'test_*.py'`. Gerçek kabul için [yerel TLS fixture](../../../../studio/direct-cpu/local_tls_fresh_photo_fixture.py) + [Chromium kabulü](../../../../studio/direct-cpu/browser_fresh_photo_acceptance.cjs); özel çalışma dizini, doğrulanmış yerel TripoSR CPU, Playwright ve Khronos Validator gerekir. TLS eşleşen sertifika iziyle, test hostu Chromium'da yalnız loopback'e eşlenir.
- Canlı sürüm için yayın engeli: boşta ilk dış üretim ve sonra ana site üzerinden yeni bir fotoğraf yüklemesi kanıtlanacak. Test servisi HTTPS üzerinden daha önce çalıştı; bu iki koşunun süreleri ana sitenin performansı değildir.
