"""Orthographic nearest-surface recession on real GLBs (not photogrammetry)."""
import json
import math
from pathlib import Path
import sys

import numpy as np
import trimesh

# Fixed, documented windows registered to each mesh's full bounds.
BANDS=[(.35,.48),(.48,.61)]
PANEL=(.20,.47)
RIM=(.59,.76)
CENTER=(.0,.09)

def nearest(triangles, horizontal, vertical):
    z=np.full((len(vertical),len(horizontal)),-np.inf)
    for t in triangles:
        a,b,c=t
        lo=t[:,:2].min(axis=0)-1e-9; hi=t[:,:2].max(axis=0)+1e-9
        i0,i1=np.searchsorted(horizontal,[lo[0],hi[0]])
        j0,j1=np.searchsorted(vertical,[lo[1],hi[1]])
        if i0>=i1 or j0>=j1: continue
        v=b-a; w=c-a
        det=v[0]*w[1]-w[0]*v[1]
        if abs(det)<1e-12:continue
        u=horizontal[None,i0:i1]-a[0]; h=vertical[j0:j1,None]-a[1]
        p=(u*w[1]-h*w[0])/det
        q=(v[0]*h-v[1]*u)/det
        ok=(p>=-1e-8)&(q>=-1e-8)&(p+q<=1+1e-8)
        tdepth=np.where(ok,a[2]+p*v[2]+q*w[2],-np.inf)
        crop=z[j0:j1,i0:i1]
        np.maximum(crop,tdepth,out=crop)
    return z


def median_grid(depth,u,v,height_band,window,side):
    low,high=window
    if side==0: mask=(abs(u)<=high)
    else: mask=(u*side>=low)&(u*side<=high)
    sel=depth[np.ix_((v>=height_band[0])&(v<=height_band[1]),mask)]
    vals=sel[np.isfinite(sel)]
    if vals.size<50 or vals.size<sel.size*.65:
        return None
    return float(np.median(vals))


def angle(mesh,yaw):
    a=math.radians(yaw)
    outward=np.array((math.cos(a),math.sin(a),0))
    right=np.array((-math.sin(a),math.cos(a),0))
    p=mesh.vertices
    h=p[:,2].max()-p[:,2].min()
    assert h>0
    here=p@right
    width=np.ptp(here)
    assert width>0
    horizontal=(here-(here.max()+here.min())*.5)/(width*.5)
    vertical=(p[:,2]-p[:,2].min())/h
    depth=p@outward/h
    coords=np.column_stack((horizontal,vertical,depth))
    u=np.linspace(-1,1,141);v=np.linspace(.28,.68,100)
    z=nearest(coords[mesh.faces],u,v)
    rows=[]
    for band in BANDS:
        center=median_grid(z,u,v,band,CENTER,0)
        r={"height_band":band}
        for side,name in ((-1,"left"),(1,"right")):
            rim=median_grid(z,u,v,band,RIM,side)
            panel=median_grid(z,u,v,band,PANEL,side)
            r[name]=None if None in (rim,panel,center) else round(min(center,rim)-panel,5)
        rows.append(r)
    return rows


def main(root):
    models={"prior_front":(root/"reused/bust.glb",180),
            "near_front":(root/"outputs/near_front.glb",180),
            "side":(root/"outputs/side.glb",180),
            "rear_control":(root/"outputs/rear_control.glb",0)}
    report={}
    for label,(f,yaw) in models.items():
        mesh=trimesh.load(f,force="scene",process=False).to_geometry()
        if not np.isfinite(mesh.vertices).all(): raise ValueError("Non-finite geometry")
        report[label]={"vertices":len(mesh.vertices),"triangles":len(mesh.faces),
            "connected_components":len(mesh.split(only_watertight=False)),
            "watertight":bool(mesh.is_watertight),"xyz_over_zheight":(mesh.extents/mesh.extents[2]).round(5).tolist(),
            "view_basis_degrees":yaw,"camera_uncertainty_scan":{str(d):angle(mesh,yaw+d) for d in (-15,0,15)}}
    print(json.dumps({"interpretation":"Positive depth means a panel is farther from the camera than both rim and support in this mesh; values are height ratios, not real-photo accuracy. +/-15 degrees is sensitivity only.", "models":report},indent=2))

if __name__=="__main__":main(Path(sys.argv[1]))
