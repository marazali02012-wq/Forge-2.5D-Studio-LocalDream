import trimesh,json,sys
from pathlib import Path
d=Path(sys.argv[1]);output={}
for n in ("generated","local"):
    m=trimesh.load(d/"horse"/(n+".glb"),force="scene",process=False).to_geometry()
    output[n]=[{"triangles":len(p.faces),"surface_percent":round(p.area/m.area*100,6),"min":p.bounds[0].round(6).tolist(),"max":p.bounds[1].round(6).tolist()} for p in sorted(m.split(only_watertight=False),key=lambda q:q.area,reverse=True)]
(d/"components.json").write_text(json.dumps(output,indent=2)+"\n")
