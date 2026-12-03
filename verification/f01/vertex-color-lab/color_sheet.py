from PIL import Image, ImageDraw
import numpy as np, json, sys
from pathlib import Path
d=Path(sys.argv[1])
side=315
sheet=Image.new("RGB",(4*side,710),"#181d24")
draw=ImageDraw.Draw(sheet);stats={}
modes=("stock","no-tone","unlit")
for ix,name in enumerate(("horse","bust")):
 y=ix*355
 photo=Image.open(d/(name+"-input.jpg")).convert("RGB")
 photo.thumbnail((300,312));sheet.paste(photo,((side-photo.width)//2,y+25))
 draw.text((10,y+6),name.upper()+" / MET CC0 PHOTO",fill="white")
 frames=[np.array(Image.open(d/(name+"-"+m+".png")).convert("RGB")) for m in modes]
 h,w=frames[0].shape[:2]
 X,Y=np.meshgrid(np.arange(w),np.arange(h))
 # Shared interior mask, excludes labels/control strip and background and erodes silhouette.
 mask=(Y>60)&(Y<h-50)
 for f in frames:
    mask&=np.max(np.abs(f.astype("int16")-f[h//2,0].astype("int16")),axis=2)>4
 inner=mask.copy()
 for k in (-3,3):
    inner &= np.roll(mask,k,axis=0)&np.roll(mask,k,axis=1)
 ys,xs=np.nonzero(inner)
 box=(int(xs.min())-14,int(ys.min())-14,int(xs.max())+15,int(ys.max())+15)
 def lum(x):return x@np.array([.2126,.7152,.0722]) # nonlinear screen signal (not linear luminance)
 stats[name]={"shared_interior_pixels":int(inner.sum())}
 for i,(mode,f) in enumerate(zip(modes,frames),1):
    a=Image.fromarray(f).crop(box)
    a.thumbnail((side-14,312));sheet.paste(a,(i*side+(side-a.width)//2,y+25))
    draw.text((i*side+10,y+6),{"stock":"STOCK / ACES + LIGHTS","no-tone":"SAME LIGHTS / ACES OFF","unlit":"UNLIT / STORED COLOR"}[mode],fill="white")
    stats[name][mode]={"screen_luma_10_50_90":np.percentile(lum(f[inner]),[10,50,90]).round(2).tolist(),
                      "rgb_median":np.median(f[inner],axis=0).tolist()}
sheet.save(d/"Forge_F01_Renk_Denetimi.jpg",quality=95)
(d/"screen.json").write_text(json.dumps(stats,indent=2)+"\n")
second=Image.new("RGB",(940,710),"#181d24")
dr=ImageDraw.Draw(second)
for i,name in enumerate(("horse","bust")):
  for j,m in enumerate(("stock","unlit","restored")):
    img=Image.open(d/(name+"-legacy-"+m+".png")).convert("RGB")
    w,h=img.size;img=img.crop((w//2-230,55,w//2+230,h-50));img.thumbnail((305,320))
    second.paste(img,(j*313+(313-img.width)//2,i*355+24))
    dr.text((j*313+8,i*355+7),name.upper()+" / DEFAULT WEBGL2 / "+m.upper(),fill="white")
second.save(d/"Forge_F01_WebGL2_Renk_Denetimi.jpg",quality=94)
