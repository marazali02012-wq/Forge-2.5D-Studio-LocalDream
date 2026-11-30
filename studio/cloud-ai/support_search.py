"""Bounded reviewer-directed cut search, never a semantic or production approval."""
import numpy as np
from support_local import local_cut


def search_cut(mesh, x0, x1, left, right, expected_loops):
    left,right=list(left),list(right)
    if (not left or not right or len(left)*len(right)>64 or not isinstance(expected_loops,int)
        or not 1<=expected_loops<=16 or not np.isfinite(left+right).all()
        or any(not 0<f<=.06 for f in left+right)):
        raise ValueError('invalid bounded review search')
    best=None; ranking=None; rows=[]
    for a in sorted(set(left)):
        for b in sorted(set(right)):
            row=dict(left_fraction=a,right_fraction=b)
            rows.append(row)
            try:
                candidate,info=local_cut(mesh,x0,x1,a,b)
            except ValueError as exc:
                row.update(accepted=False,reason=str(exc));continue
            row.update(info)
            row['accepted']=bool(info['loops']==expected_loops and 0<info['volume_ratio']<=1.000001 and len(candidate.vertices)<=30000 and len(candidate.faces)<=60000)
            if not row['accepted']:continue
            key=(max(a,b),a+b,-info['volume_ratio'])
            if ranking is None or key<ranking:best=(candidate,row.copy());ranking=key
    if best is None:raise ValueError('no candidate meets review constraints')
    return best[0],dict(decision='review_only',selected=best[1],trials=rows)
