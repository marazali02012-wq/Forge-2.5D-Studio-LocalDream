"""Compare repeated real GLBs, no ground-truth or synthetic shapes."""
import argparse, json, statistics
from pathlib import Path
import numpy as np
import trimesh

def mesh(path):
    m=trimesh.load(path,force="mesh",process=False)
    if not len(m.faces) or not np.isfinite(m.vertices).all(): raise ValueError("invalid mesh")
    return m

def equivalent(a,b):
    same_faces=np.array_equal(a.faces,b.faces)
    same_count=a.vertices.shape==b.vertices.shape
    deviation=float(np.max(np.abs(a.vertices-b.vertices))) if same_count else None
    ac=np.asarray(a.visual.vertex_colors).astype(float);bc=np.asarray(b.visual.vertex_colors).astype(float)
    color_delta=float(np.max(np.abs(ac-bc))) if ac.shape==bc.shape else None
    return dict(same_faces=same_faces,max_vertex_delta=deviation,max_color_delta=color_delta,
      equivalent=bool(same_faces and deviation is not None and deviation<=1e-5 and color_delta is not None and color_delta<=1 and a.is_watertight==b.is_watertight))

def main(root):
    results={}
    for obj in ("chair","flamingo"):
        base=mesh(root/obj/"t2-b4096-r1"/"model.glb")
        results[obj]={}
        for cfg in ("t2-b4096","t2-b8192","t4-b8192"):
            rows=[]
            for i in (1,2):
                d=root/obj/(cfg+"-r"+str(i))
                report=json.loads((d/"full-report.json").read_text())
                validator=json.loads((d/"validator.json").read_text())
                rows.append({**report,**equivalent(base,mesh(d/"model.glb")),"validator_errors":validator["issues"]["numErrors"]})
            results[obj][cfg]={"runs":rows,"median_seconds":statistics.median(x["end_to_end_seconds_excluding_download"] for x in rows),"median_density_seconds":statistics.median(x["density_seconds"] for x in rows),"max_rss_mib":max(x["peak_rss_mib"] for x in rows),"numeric_equivalence":all(x["equivalent"] and x["validator_errors"]==0 for x in rows)}
        ref=results[obj]["t2-b4096"]["median_seconds"]
        for cfg,row in results[obj].items():row["speedup"]=ref/row["median_seconds"]
    (root/"comparison.json").write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);main(p.parse_args().root)
