from pathlib import Path
from PIL import Image,ImageDraw
import sys
d=Path(sys.argv[1]);w,h=233,221;sheet=Image.new("RGB",(4*w,6*h+36),"#262838");dr=ImageDraw.Draw(sheet)
for i,x in enumerate(("Native TripoSR","Stock 128, level 25","Half-cell phase trial","Diagnostic mask (magenta = miss)")):dr.text((i*w+8,10),x,fill="white")
for j,(s,n) in enumerate((s,n) for s in ("flamingo","iso_house") for n in (0,1,2)):
 paths=[d/"reference"/s/f"{n}-native.png",d/s/f"{n}-stock.png",d/s/f"{n}-phase.png",d/s/f"{n}-probe-mask.png"]
 for i,p in enumerate(paths):
    x=i*w+8;y=j*h+31
    if p.exists():
        a=Image.open(p).convert("RGB").resize((213,192),Image.Resampling.NEAREST)
        sheet.paste(a,(x,y))
    else:dr.text((x,y+30),"No mesh: boundary guard",fill="white")
    dr.text((x,y+196),f"{s} {n*90} deg",fill="white")
sheet.save(d/"Forge_F01_Izgara_Teshis.jpg",quality=94)
