# Forge F01: Gerçek CPU süreç ağacı bellek bütçesi

Aynı sabit API, 128 çözünürlük, dört CPU iş parçacığı ve aynı okçu → demlik → okçu HTTP dizisi. İki koşu arka arkaya, her biri ayrı API/soğuk çıkarım süreciyle başlatıldı. Ağırlıklar yerel diskteydi ve işletim sistemi önbelleği zorla temizlenmedi. API, kaynak izleyici, PyTorch alt işlemi ve iskelet süreci aynı örneklemde toplandı. Sonuç tek A/B çifti, üretim garantisi değil.

| İş | Eski tepe PSS | Aday tepe PSS | Eski / aday ilk HTTP başlığı |
| --- | ---: | ---: | ---: |
| İlk animasyonlu okçu, soğuk model | 3,659 GiB | 2,477 GiB | 27,88 / 28,00 sn |
| Statik demlik, sıcak model | 2,826 GiB | 2,863 GiB | 11,90 / 11,74 sn |
| Son animasyonlu okçu, sıcak model | 2,794 GiB | 2,836 GiB | 20,59 / 20,96 sn |

- **Kök neden:** Olağan ilk işte gözlenen 3,659 GiB PSS tepesinin 3,619 GiB'ı model alt işlemiydi, bu örnekte rig yoktu. İlk ve son rig örtüşmesinde tepe 2,394 / 2,612 GiB. Bu yüzden rig öncesi önbelleği boşaltmak ilk tepeyi çözmez ve sonraki işe yeniden yükleme ekler. İskelet veya çözünürlüğü düşürmek yerine [PyTorch'un dosyayı belleğe eşleyerek yükleme yaklaşımı](https://docs.pytorch.org/tutorials/recipes/recipes/module_load_state_dict_tips.html) ile yalnız ağırlık yükleyicisine dokunuldu.
- **Sonuç:** İlk isteğin örneklenmiş PSS tepesi %32,3 düştü; üç isteğin genel en yüksek PSS örneği 3,659 → 2,863 GiB (%21,8). Tüm dizi RSS tepesi 3,690 → 2,894 GiB. Sıcak işlerin PSS'i hafif yükseldi; en yüksek rig örtüşmesi 2,612 → 2,697 GiB; ilk uçtan uca istek hızlanmadı. Önceki 3,92 GiB alt işlem VmHWM ayrı bir testin RSS tepesidir, bu örneklenmiş PSS'le ölçü birimi olarak karıştırılmaz.
- **Yöntem:** Linux /proc/stat PPID ile yalnız kendi servis ağacı, smaps_rollup ile eşzamanlı yaklaşık ölçüm. Hedef aralık 180 ms, gözlenen en uzun başlangıç aralığı 237/268 ms; geç kapanan süreçte bir eksik örnek dışlandı. Kısa anlar kaçabilir. Cgroup, bağımsız sayfa önbelleği, diğer süreçler, servis yan işleri ve işletim sistemi dahil değildir. 4 GiB cihaz/sunucu kapasitesi onaylanmadı.
- **TEST ve görsel:** 7 Python testi; üç gerçek model çifti dosya baytı ve SHA-256 olarak aynı; 6 GLB Khronos'ta 0 hata/0 uyarı. Gerçek R70.34 Chromium editöründe 5 açı, 5 klip, bit eşit animasyonlu indirme ve statik demlik. Okçu yan görünüm hacmi ve demlik yüzey kusurları yerinde; kalite artışı iddiası yok.
- **Ücretsiz seçenekler:** [Render Free](https://render.com/docs/compute-plans) 512 MB, bu deneydeki üretim için bariz yetersiz. [Hugging Face CPU Basic](https://huggingface.co/docs/hub/spaces-overview) 16 GB / 2 vCPU; yeni Gradio/Docker Space için ücretli plan gerekir. [Oracle Always Free Ampere](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) kotalı Arm adayı; kapasite, paketlerin ARM uyumu ve kullanıcı erişimi doğrulanmadı. Hiçbiri açılmadı veya ücretlendirilmedi.
- **Karar:** Bellek adayı yalnız deney dalında saklanır; canlıya alınmadı. Sırada gerçek bellek sınırı altında yeniden üretim ve 2 CPU gecikme karşılaştırması. F01 açık, F02 yok.
