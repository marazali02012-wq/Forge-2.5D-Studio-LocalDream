"""Conservative bottom-surface review; never removes geometry automatically.
Input is an oriented Y-up triangle mesh, with shared vertex indices.
The lowest band can be intentional (shoe soles, statue bases, furniture).
"""
import numpy as np


def review_support(vertices, faces, band=.02, flatness=.85):
    v=np.asarray(vertices,dtype=float)
    f=np.asarray(faces)
    if (v.ndim!=2 or v.shape[1]!=3 or len(v)<3 or not np.isfinite(v).all()
        or f.ndim!=2 or f.shape[1]!=3 or not len(f) or f.dtype.kind not in 'iu'
        or f.min()<0 or f.max()>=len(v) or not 0<band<=.05 or not .7<=flatness<=1):
        raise ValueError('invalid oriented mesh or review thresholds')
    height=float(np.ptp(v[:,1]))
    if height<=1e-10:raise ValueError('degenerate vertical extent')
    tri=v[f]
    cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    twice_area=np.linalg.norm(cross,axis=1)
    normal_y=np.divide(abs(cross[:,1]),twice_area,out=np.zeros(len(f)),where=twice_area>1e-12)
    low=(tri[:,:,1].max(1)-v[:,1].min())/height<=band
    mask=low&(normal_y>=flatness)&(twice_area>1e-12)
    def boundary(faces):
        edges=np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]),axis=0)
        edges,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
        return set(map(tuple,edges[counts==1]))
    before=boundary(f); after=boundary(f[~mask]); added=after-before
    return mask,dict(decision='review_only',candidate_faces=int(mask.sum()),total_faces=len(f),
        candidate_area_fraction=float(twice_area[mask].sum()/max(twice_area.sum(),1e-12)),
        original_boundary_edges=len(before),remaining_boundary_edges=len(after),new_boundary_edges=len(added),
        band=band,flatness=flatness)
