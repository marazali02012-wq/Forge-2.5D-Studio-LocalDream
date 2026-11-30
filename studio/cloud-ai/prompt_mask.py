"""CPU GrabCut proposal from explicit region/positive/negative reviewer cues.
This is not automatic semantic segmentation or production approval.
"""
import cv2
import numpy as np


def propose(rgb, alpha, region, keep, drop, max_removed=.25):
    rgb=np.asarray(rgb); a=np.asarray(alpha,dtype=np.float32)
    region,keep,drop=map(np.asarray,(region,keep,drop))
    if (a.ndim!=2 or rgb.shape!=(*a.shape,3) or rgb.dtype!=np.uint8
        or min(a.shape)<8 or a.size>12_000_000 or not np.isfinite(a).all()
        or np.any((a<0)|(a>1)) or any(m.shape!=a.shape or m.dtype!=bool for m in (region,keep,drop))
        or not 0<max_removed<=.4 or (keep&drop).any() or ((keep|drop)&~region).any()
        or (keep&(a>.5)).sum()<5 or (drop&(a>.05)).sum()<5):
        raise ValueError('invalid prompt masks')
    # Preserve alpha outside the review region; never add foreground.
    mask=np.full(a.shape,cv2.GC_BGD,np.uint8)
    mask[a>.05]=cv2.GC_PR_FGD
    mask[(a>.5)&~region]=cv2.GC_FGD
    mask[keep&(a>.05)]=cv2.GC_FGD
    mask[drop]=cv2.GC_BGD
    bg=np.zeros((1,65),np.float64);fg=bg.copy()
    try:
        cv2.grabCut(np.ascontiguousarray(rgb),mask,None,bg,fg,3,cv2.GC_INIT_WITH_MASK)
    except cv2.error as exc:
        raise ValueError('GrabCut rejected input') from exc
    remove=region&~keep&np.isin(mask,[cv2.GC_BGD,cv2.GC_PR_BGD])
    out=np.where(remove,0,a)
    frac=float((a.sum(dtype=np.float64)-out.sum(dtype=np.float64))/a.sum(dtype=np.float64))
    if frac>max_removed or not (out>.5).any():raise ValueError('removal exceeds review budget')
    return out,dict(decision='review_only',method='grabcut',removed_alpha_fraction=frac,removed_pixels=int(((a>0)&remove).sum()))
