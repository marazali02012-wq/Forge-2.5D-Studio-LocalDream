from PIL import Image,ImageDraw
from pathlib import Path
import sys
d=Path(sys.argv[1]);w,h=235,244
out=Image.new("RGB",(4*w,6*h+35),"#222633");dr=ImageDraw.Draw(out)
dr.text((12,8),"TRIPOSR / same native rays, archive GLB vs linear COLOR_0 candidate",fill="white")
for row,(case,angle) in enumerate((s,a) for s in ("horse","bust") for a in (0,1,2)):
 for i,n in enumerate(("native","stock","decode","mask")):
    im=Image.open(d/case/f"{angle}-{n}.png").convert("RGB").resize((212,212),Image.Resampling.NEAREST)
    dx=i*w+11;dy=row*h+32
    out.paste(im,(dx,dy))
    dr.text((dx,dy+215),f"{case} {angle*90} deg / {n}",fill="white")
out.save(d/"Forge_F01_Native_Renk_Karsilastirma.jpg",quality=94)
