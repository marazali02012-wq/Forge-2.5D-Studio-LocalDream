"""F01.10 typewriter: are the main part's tunnels noise or real structure? Voxelise the largest part,
close by 0/1/2 voxels and re-measure the Euler number and the deviation from the raw surface.
Usage: python typewriter_topology_probe.py RAW.glb RESOLUTION  (trimesh, scikit-image, SciPy)"""
import sys,time,json,numpy as np,trimesh
from scipy import ndimage
from skimage import measure
t=time.time()
m=trimesh.load(sys.argv[1],force='mesh'); parts=m.split(only_watertight=False)
main=max(parts,key=lambda p:len(p.faces)); print('main faces',len(main.faces),'euler',main.euler_number,'load',round(time.time()-t))
ext=main.extents.max(); res=int(sys.argv[2]); pitch=ext/res
# surface voxels by dense sampling
pts,_=trimesh.sample.sample_surface_even(main, 12_000_000, radius=pitch*0.3) if False else trimesh.sample.sample_surface(main, 15_000_000)
lo=main.bounds[0]-3*pitch; idx=np.floor((pts-lo)/pitch).astype(int); shape=idx.max(0)+4
g=np.zeros(shape,bool); g[idx[:,0],idx[:,1],idx[:,2]]=True
solid=ndimage.binary_fill_holes(g); print('voxels',shape,'fill',round(time.time()-t))
out={}
for k in [0,1,2]:
    v=ndimage.binary_closing(solid,iterations=k) if k else solid
    verts,faces,_,_=measure.marching_cubes(v.astype(np.float32),0.5)
    mm=trimesh.Trimesh(verts*pitch+lo,faces,process=True)
    comps=mm.split(only_watertight=False); big=max(comps,key=lambda c:len(c.faces))
    # deviation vs raw main
    from scipy.spatial import cKDTree
    ref=main.sample(3_000_000); q=big.sample(200000); d,_=cKDTree(ref).query(q); d2,_=cKDTree(big.sample(3_000_000)).query(main.sample(200000))
    out[k]=dict(euler=int(big.euler_number),faces=len(big.faces),comps=len(comps),dev_p99_pct=round(float(np.percentile(d,99)/np.linalg.norm(main.extents)*100),3),back_p99_pct=round(float(np.percentile(d2,99)/np.linalg.norm(main.extents)*100),3),back_max_pct=round(float(d2.max()/np.linalg.norm(main.extents)*100),3))
    print(k,out[k],round(time.time()-t))
