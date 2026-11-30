"""Measure disconnected component gaps and silhouette agreement on actual GLB outputs."""
import argparse,json,hashlib
from pathlib import Path
import sys
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'cloud-ai'))
import forge_orient as orient

def assess(path,truth):
    data=path.read_bytes()
    m=trimesh.load(path,force='mesh',process=False)
    if not len(m.faces) or not np.isfinite(m.vertices).all():raise ValueError('invalid GLB')
    p=json.loads((path.parent/'orientation.json').read_text())
    mask=np.asarray(Image.open(truth).convert('L'))>=128
    # Pitch is selected only against the predicted input mask, not the held-out alpha.
    silhouette=orient.silhouette(orient.posed(m.vertices,0,p['pitch']),m.faces)
    parts=sorted(m.split(only_watertight=False),key=lambda c:len(c.faces),reverse=True)
    tree=cKDTree(parts[0].vertices)
    gaps=[{'triangles':len(c.faces),'minimum_vertex_gap':float(tree.query(c.vertices)[0].min())} for c in parts[1:]]
    result=json.loads((path.parent/'full-report.json').read_text())
    return {'triangles':len(m.faces),'components':len(parts),'largest_share':len(parts[0].faces)/len(m.faces),'watertight':bool(m.is_watertight),'true_alpha_silhouette_iou':orient.iou(mask,silhouette),'predicted_mask_scores':p['scores'],'gaps':gaps,'grid_spacing':1.74/(result['resolution']-1),'resolution':result['resolution'],'field_close':result['field_close'],'changed_voxels':result['field_changed_voxels'],'seconds':result['end_to_end_seconds_excluding_download'],'rss_mib':result['peak_rss_mib'],'sha256':hashlib.sha256(data).hexdigest(),'glb_bytes':len(data),'validator_errors':json.loads((path.parent/'validator.json').read_text())['issues']['numErrors']}

def main(root):
    reports={}
    for obj in ('chair','flamingo'):
        truth=root/'fixtures'/(obj+'-gradient')/'truth.png'
        for p in sorted((root/obj).glob('*/model.glb')):
            reports[str(p.relative_to(root))]=assess(p,truth)
    if len(reports)!=12:raise ValueError('missing cases')
    (root/'geometry-ab.json').write_text(json.dumps(reports,indent=2));print(json.dumps(reports,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();main(a.root)
