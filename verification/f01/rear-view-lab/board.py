"""Arrange untouched evidence frames; all model views are Blender outputs."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

r=Path(__file__).parent
ink="#172435"
font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",17)
title=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",27)
cap=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",13)
canvas=Image.new("RGB",(1080,720),"#edf2f6")
d=ImageDraw.Draw(canvas)
d.text((20,12),"Forge Studio · Büstün arka oyuğu",font=title,fill=ink)
cards=[
 ("GERÇEK ARKA FOTOĞRAF","reused/bust-DP242106.jpg","Müze referansı (The Met, CC0)"),
 ("ESKİ ÖN GİRDİNİN ARKASI","views/prior_front/xminus.png","Görünmeyen yüz; eski GLB yeniden üretilmedi."),
 ("YENİ ÖN GİRDİNİN ARKASI","views/near_front/xminus.png","Görünmeyen yüz; oyuk geri gelmedi."),
 ("YAN GİRDİNİN ARKASI","views/side/xminus.png","Görünmeyen yüz; oyuk geri gelmedi."),
 ("ARKA GİRDİNİN GÖRÜNEN YÜZÜ","views/rear_control/xplus.png","Pozitif kontrol; arka fotoğraf modele verildi."),
 ("ARKA GİRDİNİN DİĞER YÜZÜ","views/rear_control/xminus.png","Görünmeyen ön taraf; tahmin.") ]
for i,(label,p,note) in enumerate(cards):
 x=10+(i%3)*357
 y=56+(i//3)*326
 d.rounded_rectangle((x,y,x+347,y+318),radius=8,fill="white")
 d.text((x+11,y+9),label,font=font,fill=ink)
 img=ImageOps.contain(Image.open(r/p).convert("RGBA"),(334,244))
 canvas.paste(img,(x+(347-img.width)//2,y+38),img)
 d.text((x+10,y+292),note,font=cap,fill=ink)
canvas.save(r/"Forge_Studio_Bust_Arka_Oyuk_Karsilastirma.jpg",quality=88)
