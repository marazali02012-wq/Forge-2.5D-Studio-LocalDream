# F01: aynı büste farklı tek fotoğraf

[The Met, Cosimo I büstü](https://www.metmuseum.org/art/collection/search/207699), Wrightsman Fund, 1987. [CC0](https://www.metmuseum.org/policies/image-resources). Önceki [şekil deneyi](../shape-reference-lab/README.md) ile aynı çevrimdışı HTTP CPU kurulumu, 128 çözünürlük ve sabit model. Önceki kanıt paketinden `bust.glb`, dört `bust-*.jpg` fotoğraf ve `manifest.json` dosyasını `reused/` altına al. Eski GLB aynen kalır; önceki giriş yeniden üretilmez.

```sh
python rear_http.py --api pinned/studio/cloud-ai/private_api.py --sources reused --out outputs
python test_depth.py
python depth_rear.py . > depth.json
node rear_validate.mjs . > validation.json
```

Önceki düzeltilmemiş gerçek GLB ve üç yeni GLB için `../shape-reference-lab/render_shape.py` ile standart 5 Blender açısı. Etiketler `prior_front`, `near_front`, `side`, `rear_control`. `board.py` aynı adlı render klasörlerinden kanıtı dizer. Derinlik ön/arka en yakın yüzey örneklemesi ve ±15° duyarlılık taraması kontrollü mesh ölçümüdür; müze çekimleri kalibre değildir.
