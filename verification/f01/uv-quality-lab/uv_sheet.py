from pathlib import Path
from PIL import Image,ImageDraw
import sys
d=Path(sys.argv[1]);w,h=229,219
o=Image.new("RGB",(5*w,6*h+37),"#212631");title=ImageDraw.Draw(o)
for i,k in enumerate(("photo-side","oblique","left","rear","right")):
    title.text((i*w+8,5),k,fill="white")
    for j,(n,t) in enumerate((n,t) for n in ("warrior","mercury") for t in ("native","vertex","uv")):
        a=Image.open(d/n/f"{k}-{t}.png").convert("RGB")
        a.thumbnail((215,190));x=i*w+(w-a.width)//2;y=j*h+26
        o.paste(a,(x,y));title.text((i*w+8,y+192),f"{n} / {t}",fill="white")
o.save(d/"Forge_F01_UV_Doku_Denetimi.jpg",quality=94)
