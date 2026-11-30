"""Compare real predicted alpha bounding boxes without changing masks. Truth scoring only."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw

def bbox(a,t):
    return Image.fromarray((a>=t).astype(np.uint8)).getbbox()

def iou(a,b):
    x=max(a[0],b[0]);y=max(a[1],b[1]);w=max(0,min(a[2],b[2])-x);h=max(0,min(a[3],b[3])-y);n=w*h
    return n/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-n)

def main(root,out):
    out.mkdir(parents=True,exist_ok=True);report={};tiles=[]
    for d in sorted(root.iterdir()):
        if not (d/'truth.png').exists():continue
        t=np.asarray(Image.open(d/'truth.png').convert('L'));truth=bbox(t,13);im=Image.open(d/'input.png').convert('RGB')
        for engine in ('birefnet','u2netp'):
            a=np.asarray(Image.open(d/(engine+'.png')).convert('L'));key=d.name+'-'+engine;report[key]={}
            tile=Image.new('RGB',(600,176),(27,31,38));draw=ImageDraw.Draw(tile);draw.text((4,3),key,fill='white')
            for j,threshold in enumerate((13,26,64,128)):
                b=bbox(a,threshold);x,y,x1,y1=b;ret=float(t[y:y1,x:x1].sum()/max(1,t.sum()));pred=float(a[y:y1,x:x1].sum()/max(1,a.sum()));score=iou(b,truth)
                report[key][str(threshold)]={'bbox':b,'bbox_iou':score,'reference_alpha_retained':ret,'predicted_alpha_retained':pred,'legacy_fill':max(x1-x,y1-y)/512}
                img=im.copy();overlay=ImageDraw.Draw(img);overlay.rectangle((truth[0],truth[1],truth[2]-1,truth[3]-1),outline=(0,225,110),width=3);overlay.rectangle((x,y,x1-1,y1-1),outline=(255,145,30),width=2);img.thumbnail((145,137));tile.paste(img,(j*150,18));draw.text((j*150+3,157),f'{threshold}: {score:.3f} / {ret:.4f}',fill='white')
            tiles.append(tile)
    assert len(report)>=24
    sheet=Image.new('RGB',(1200,176*((len(tiles)+1)//2)),(27,31,38))
    for i,tile in enumerate(tiles):sheet.paste(tile,((i%2)*600,(i//2)*176))
    sheet.save(out/'views.png');(out/'report.json').write_text(json.dumps(report,indent=2))
    for threshold in ('13','26','64','128'):
        vals=[v[threshold] for v in report.values()];delta=[v[threshold]['bbox_iou']-v['13']['bbox_iou'] for v in report.values()];print(threshold,'mean_iou',round(np.mean([v['bbox_iou'] for v in vals]),6),'improved',sum(x>1e-8 for x in delta),'worse',sum(x< -1e-8 for x in delta),'ref_retention_min',round(min(v['reference_alpha_retained'] for v in vals),6),'mean',round(np.mean([v['reference_alpha_retained'] for v in vals]),6),'pred_min',round(min(v['predicted_alpha_retained'] for v in vals),6))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
