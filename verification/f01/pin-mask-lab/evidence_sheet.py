from PIL import Image,ImageDraw
from pathlib import Path
import json,sys

def fit(im,w,h):
    im=im.copy();im.thumbnail((w,h),Image.Resampling.LANCZOS)
    return im

def render(d):
    labels=[r["label"] for r in json.loads((d/"results.json").read_text())["runs"]]
    angle=(("yplus","FRONT"),("xplus","SOURCE SIDE"),("yminus","REAR"),("xminus","OPPOSITE SIDE"),("oblique","3/4"))
    w,h=248,242
    out=Image.new("RGB",(w*5,304+(h+24)*len(labels)),"#21242b");dr=ImageDraw.Draw(out)
    dr.text((10,8),"FORGE F01 / Photograph pin mask / 128, 85% framing / Actual geometry",fill="white")
    a=Image.open(d/"horse-input.jpg").convert("RGB")
    images=[(a,"Input photo"),
            (Image.open(d/"stock.png").convert("RGBA"),"Stock alpha"),
            (Image.open(d/"pins-removed.png").convert("RGBA"),"Pins alpha removed")]
    for c,(im,title) in enumerate(images):
        if im.mode=="RGBA":
            bg=Image.new("RGBA",im.size,(128,128,128,255));bg.alpha_composite(im);im=bg.convert("RGB")
        im=fit(im,w-15,230);out.paste(im,(c*w+(w-im.width)//2,29));dr.text((c*w+8,262),title,fill="white")
    diff=Image.open(d/"coords.jpg").convert("RGB")
    diff=fit(diff,w*2-12,232);out.paste(diff,(w*3+6,35));dr.text((w*3+9,262),"Original photo and stock alpha (3x pinned crop)",fill="white")
    for i,k in enumerate(labels):
        for j,(key,title) in enumerate(angle):
            image=fit(Image.open(d/"views"/k/(key+".png")).convert("RGBA"),w,h)
            y=291+i*(h+24)
            out.paste(image,(j*w+(w-image.width)//2,y),image)
            dr.text((j*w+8,y+h),k+" / "+title,fill="white")
    out.save(d/"Forge_F01_At_Maske_Gorsel_Denetim.jpg",quality=93)

if __name__=="__main__": render(Path(sys.argv[1]))
