from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
import sys
d=Path(sys.argv[1]); w=275; h=275
for x,angles in [("bust",("xplus","xminus","yplus","yminus","oblique")),("horse",("yplus","yminus","xplus","xminus","oblique"))]:
    out=Image.new("RGB",(5*w,3*(h+25)+30),"#20232a");draw=ImageDraw.Draw(out)
    for col,(name,angle) in enumerate(zip(("A","B","C","D","E"),angles)):
        draw.text((col*w+9,7),angle,fill="#ffffff")
        for row,p in enumerate((85,78,90)):
            im=Image.open(d/"views"/str(p)/x/(angle+".png")).convert("RGBA")
            im.thumbnail((w,h),Image.Resampling.LANCZOS)
            left=col*w+(w-im.width)//2;top=26+row*(h+25)
            out.paste(im,(left,top),im)
            draw.text((col*w+9,top+h),f"{p}%  /  {x}",fill="#ffffff")
    out.save(d/f"{x}-compare.jpg",quality=92)
