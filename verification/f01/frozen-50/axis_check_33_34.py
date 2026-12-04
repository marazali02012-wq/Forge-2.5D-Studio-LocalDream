import json, itertools, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio/cloud-ai"))
import forge_orient as orient
root=Path(sys.argv[1])
mats=[]
for order in itertools.permutations(range(3)):
 for s in itertools.product((-1,1), repeat=3):
  R=np.eye(3,dtype=int)[list(order)]*np.array(s)[:,None]
  if round(np.linalg.det(R))==1:mats.append(R)
for n in (33,34):
 data=(root/f'stock-{n}'/'generated.glb').read_bytes()
 v=orient.read_attribute(data,'POSITION'); f=orient.read_indices(data)
 ref=orient.mask_of(root/f'mask-{n}.png')
 ranked=[]
 for R in mats:
  vr=v@R.T
  score,pitch=max((orient.iou(ref,orient.silhouette(orient.posed(vr,0,p),f,160)),p) for p in (0,15,30))
  ranked.append((score,pitch,R.tolist()))
 ranked.sort(reverse=True)
 base=next(x for x in ranked if x[2]==np.eye(3,dtype=int).tolist())
 print(n, 'base',base, 'best', ranked[:4], flush=True)
