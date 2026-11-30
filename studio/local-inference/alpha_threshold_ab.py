"""Offline experiment on real U2NetP masks. No oracle routing; no model change."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter


def remap(a,mid):
    return np.where(a<=mid,a*(.5/mid),.5+(a-mid)*(.5/(1-mid)))


def metrics(a,t):
    p=a>=.5;q=t>=128/255
    hard=Image.fromarray(q.astype(np.uint8)*255)
    edge=np.asarray(hard.filter(ImageFilter.MaxFilter(5)))!=np.asarray(hard.filter(ImageFilter.MinFilter(5)))
    err=np.abs(a-t)
    return {'iou':float((p&q).sum()/max(1,(p|q).sum())), 'mae':float(err.mean()),'edge_mae':float(err[edge].mean()),'recall':float((p&q).sum()/max(1,q.sum()))}


def main(root,out):
    out.mkdir(parents=True,exist_ok=True);report={};tiles=[]
    for d in sorted(root.iterdir()):
        if not (d/'u2netp.png').exists():continue
        rgb=Image.open(d/'input.png').convert('RGB');a=np.asarray(Image.open(d/'u2netp.png').convert('L'),dtype=float)/255;t=np.asarray(Image.open(d/'truth.png').convert('L'),dtype=float)/255
        if a.shape!=t.shape:raise ValueError('mask dimensions')
        variants={'base':a,'mid40':remap(a,.4),'mid30':remap(a,.3)}
        report[d.name]={k:metrics(v,t) for k,v in variants.items()}
        sheet=Image.new('RGB',(1000,210),(25,28,32));draw=ImageDraw.Draw(sheet);draw.text((5,4),d.name,fill='white')
        for i,(k,v) in enumerate({'reference':t,**variants}.items()):
            tile=Image.new('RGB',rgb.size,(34,38,45));tile.paste(rgb,(0,0),Image.fromarray(np.rint(v*255).astype(np.uint8)));tile.thumbnail((245,170));sheet.paste(tile,(i*250+(250-tile.width)//2,22));draw.text((i*250+5,192),f'{k}: {metrics(v,t)["iou"]:.3f}',fill='white')
        tiles.append(sheet)
    if len(report)<4:raise ValueError('too few cases')
    sheet=Image.new('RGB',(1000,210*len(tiles)))
    for i,tile in enumerate(tiles):sheet.paste(tile,(0,210*i))
    sheet.save(out/'alpha-threshold.png');(out/'alpha-report.json').write_text(json.dumps(report,indent=2))
    for k in ('mid40','mid30'):
        delta=[r[k]['iou']-r['base']['iou'] for r in report.values()]
        print(k,'IoU gains',sum(x>1e-6 for x in delta),'losses',sum(x< -1e-6 for x in delta),'mean delta',np.mean(delta),'MAE delta',np.mean([r[k]['mae']-r['base']['mae'] for r in report.values()]),'edge delta',np.mean([r[k]['edge_mae']-r['base']['edge_mae'] for r in report.values()]))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
