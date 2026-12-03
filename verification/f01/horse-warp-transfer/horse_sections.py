from pathlib import Path
import json,sys
import numpy as np,trimesh

d=Path(sys.argv[1]); rows={}
for label in ("generated","local"):
    p=d/"horse"/(label+".glb")
    m=trimesh.load(p,force="scene",process=False).to_geometry()
    b0,b1=m.bounds[:,2]; h=b1-b0
    sections={}
    for f in (.08,.12,.20,.28):
        z=float(b0+f*h)
        s=m.section([0,0,1],[0,0,z])
        loop=[(np.ptp(seg,axis=0)[:2]/h).round(5).tolist() for seg in s.discrete] if s is not None else []
        sections[str(f)]={"loops":len(loop),"z":z,"normalized_xy_spans":sorted(loop)}
    rows[label]=sections
(d/"sections.json").write_text(json.dumps(rows,indent=2)+"\n")
print(json.dumps(rows))
