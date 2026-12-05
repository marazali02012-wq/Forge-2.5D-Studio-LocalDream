# F01 · Sürekli CPU işçisi ve yeniden bağlanma

Kök neden: önceki outbound işçi tek iş/sona eren terminal için tasarlanmıştı. Yeni servis modu tek etkin iş kuralıyla sonraki işleri alabiliyor. Ağ kesilirse yeniden bağlanır, teyitsiz sonucu tekrar göndermez. Reddedilen yetkide durur. Tek işlik telefon test modu değişmedi.

- Yeniden başlatmayı gerçek iki TripoSR işiyle sınadık: güvenilen yerel TLS + mevcut relay + yerel test gözetmeni. İlk GLB 51,669 sn. İlk iş bitince işçi süreci SIGKILL ile durduruldu. Gözetmen farklı PID ile işçiyi yeniden açtı, 2,043 sn'de bağlantı kuruldu, farklı fotoğrafın ikinci GLB'si 22,594 sn'de geldi.
- [Ölçüm ve SHA-256](result.json) · [Khronos 0/0 ve üçgen sayıları](khronos.json) · [Forge editöründe üç açı](visual.jpg). İlk karakterin silueti okunuyor; flamingoda ince bacaklar kesik. Bu servis devamlılığı testidir, model kalitesi onayı değildir.
- 47 Python regresyonu geçti. Kimlik doğrulama, model varlıklarının ön denetimi ve kontrollü otomatik başlatma için unit hazır. Bu ortamda systemd PID 1 değil ve /run/systemd salt okunur olduğu için yerel gerçek systemd/VM reboot kabulü yapılamadı; Docker da kurulu değildi.
- [Kurulum adayı](../../../../studio/direct-cpu/worker-service/README.md). Render Free 512 MB; Upstash Free beş CPU saati/ay ve boşta duraklama; mevcut Hugging Face CPU Basic iş akışının son koşusu başarısız (46999163257). Oracle Always Free A1 2 OCPU/12 GB uygun bir aday ama bağlı ve tahsis edilmiş sunucu yok, boşta geri alınabilir. Ücret açılmadı.
- Ana yayın, test rölesi ve mevcut ARM sağlayıcısı bu değişiklikle dağıtılmadı/değiştirilmedi. Kalıcı host yetkisi, host reboot, ilk istekten gerçek canlı GLB ve fiziksel Android açık.
