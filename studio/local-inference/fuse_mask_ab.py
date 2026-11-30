"""Compare fixed mask fusion without modifying either input or production code."""
from pathlib import Path
import argparse,json
import numpy as np
from PIL import Image,ImageFilter,ImageDraw

def main(root,out):
    out.mkdir(parents=True,exist_ok=True);report={};sheets=[]
    for d in sorted(root.iterdir()):
        if not (d/'truth.png').exists():continue
        im=Image.open(d/'input.png').convert('RGB')
        a=np.asarray(Image.open(d/'birefnet.png').convert('L'),dtype=float)/255
        b=np.asarray(Image.open(d/'u2netp.png').convert('L'),dtype=float)/255
        t=np.asarray(Image.open(d/'truth.png').convert('L'),dtype=float)/255
        q=t>=.5;hard=Image.fromarray((q*255).astype('uint8'))
        edge=np.asarray(hard.filter(ImageFilter.MaxFilter(5)))!=np.asarray(hard.filter(ImageFilter.MinFilter(5)))
        variants={'birefnet':a,'u2netp':b,'union':np.maximum(a,b),'intersection':np.minimum(a,b),'average':(a+b)*.5}
        report[d.name]={};tile=Image.new('RGB',(840,154),(30,35,43));draw=ImageDraw.Draw(tile);draw.text((4,3),d.name,fill='white')
        for i,(name,x) in enumerate(variants.items()):
            p=x>=.5;r={'iou':float((p&q).sum()/max(1,(p|q).sum())),'edge_mae':float(abs(x-t)[edge].mean()),'mae':float(abs(x-t).mean())};report[d.name][name]=r
            cut=Image.new('RGB',im.size,(225,225,225));cut.paste(im,(0,0),Image.fromarray(np.rint(x*255).astype('uint8')));cut.thumbnail((156,116));tile.paste(cut,(i*168,17));draw.text((i*168+4,135),f'{name} {r["iou"]:.3f}',fill='white')
        sheets.append(tile)
    if len(report)<12:raise ValueError('insufficient cases')
    sheet=Image.new('RGB',(840,154*len(sheets)));[sheet.paste(v,(0,i*154)) for i,v in enumerate(sheets)];sheet.save(out/'views.png');(out/'report.json').write_text(json.dumps(report,indent=2))
    for n in next(iter(report.values())):
        print(n,*[round(float(np.mean([v[n][m] for v in report.values()])),6) for m in ['iou','edge_mae','mae']], 'wins',sum(v[n]['iou']>v['birefnet']['iou']+1e-8 for v in report.values()))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
