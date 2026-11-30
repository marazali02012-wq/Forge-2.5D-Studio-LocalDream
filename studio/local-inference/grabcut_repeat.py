"""Repeat real mask refinement across fixed seeds; guard catastrophic collapse.
No ground-truth-based selection. Experimental only, not default production.
"""
import argparse, json, time
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw
from grabcut_prompt_ab import read_mask, refine, metrics

def guard(original, candidate, points):
    ratio = candidate.sum() / max(1, original.sum())
    if not all(bool(candidate[y,x]) == bool(label) for x,y,label in points):
        return False, 'prompt_violation'
    if candidate.mean() < .005 or ratio < .25:
        return False, 'collapse'
    if sum(float(edge.mean()) > .65 for edge in (candidate[0,:],candidate[-1,:],candidate[:,0],candidate[:,-1])) >= 3:
        return False, 'border_dominated_review'
    if candidate.mean() > .85:
        return False, 'whole_image'
    return True, 'valid_geometry_only'

def main(root, out):
    cv.setNumThreads(2)
    out.mkdir(parents=True,exist_ok=True)
    report={}; tiles=[]
    for f in sorted(root.iterdir()):
        if not (f/'prompt-report.json').is_file(): continue
        rgb=np.asarray(Image.open(f/'input.png').convert('RGB'))
        truth=read_mask(f/'truth.png'); points=json.loads((f/'points.json').read_text()); h,w=truth.shape
        report[f.name]={}
        for name in ('sam2','efficient'):
            base=read_mask(f/(name+'.png')); runs=[]; masks=[]
            for seed in (17,42,97):
                cv.setRNGSeed(seed); t=time.perf_counter(); cand=refine(rgb,base,points); elapsed=time.perf_counter()-t
                ok,reason=guard(base,cand,points)
                runs.append({'seed':seed,'seconds':elapsed,'metrics':metrics(cand,truth,points),'guard_pass':ok,'reason':reason,'area_ratio':float(cand.sum()/max(1,base.sum()))}); masks.append(cand)
            report[f.name][name]={'baseline':metrics(base,truth,points),'runs':runs,'min_pair_iou':min(float((a&b).sum()/max(1,(a|b).sum())) for i,a in enumerate(masks) for b in masks[i+1:])}
            sheet=Image.new('RGB',(5*240,190),(25,28,32)); draw=ImageDraw.Draw(sheet)
            draw.text((5,3),f'{f.name} / {name}',fill='white')
            for i,(label,m) in enumerate(zip(('Reference','Original','Seed 17','Seed 42','Seed 97'),[truth,base,*masks])):
                im=Image.fromarray(rgb); im.paste((30,200,80),(0,0,w,h),Image.fromarray(m.astype(np.uint8)*100));im.thumbnail((232,140));sheet.paste(im,(i*240+(240-im.width)//2,24));draw.text((i*240+5,166),f'{label}: {metrics(m,truth,points)["iou"]:.3f}',fill='white')
            tiles.append(sheet)
    if len(report)<2: raise ValueError('need distinct cases')
    full=Image.new('RGB',(1200,190*len(tiles)),(25,28,32))
    for i,tile in enumerate(tiles):full.paste(tile,(0,i*190))
    full.save(out/'grabcut-repeat.png');(out/'grabcut-repeat.json').write_text(json.dumps(report,indent=2))
    allr=[(k,m,x) for k,v in report.items() for m,o in v.items() for x in o['runs']]
    print('runs',len(allr),'rejected',[(k,m,x['seed'],x['reason']) for k,m,x in allr if not x['guard_pass']]);print('min seed IoU',min(o['min_pair_iou'] for v in report.values() for o in v.values()))
    for k,v in report.items():
        for m,o in v.items():print(k,m,round(o['baseline']['iou'],4),[round(x['metrics']['iou'],4) for x in o['runs']],round(o['min_pair_iou'],4))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args();main(a.root,a.out)
