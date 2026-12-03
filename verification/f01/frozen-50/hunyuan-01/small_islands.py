"""Evidence-only cleanup for the reviewed damaged standing-figure output; not a default rule."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import trimesh
p,q=map(Path,sys.argv[1:3]); expected=sys.argv[3]
h=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
if h(p)!=expected: raise ValueError("Only reviewed figure GLB is allowed")
m=trimesh.load(p,force="scene",process=False).to_geometry();f=m.faces.copy();v=m.vertices.copy()
clusters=trimesh.graph.connected_components(m.face_adjacency,nodes=np.arange(len(f)),min_len=1)
drop=[]
for ids in clusters:
 areas=m.area_faces[ids]; size=float(areas.sum()); cy=float(np.average(m.triangles_center[ids,1],weights=areas)) if size else 0.0
 if 1<=len(ids)<=100 and size/m.area<0.0025 and cy<-.82: drop.append({"faces":ids.tolist(),"area":size,"center_y":cy})
assert len(drop)==2,"Two visually inspected detached foot islands expected"
keep=np.ones(len(f),dtype=bool)
for x in drop: keep[x["faces"]]=False
expected_xyz=v[f[keep]]
m.update_faces(keep);m.remove_unreferenced_vertices()
assert np.array_equal(expected_xyz,m.vertices[m.faces])
m.export(q,include_normals=True)
r=trimesh.load(q,force="scene",process=False).to_geometry()
assert np.allclose(r.vertices[r.faces],expected_xyz,atol=1e-7,rtol=0)
q.with_suffix(".json").write_text(json.dumps(dict(input_sha256=h(p),output_sha256=h(q),triangles_before=len(f),triangles_after=len(r.faces),removed=[{k:(len(v) if k=="faces" else v) for k,v in x.items()} for x in drop],retained_triangle_positions_unchanged=True),indent=2)+"\n")
