"""A/B on real RGBA cutouts composited over deterministic backgrounds.
Reference is the original alpha, not an AI prediction. Fixture ground truth
only measures this controlled composite; not natural-photo generalization.
"""
import argparse,json,time
from pathlib import Path
import numpy as np
from PIL import Image
import cv2
from mask_tools import refine_edges
def prepare(source,folder):
    rgba=Image.open(source).convert("RGBA")
    rgba.thumbnail((384,384),Image.Resampling.LANCZOS)
    data=np.asarray(rgba); alpha=data[:,:,3]
    if (alpha<13).mean()<.03 or (alpha>242).mean()<.03:raise ValueError("reference alpha unavailable")
    y,x=np.indices(alpha.shape)
    bg=np.stack([70+((x//31+y//29)%2)*110,100+((x//29)%2)*60,125+((y//31)%2)*70],axis=-1).astype(np.uint8)
    out=np.rint(data[:,:,:3]*(alpha[:,:,None]/255)+bg*(1-alpha[:,:,None]/255)).astype(np.uint8)
    folder.mkdir(parents=True,exist_ok=True)
    Image.fromarray(alpha).save(folder/"truth.png")
    Image.fromarray(out).save(folder/"input.png")
def score(a,t):
    p=a>=128; q=t>=128
    return {"mae":float(np.abs(a.astype(float)-t).mean()/255),"iou":float((p&q).sum()/max((p|q).sum(),1)),"opaque_loss":float(((t>=250)&(a<128)).sum()/max((t>=250).sum(),1))}
def evaluate(folder):
    from pymatting import estimate_alpha_cf
    data=np.asarray(Image.open(folder/"prediction.png").convert("RGBA"))
    rgb=data[:,:,:3]; a=data[:,:,3]; truth=np.asarray(Image.open(folder/"truth.png").convert("L"))
    if a.shape!=truth.shape:raise ValueError("mask size")
    t=time.monotonic(); guided=refine_edges(rgb,a); gt=time.monotonic()-t
    trimap=np.full(a.shape,.5);trimap[a<=13]=0;trimap[a>=242]=1
    t=time.monotonic()
    p=np.rint(np.clip(estimate_alpha_cf(rgb.astype(np.float64)/255,trimap),0,1)*255).astype(np.uint8)
    pt=time.monotonic()-t
    known=(a<=13)|(a>=242);p[known]=a[known]
    variants={"baseline":a,"opencv":guided,"pymatting":p}
    results={}
    sheet=Image.new("RGB",(a.shape[1]*4,a.shape[0]*2))
    for i,(name,mask) in enumerate({"reference":truth,**variants}.items()):
        if name!="reference":
            results[name]=score(mask,truth)
        fg=Image.fromarray(np.dstack([rgb,mask]))
        fg.save(folder/(name+".png"))
        for row,bg in enumerate([(28,32,40),(230,230,230)]):
            canvas=Image.new("RGB",fg.size,bg);canvas.paste(fg,(0,0),fg)
            sheet.paste(canvas,(i*fg.width,row*fg.height))
    results["opencv"]["seconds"]=gt;results["pymatting"]["seconds"]=pt
    base=results["baseline"]
    for name in ("opencv","pymatting"):
        v=results[name]
        v["candidate_pass"]=v["mae"]<=base["mae"]*.95 and v["iou"]>=base["iou"]-.002 and v["opaque_loss"]<=base["opaque_loss"]+.002
    sheet.save(folder/"comparison.png")
    (folder/"scores.json").write_text(json.dumps(results,indent=2))
    print(json.dumps(results),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--prepare",type=Path);p.add_argument("--folder",type=Path,required=True);a=p.parse_args()
    if a.prepare:prepare(a.prepare,a.folder)
    else:evaluate(a.folder)
