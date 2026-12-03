from PIL import Image, ImageDraw, ImageOps
from pathlib import Path
import sys
d=Path(sys.argv[1])
for name in ("warrior","mercury"):
    p=d/name;w=242;h=230
    out=Image.new("RGB",(5*w,4*h+45),"#202432");dr=ImageDraw.Draw(out)
    header=f"{name.upper()} / actual {name} photo, native radiation and two generated meshes"
    dr.text((11,10),header,fill="white")
    for i,s in enumerate(("source","mask")):
      im=ImageOps.exif_transpose(Image.open(d/"source"/(name+".jpg") if s=="source" else p/"masked.png")).convert("RGB")
      im.thumbnail((225,194));out.paste(im,(i*w+(w-im.width)//2,30));dr.text((i*w+9,226),s,fill="white")
    q=p/"input.png"
    im=Image.open(q).convert("RGB");im.thumbnail((225,194));out.paste(im,(2*w+(w-im.width)//2,30));dr.text((2*w+9,226),"Exact model input / 85% crop",fill="white")
    for j,angle in enumerate(("photo-side","oblique","left","rear","right")):
        for i,lab in enumerate(("native","128","160")):
            im=Image.open(p/(angle+"-"+lab+".png")).convert("RGB")
            im.thumbnail((225,200))
            y=(i+1)*h+30
            out.paste(im,(j*w+(w-im.width)//2,y))
            dr.text((j*w+7,y+205),f"{angle} / {lab}",fill="white")
    out.save(d/(name+"-quality.jpg"),quality=94)
