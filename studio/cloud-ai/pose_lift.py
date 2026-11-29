"""Experimental 2D-to-3D joint candidates; no rig or anatomical approval.
Inputs must share Forge's engine-mask pixel coordinates and oriented GLB frame.
"""
import numpy as np


def lift_points(vertices, faces, mask, keypoints, pitch=0., min_score=.5):
    v = np.asarray(vertices, float)
    f = np.asarray(faces)
    mask = np.asarray(mask, bool)
    k = np.asarray(keypoints, float)
    if (v.ndim != 2 or v.shape[1] != 3 or not len(v) or not np.isfinite(v).all()
        or f.ndim != 2 or f.shape[1] != 3 or not len(f) or f.dtype.kind not in 'iu'
        or f.min() < 0 or f.max() >= len(v) or mask.ndim != 2 or not mask.any()
        or k.ndim != 2 or k.shape[1] != 3 or not np.isfinite(k).all()
        or not np.isfinite(pitch) or abs(pitch) > 40 or not 0 <= min_score <= 1):
        raise ValueError('invalid mesh, engine mask, camera or keypoints')
    # Same orthographic convention as forge_orient.posed(yaw=0).
    p = np.deg2rad(pitch)
    posed = v.copy()
    posed[:, 1] = v[:, 1]*np.cos(p) - v[:, 2]*np.sin(p)
    lo, hi = posed[:, :2].min(0), posed[:, :2].max(0)
    rows, cols = np.nonzero(mask)
    if hi[1] - lo[1] <= 1e-12:
        raise ValueError('degenerate projected height')
    scale = (rows.max()-rows.min()+1)/(hi[1]-lo[1])
    cx = (cols.min()+cols.max()+1)/2
    xy = np.column_stack((cx+(posed[:,0]-(lo[0]+hi[0])/2)*scale,
                          rows.min()+(hi[1]-posed[:,1])*scale))
    tri = xy[f]
    a, b, c = tri[:,0], tri[:,1], tri[:,2]
    u, w = b-a, c-a
    det = u[:,0]*w[:,1]-u[:,1]*w[:,0]
    valid = np.abs(det) > 1e-10
    safe = np.where(valid, det, 1.)
    eps = max(np.ptp(v, axis=0).max()*1e-6, 1e-12)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    edges = np.concatenate((f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]))
    graph = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])),
                       shape=(len(v), len(v))).tocsr()
    _, components = connected_components(graph, directed=False)
    face_components = components[f[:, 0]]
    results = []
    for x, y, score in k:
        row = {'score':float(score), 'position':None, 'status':'low_confidence'}
        results.append(row)
        if score < min_score or score > 1:
            continue
        ix, iy = int(np.floor(x)), int(np.floor(y))
        if not (0 <= ix < mask.shape[1] and 0 <= iy < mask.shape[0] and mask[iy,ix]):
            row['status'] = 'outside_mask'; continue
        d = np.array([x,y])-a
        s = (d[:,0]*w[:,1]-d[:,1]*w[:,0])/safe
        t = (u[:,0]*d[:,1]-u[:,1]*d[:,0])/safe
        hits = valid & (s >= -1e-8) & (t >= -1e-8) & (s+t <= 1+1e-8)
        ztri = posed[f[hits],2]
        z = np.sort(ztri[:,0]*(1-s[hits]-t[hits])+ztri[:,1]*s[hits]+ztri[:,2]*t[hits])
        distinct = z[np.r_[True, np.diff(z)>eps]] if len(z) else z
        row['surface_hits'] = int(len(distinct))
        # Multiple disjoint surfaces/occlusions and open meshes are ambiguous.
        if len(distinct) != 2 or len(np.unique(face_components[hits])) != 1:
            row['status'] = 'ambiguous_depth'; continue
        depth = float(np.mean(distinct))
        wx = (x-cx)/scale+(lo[0]+hi[0])/2
        wy = (hi[1]-(y-rows.min())/scale+depth*np.sin(p))/np.cos(p)
        row.update(status='candidate', position=[float(wx),float(wy),depth],
                   thickness=float(distinct[1]-distinct[0]))
    return results


def self_test():
    v = np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]])
    f = np.array([[0,1,2],[0,2,3],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
    mask = np.ones((100,100),bool)
    r = lift_points(v,f,mask,[[50,50,.9],[50,50,.1],[-1,50,.9]])
    assert r[0]['status']=='candidate' and np.allclose(r[0]['position'],[0,0,0])
    assert r[1]['status']=='low_confidence'
    assert r[2]['status']=='outside_mask'
    assert lift_points(v,f[:2],mask,[[50,50,.9]])[0]['status']=='ambiguous_depth'
    vv = np.concatenate([v*.25+[0,0,-.7],v*.25+[0,0,.7]])
    assert lift_points(vv,np.concatenate([f,f+8]),mask,[[50,50,.9]])[0]['status']=='ambiguous_depth'
    assert np.allclose(lift_points(v,f,mask,[[50,50,.9]],pitch=20)[0]['position'],[0,0,0],atol=1e-8)
    print('6/6 synthetic assertions passed; no real character approval')


if __name__ == '__main__':
    self_test()
