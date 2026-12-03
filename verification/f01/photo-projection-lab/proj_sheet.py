from pathlib import Path
from PIL import Image,ImageDraw,ImageOps
import sys
p=Path(sys.argv[1]);w,h=242,236;o=Image.new("RGB",(w*5,h*3+40),"#202638");dr=ImageDraw.Draw(o)
for j,(k,caption) in enumerate((("inputs/warrior.jpg","Warrior / original"),("warrior/eligible-vertices.png","Warrior / authorized vertex projection"),("inputs/mercury.jpg","Mercury / projection refused: IoU 0.701"))):
 a=ImageOps.exif_transpose(Image.open(p/k)).convert("RGB");a.thumbnail((226,215));o.paste(a,(j*w+(w-a.width)//2,5));dr.text((j*w+8,224),caption,fill="white")
for j,k in enumerate(("photo-side","oblique","left","rear","right")):
 for i,l in enumerate(("base","project")):
  a=Image.open(p/"warrior"/(k+"-"+l+".png")).convert("RGB");a.thumbnail((226,209))
  y=(i+1)*h+6;o.paste(a,(j*w+(w-a.width)//2,y));dr.text((j*w+8,y+216),k+" / "+l,fill="white")
o.save(p/"Forge_F01_Gorunur_Fotograf.jpg",quality=95)
