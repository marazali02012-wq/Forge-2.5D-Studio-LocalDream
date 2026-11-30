"""Experimental two-zone support cut, with explicit user/reviewer-selected heights.
Geometry-only candidate: no semantic, texture or production acceptance.
"""
import numpy as np
from support_cut import cut_candidate


def local_cut(mesh, x0, x1, left_fraction, right_fraction):
    if not np.isfinite([x0,x1,left_fraction,right_fraction]).all() or not x0<x1 or not (0<left_fraction<=.06 and 0<right_fraction<=.06):
        raise ValueError('invalid cut zones')
    h=float(mesh.extents[1]); base=float(mesh.bounds[0,1])
    if h<=1e-10:raise ValueError('degenerate height')
    def offset(x):return h*(left_fraction+(right_fraction-left_fraction)*np.clip((x-x0)/(x1-x0),0,1))
    # The transition must be empty around both cuts; no sloped or warped caps.
    tri=mesh.triangles
    transition=(tri[:,:,0].min(1)<x1)&(tri[:,:,0].max(1)>x0)
    if np.any(transition&(tri[:,:,1].min(1)<=base+h*max(left_fraction,right_fraction)+1e-7)):
        raise ValueError('geometry crosses cut transition')
    warped=mesh.copy();v=warped.vertices.copy();v[:,1]-=offset(v[:,0]);warped.vertices=v
    fraction=(base-warped.bounds[0,1])/warped.extents[1]
    out,report=cut_candidate(warped,float(fraction))
    v=out.vertices.copy();v[:,1]+=offset(v[:,0]);out.vertices=v
    if not out.is_watertight or not out.is_winding_consistent or out.volume<=0:
        raise ValueError('restored topology rejected')
    report.update(left_fraction=left_fraction,right_fraction=right_fraction,transition=[x0,x1],volume_ratio=float(out.volume/mesh.volume),decision='review_only')
    return out,report
