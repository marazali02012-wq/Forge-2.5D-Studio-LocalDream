"""Experimental Y-up bottom cut; geometry only, never production-approved."""
import numpy as np
import trimesh
from shapely import Polygon, constrained_delaunay_triangles
from scipy.spatial import cKDTree


def cut_candidate(mesh, fraction):
    if not 0 < fraction <= .06 or not mesh.is_watertight or not mesh.is_winding_consistent or not np.isfinite(mesh.vertices).all():
        raise ValueError('closed oriented mesh and cut within 6% required')
    y=float(mesh.bounds[0,1]+mesh.extents[1]*fraction)
    m=mesh.slice_plane([0,y,0],[0,1,0],cap=False)
    m.merge_vertices(merge_tex=True,merge_norm=True)
    m.remove_unreferenced_vertices()
    edges,counts=np.unique(m.edges_sorted,axis=0,return_counts=True)
    boundary=edges[counts==1]
    if not len(boundary) or np.any(counts>2):raise ValueError('invalid boundary')
    adj={}
    for a,b in boundary:
        adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
    if any(len(n)!=2 for n in adj.values()) or not np.allclose(m.vertices[list(adj),1],y,atol=1e-7,rtol=0):raise ValueError('non-simple planar boundary')
    unseen=set(adj);loops=[]
    while unseen:
        start=min(unseen);loop=[start];prev=start;cur=adj[start][0]
        while cur!=start:
            if cur in loop:raise ValueError('repeated boundary vertex')
            loop.append(cur);n=adj[cur];prev,cur=cur,n[1] if n[0]==prev else n[0]
        unseen.difference_update(loop);loops.append(loop)
    polys=[Polygon(m.vertices[l][:,[0,2]]) for l in loops]
    if any(not p.is_valid or p.area<=1e-12 for p in polys):raise ValueError('invalid cap polygon')
    if any(a.intersects(b) for i,a in enumerate(polys) for b in polys[i+1:]):raise ValueError('nested or touching loops require separate handling')
    caps=[]
    for loop,poly in zip(loops,polys):
        xy=m.vertices[loop][:,[0,2]];tree=cKDTree(xy)
        for tri in constrained_delaunay_triangles(poly).geoms:
            pts=np.array(tri.exterior.coords)[:3];dist,idx=tree.query(pts)
            if max(dist)>1e-8 or len(set(idx))!=3:raise ValueError('cap introduced vertex')
            ids=np.array(loop)[idx];q=m.vertices[ids];normal=np.cross(q[1]-q[0],q[2]-q[0]);
            if normal[1]>0:ids=ids[[0,2,1]]
            caps.append(ids)
    out=trimesh.Trimesh(vertices=m.vertices,faces=np.vstack([m.faces,caps]),process=False)
    if not out.is_watertight or not out.is_winding_consistent or out.volume<=0:raise ValueError('cap topology rejected')
    return out,dict(decision='review_only',fraction=fraction,cut_y=y,loops=len(loops),cap_faces=len(caps),faces=len(out.faces),vertices=len(out.vertices),volume_ratio=float(out.volume/mesh.volume))
