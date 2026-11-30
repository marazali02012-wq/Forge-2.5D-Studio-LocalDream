"""Report actual connected surfaces; no automatic geometry deletion."""
import argparse,json
from pathlib import Path
import numpy as np
import trimesh

def inspect(path):
    m=trimesh.load(path,force='mesh',process=False)
    if not len(m.faces) or not np.isfinite(m.vertices).all():
        raise ValueError('invalid mesh')
    components=sorted(m.split(only_watertight=False),key=lambda c:len(c.faces),reverse=True)
    counts=[len(c.faces) for c in components]
    return {'triangles':len(m.faces),'vertices':len(m.vertices),'watertight':bool(m.is_watertight),'components':len(components),'component_triangles':counts,'largest_share':float(counts[0]/len(m.faces)),'small_components':sum(n<100 for n in counts),'review_required':len(components)>1,'bounds':m.bounds.tolist()}

def main(root):
    results={str(p.relative_to(root)):inspect(p) for p in sorted(root.rglob('model.glb'))}
    if not results:raise ValueError('no GLBs')
    (root/'connected-surfaces.json').write_text(json.dumps(results,indent=2))
    print(json.dumps(results,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
