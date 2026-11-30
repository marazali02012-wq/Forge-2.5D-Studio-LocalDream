"""Independent experimental mask cleanup benchmark; truth used only in scoring.
Cel Android's optional tighten-edges idea (MIT), implemented with OpenCV.
No production routing or reference-based selection.
"""
import argparse,json,time
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw

def read(p):return np.asarray(Image.open(p).convert('L'))>=128

def variants(m,points):
    a=m.astype(np.uint8)
    k=cv.getStructuringElement(cv.MORPH_ELLIPSE,(3,3))
    yield 'erode1',cv.erode(a,k,borderType=cv.BORDER_CONSTANT,borderValue=0)>0
    yield 'close1',cv.morphologyEx(a,cv.MORPH_CLOSE,k)>0
    _, labels=cv.connectedComponents(a,connectivity=8)
    ids={int(labels[y,x]) for x,y,l in points if l and labels[y,x]>0}
    yield 'clicked_components',np.isin(labels,list(ids)) if ids else m.copy()

def score(m,t,points):
    # Recall penalizes thin disconnected part deletion as well as body loss.
    e=cv.getStructuringElement(cv.MORPH_ELLIPSE,(3,3))
    edge=lambda a: a ^ (cv.erode(a.astype(np.uint8),e,borderType=cv.BORDER_CONSTANT,borderValue=0)>0)
    p,q=edge(m),edge(t)
    dp=cv.dilate(p.astype(np.uint8),e)>0;dq=cv.dilate(q.astype(np.uint8),e)>0
    pr=(p&dq).sum()/max(1,p.sum());re=(q&dp).sum()/max(1,q.sum())
    return {'iou':float((m&t).sum()/max(1,(m|t).sum())), 'recall':float((m&t).sum()/max(1,t.sum())), 'boundary_f1':float(2*pr*re/max(pr+re,1e-12)), 'clicks_correct':all(bool(m[y,x])==bool(l) for x,y,l in points)}

def main(root,out):
    cv.setNumThreads(2);out.mkdir(parents=True,exist_ok=True);report={};tiles=[]
    for d in sorted(root.iterdir()):
        if not (d/'prompt-report.json').exists():continue
        im=Image.open(d/'input.png').convert('RGB');t=read(d/'truth.png');pts=json.loads((d/'points.json').read_text());report[d.name]={}
        for name in ('sam2','efficient'):
            m=read(d/(name+'.png'));start=time.perf_counter();vs=list(variants(m,pts));elapsed=time.perf_counter()-start
            rows={'base':score(m,t,pts)};rows.update({n:score(a,t,pts) for n,a in vs});rows['total_seconds']=elapsed;report[d.name][name]=rows
            sheet=Image.new('RGB',(1250,192),(28,32,40));draw=ImageDraw.Draw(sheet);draw.text((8,5),d.name+' / '+name,fill='white')
            for i,(n,a) in enumerate([('truth',t),('base',m),*vs]):
                tile=im.copy();tile.paste((32,202,90),(0,0,*im.size),Image.fromarray(a.astype(np.uint8)*110));tile.thumbnail((244,145));sheet.paste(tile,(i*250+(250-tile.width)//2,24));draw.text((i*250+8,174),f'{n}: {score(a,t,pts)["iou"]:.3f}',fill='white')
            tiles.append(sheet)
    if len(report)<2:raise ValueError('need diverse cases')
    full=Image.new('RGB',(1250,192*len(tiles)))
    for i,tile in enumerate(tiles):full.paste(tile,(0,192*i))
    full.save(out/'edge-component.png');(out/'report.json').write_text(json.dumps(report,indent=2))
    for method in ('erode1','close1','clicked_components'):
        vals=[(d,n,r[method]['iou']-r['base']['iou'],r[method]['boundary_f1']-r['base']['boundary_f1'],r[method]['clicks_correct']) for d,v in report.items() for n,r in v.items()]
        print(method,'improved',sum(x[2]>1e-6 for x in vals),'worse',sum(x[2]<-1e-6 for x in vals),'mean delta',np.mean([x[2] for x in vals]),'boundary delta',np.mean([x[3] for x in vals]),'click fails',sum(not x[4] for x in vals));print(vals)
    print('mean total ms',1000*np.mean([r['total_seconds'] for v in report.values() for r in v.values()]))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
