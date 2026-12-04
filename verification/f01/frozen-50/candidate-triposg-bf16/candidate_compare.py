"""Build offline source/stock/candidate comparison board after actual inference."""
import json
from pathlib import Path
from zipfile import ZipFile
from PIL import Image, ImageDraw, ImageFont, ImageOps
import io

root=Path(__file__).parent
run=root/'run';base='bilesik_ve_ince-10-W60171166-upright'
views=['on','capraz','sag','sol','arka']
im=Image.new('RGB',(1230,580),'#152027')
draw=ImageDraw.Draw(im);bold=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',23);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
draw.text((15,13),'Forge Studio F01 • 50 · Kuş kafesi',font=bold,fill='white')
draw.text((15,49),'Aynı sabit fotoğraf ve maske • stok TripoSR / yerel TripoSG BF16 • yalnız geometri karşılaştırması',font=small,fill='white')
def put(pic,x,y,size):
    pic=ImageOps.contain(pic.convert('RGB'),size)
    im.paste(pic,(x+(size[0]-pic.width)//2,y+(size[1]-pic.height)//2))
put(Image.open(root/'cage-input.jpg'),13,113,(175,242))
draw.text((14,93),'Sabit giriş · CC0',font=small,fill='white')
draw.text((200,90),'Stok TripoSR · 8.152 üçgen',font=small,fill='white')
with ZipFile(root/'stock-final.zip') as src:
    for i,k in enumerate(views):
        x=200+i*200
        put(Image.open(io.BytesIO(src.read(base+'/'+k+'.png'))),x,110,(190,190))
        put(Image.open(run/'cut-views'/(k+'.png')),x,337,(190,190))
        draw.text((x+4,530),['Ön','Çapraz','Sağ','Sol','Arka'][i],font=small,fill='white')
put(Image.open(run/'raw-views'/'on.png'),15,370,(160,160))
draw.text((14,533),'Ham aday: iki levha',font=small,fill='white')
draw.text((200,313),'TripoSG BF16 · taşan levhalar ayıklandı (geometri, doku yok)',font=small,fill='white')
im.save(run/'F01_50_Stok_TripoSG_Once_Sonra.jpg',quality=92)
