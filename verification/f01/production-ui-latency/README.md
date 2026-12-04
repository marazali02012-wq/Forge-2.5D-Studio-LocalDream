# F01: Üretim ekranı ve 2–4 saat metni

Canlı kaynak 344c4cbcd8fa27a2f45adc997d7ddee6a535a260; Worker'ın
`submitted` ve `running` metinlerinde aynı 2–4 saat sabit metni var.
İş veya kuyruk hesabından gelmiyor. Önceki
[gerçek animasyonlu karakter testi](https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream/actions/runs/47040706557)
iş kabulünden sonra GLB tesliminde **236,49 sn** ölçtü.
Bu, statik bir iş için genel süre garantisi veya yeni hızlanma değildir.

Bu deney, sabit süreyi kaldırır; yeni ekranda aşama ve yalnız bu
denemede kronometreyle geçen süre ayrı gösterilir. Model türünün
ne yaptığı açıklanır; görsel girdi koşulları görünür, hesapla
üretimde erişim ayarları gizlenir. Yatay görünümde üretim düğmeleri
ve dosya alanı birbirini örtmez. Canlı backend, sıra ve kimlik
doğrulama mantığı değiştirilmedi, yayın yapılmadı.

Test: yerel Worker regresyonunda 31 başarılı kontrol. Gerçek
R70.34 tarayıcı arayüzü, 412×915 ve 800×360 hesap modu,
667×375 yönetici boyutu, hesap ve yönetici akışı işledi;
yanlış anahtar 401, hazır gerçek örnek GLB 58.498 üçgenle
editöre açıldı, dokulu dosya indirmesi sağlama toplamıyla
doğrulandı. Testte Kaggle ve Supabase taklit servislerdir;
üretim ve fiziksel Android hız testi değildir. Eski mesajın
uyumlu sadeleştirilmesi ve geçen süre görünümü test edildi.
