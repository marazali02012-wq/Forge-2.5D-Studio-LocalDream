"""Case 50 only: remove two measured terminal plates, preserve every other face.
Test-only postprocess. Never run on another photo; not default segmentation.
"""
import hashlib,json,sys
from pathlib import Path
import numpy as np
import trimesh
src,dst=map(Path,sys.argv[1:3])
expected="713e54f21643f62ee4a689794cb22fbeb6bf2a3bc56e2d225cbefd5c4cb5e86e"
if hashlib.sha256(src.read_bytes()).hexdigest()!=expected or dst.exists():raise ValueError("only verified raw case 50, new file")
m=trimesh.load(src,force="mesh",process=True)
triangles=m.triangles;center=m.triangles_center
remote=np.max(np.abs(center[:,[0,2]]),axis=1)>.34
assert len(triangles)==582220 and np.all((center[remote,1]<-.75)|(center[remote,1]>.80))
ys=triangles[:,:,1]
keep=(ys.min(axis=1)>-.75)&(ys.max(axis=1)<.80)
result=trimesh.Trimesh(vertices=m.vertices,faces=m.faces[keep],process=False)
result.remove_unreferenced_vertices()
assert result.extents[0]<.70 and result.extents[2]<.70 and result.extents[1]>1.35
result.export(dst)
print(json.dumps({"source_triangles":len(m.faces),"retained_triangles":len(result.faces),"deleted_faces":int((~keep).sum()),"cage_bounds":result.bounds.tolist(),"boundary_edges":int((np.bincount(result.edges_unique_inverse)==1).sum()),"sha256":hashlib.sha256(dst.read_bytes()).hexdigest()},indent=2))
