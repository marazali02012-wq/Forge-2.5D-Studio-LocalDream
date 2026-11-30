"""Explicit reviewer-supplied exclusion/protection masks, before 3D inference.
Never guesses which geometry is intentional; output is review-only.
"""
import numpy as np


def refine_alpha(alpha, exclude, protect, max_removed=.25):
    a=np.asarray(alpha,dtype=np.float32)
    e=np.asarray(exclude);p=np.asarray(protect)
    if (a.ndim!=2 or e.shape!=a.shape or p.shape!=a.shape or e.dtype!=bool or p.dtype!=bool
        or not np.isfinite(a).all() or np.any((a<0)|(a>1)) or not np.isfinite(max_removed)
        or not 0<max_removed<=.25 or a.sum()<=0):
        raise ValueError('invalid alpha or review masks')
    remove=e&~p
    out=np.where(remove,0,a)
    frac=float((a.sum(dtype=np.float64)-out.sum(dtype=np.float64))/a.sum(dtype=np.float64))
    if frac>max_removed or not (out>.5).any():
        raise ValueError('exclusion exceeds review budget or removes visible subject')
    return out,dict(decision='review_only',removed_alpha_fraction=frac,
                    removed_pixels=int(((a>0)&remove).sum()),
                    protected_pixels=int(((a>0)&p).sum()))
