# Türkçe komut ve İngilizce önizleme

`public/translation-preview.html` doğrudan açılan, ağ ve betik kullanmayan
beş örneklik önizlemedir. Kaynak komut salt okunur, İngilizce taslak
düzenlenebilir. Seçilen dili ancak kullanıcı kopyalar ve üretim alanına
yapıştırır. Bu örnekler insan incelemesinden geçmesi gereken yazılı
eşleştirmelerdir, model ölçümü değildir. Şeffaflık veya başka bir nitelik
kaynakta yoksa çeviri onu eklemez.

## Yerel otomasyon adayı (varsayılan kapalı)

- [Helsinki-NLP OPUS-MT tr→en](https://huggingface.co/Helsinki-NLP/opus-mt-tr-en)
  Apache 2.0 olarak listeleniyor. Üst kaynak 307 MB PyTorch model dosyası
  yerine, upstream'den türetilmiş
  [Xenova ONNX dönüştürmesi](https://huggingface.co/Xenova/opus-mt-tr-en/commit/78247f41f354af036d24e6f0f8a3d02c6806f96e)
  değerlendirildi. Dağıtırken üst model lisansı ve atfını koru; dönüştürme
  deposu ayrı lisans metni belirtmiyor. Dağıtım için lisans beyanını teyit et.
- Tam ONNX deposunu değil, sabit revizyondan yalnız
  `onnx/encoder_model_quantized.onnx` (51,6 MB) ve
  `onnx/decoder_model_merged_quantized.onnx` (58,9 MB), model
  `config.json`, `tokenizer.json`, `tokenizer_config.json` ve varsa
  `generation_config.json` dosyalarını operatör önceden sağlar. Runtime
  ve dosya kurulumu ayrı disk/bellek ister; Android performansı ölçülmedi.
- `translate.mjs`, ayrı Node sürecinde sabit model klasöründen
  `@huggingface/transformers` (v3.8.1 hedef, henüz gerçek kurulum yok)
  ile CPU/q8 çalışmak için adaydır. Ağdan varsayılan indirme ve uzaktan
  model kapalı; hiçbir dış API veya uygulama sunucusu bağlantısı yok.
  İzin verilmiş işletmen hazırlığı olmadan model çekmez. Ağı tamamen
  kapalı bir testte doğrulamadan kullanıma açma.
- Çeviriyi önce yan yana göster ve kaynak metni koru. İngilizceyi asla
  sessizce üretim sağlayıcısına gönderme. İnsan onayı özellikle “yok”,
  “tek”, yön, sayılar, görünüş ve renk koşulları için şart.
- `node --test translate.test.mjs` yalnız sözleşme ve kapalı-varsayılan
  testidir. Gerçek ONNX üretimi, hız, çeviri doğruluğu ve fiziksel
  Android ölçümü yapılmadı. Herhangi bir ücretli servis çalıştırılmadı.
