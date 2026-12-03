"""Compare three actual reconstructions of the same public engraving. No automatic selection."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_fill_holes, label
import trimesh

from hard10_cpu_qa import acquire, MAN

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'studio/cloud-ai'))
SOURCE_SHA='3921784ad831872c4dfe9c0fc88694ce3dec9ad7245553cbb015a0771dab602f'
MASK_SHA='34888b9736649732cd7b360ba508c7c76d1a873e306970b97ba26e243a9e8fcd'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows_for(mask):
    mask = np.asarray(mask,dtype=bool)
    enclosed = binary_fill_holes(mask) & ~mask
    return {'foreground_pixels':int(mask.sum()), 'enclosed_pixels':int(enclosed.sum()),
            'enclosed_regions':int(label(enclosed)[1])}


def six_views(mesh, dest):
    vertices=np.asarray(mesh.vertices)[:,[1,2,0]].copy()
    vertices -= (vertices.max(0)+vertices.min(0))/2
    vertices /= np.ptp(vertices,axis=0).max()
    faces=np.asarray(mesh.faces)
    colours=np.asarray(mesh.visual.vertex_colors)[faces,:3].mean(1).astype(np.uint8)
    canvas=Image.new('RGB',(1020,500),(33,42,51))
    for i,(name,yaw,pitch) in enumerate([('front',0,0),('rear',180,0),('right',90,0),
                                         ('left',270,0),('top',0,90),('diagonal',40,18)]):
        a,b=np.deg2rad([yaw,pitch])
        x=vertices[:,0]*np.cos(a)-vertices[:,2]*np.sin(a)
        z=vertices[:,0]*np.sin(a)+vertices[:,2]*np.cos(a)
        y=vertices[:,1]*np.cos(b)-z*np.sin(b)
        depth=vertices[:,1]*np.sin(b)+z*np.cos(b)
        points=np.column_stack((170+232*x,116-232*y))
        tile=Image.new('RGB',(340,250),(33,42,51)); draw=ImageDraw.Draw(tile)
        for k in np.argsort(depth[faces].mean(1)):
            draw.polygon([tuple(pt) for pt in points[faces[k]]],fill=tuple(colours[k]))
        draw.text((10,232),name,fill='white')
        canvas.paste(tile,(i%3*340,i//3*250))
    canvas.save(dest,quality=88)


def main(mask, evidence, metrics_path):
    from cpu_probe import generate, mask_session
    from tsr.utils import remove_background
    from rig_adaptive import run as rig
    # Use the previously reviewed silhouette metric with the original proportions.
    import importlib.util
    spec=importlib.util.spec_from_file_location('forge_detail_metrics',metrics_path)
    metrics=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(metrics)

    evidence.mkdir(parents=True,exist_ok=True)
    case=next(c for c in MAN['public_cases'] if c['id']=='04-dragon')
    source=acquire(case,evidence)
    if sha(source)!=SOURCE_SHA or sha(mask)!=MASK_SHA:
        raise ValueError('Paired original image or engine mask changed')
    raw=Image.open(source).convert('RGBA')
    archived=np.asarray(Image.open(mask).convert('L'))>=128
    auto=remove_background(raw.copy(),mask_session()).getchannel('A')
    filled=binary_fill_holes(archived)
    assert not np.any(archived & ~filled) and np.array_equal(filled[[0,-1],:],archived[[0,-1],:])
    candidates={'stock':auto, 'archived':Image.fromarray(archived.astype('uint8')*255),
                'filled':Image.fromarray(filled.astype('uint8')*255)}
    # The filled mask is a diagnostic hypothesis, not hand-labelled ground truth.
    # Score against both references. A byte or silhouette check cannot accept anatomy.
    references={'stock':metrics.source_mask(auto),'archive_outer':metrics.source_mask(candidates['filled'])}
    results={'source_sha256':SOURCE_SHA,'mask_sha256':MASK_SHA,'variants':{}}
    for name,alpha in candidates.items():
        target=evidence/name;target.mkdir()
        rgba=raw.copy();rgba.putalpha(alpha);rgba.save(target/'source-rgba.png')
        alpha.save(target/'alpha.png')
        started=time.monotonic()
        report=generate(target,target/'source-rgba.png',128,False)
        elapsed=time.monotonic()-started
        if not report['real_generation']:
            raise ValueError('Missing real TripoSR inference')
        model=target/'generated.glb'; mesh=trimesh.load(model,force='mesh',process=False)
        six_views(mesh,target/'six-views.jpg')
        row=metrics.quality(mesh,model,references['archive_outer'])
        # Keep the geometry metrics separate from each two-dimensional reference.
        for key in ('iou','precision','recall','thin_recall'):row.pop(key)
        projection=metrics.project(mesh)
        row['front_proxies']={k:metrics.scores(ref,projection) for k,ref in references.items()}
        row.update(mask=rows_for(np.asarray(alpha)>=128), model_sha256=sha(model), actual_inference=True,
                   inference_seconds=report['inference_seconds'],wall_seconds=round(elapsed,3))
        try:
            rig(model,target/'rig',texture=True,save_poses=False,mobile=True)
        except (ValueError,AssertionError) as problem:
            row['humanoid_rig']={'generated':False,'reason':str(problem) or type(problem).__name__}
        else:
            row['humanoid_rig']={'generated':True,'anatomy_accepted':False}
        results['variants'][name]=row
        (evidence/'comparison.json').write_text(json.dumps(results,indent=2)+'\n')
        print(name,json.dumps(row),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mask',type=Path);p.add_argument('out',type=Path);p.add_argument('metrics',type=Path)
    opts=p.parse_args()
    main(opts.mask,opts.out,opts.metrics)
