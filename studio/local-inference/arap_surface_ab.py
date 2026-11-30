"""Restricted ARAP experiment on verified existing GLBs; no production writes."""
import json,time,hashlib
from pathlib import Path
import numpy as np
import igl
import trimesh
from PIL import Image,ImageDraw
from scipy.ndimage import binary_erosion,map_coordinates
from scipy.stats import spearmanr
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from matched_depth_audit import raster,iou,gray
OUT=Path("arap-evidence");OUT.mkdir(exist_ok=True)
def rotation(yaw,pitch):
    a,b=np.deg2rad([yaw,pitch])
    return np.array([[1,0,0],[0,np.cos(b),-np.sin(b)],[0,np.sin(b),np.cos(b)]])@np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
def frame(v,mask,R):
    q=v@R.T
    lo,hi=q[:,:2].min(0),q[:,:2].max(0);yy,xx=np.nonzero(mask)
    s=(yy.max()-yy.min()+1)/max(hi[1]-lo[1],1e-8)
    c=(lo+hi)/2;cx=(xx.min()+xx.max()+1)/2;cy=(yy.min()+yy.max()+1)/2
    def proj(u):
        r=u@R.T
        r[:,0]=(r[:,0]-c[0])*s+cx;r[:,1]=-(r[:,1]-c[1])*s+cy
        return r
    return proj
def rho(a,b,valid):
    m=valid&np.isfinite(a)&np.isfinite(b)
    if m.sum()<100:return None
    value=float(spearmanr(a[m],b[m]).statistic)
    return value if np.isfinite(value) else None
def geometry(v,u,f,edges):
    n0=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    n1=np.cross(u[f[:,1]]-u[f[:,0]],u[f[:,2]]-u[f[:,0]])
    a0=np.linalg.norm(n0,axis=1);a1=np.linalg.norm(n1,axis=1)
    good=a0>1e-12
    flips=int(np.sum(np.einsum("ij,ij->i",n0[good],n1[good])<=0))
    ar=a1[good]/a0[good]
    l0=np.linalg.norm(v[edges[:,1]]-v[edges[:,0]],axis=1)
    l1=np.linalg.norm(u[edges[:,1]]-u[edges[:,0]],axis=1)
    er=l1[l0>1e-10]/l0[l0>1e-10]
    return {"normal_flips":flips,"new_degenerate":int(np.sum((a1<=1e-12)&good)),"edge_ratio_p01":float(np.quantile(er,.01)),"edge_ratio_p99":float(np.quantile(er,.99)),"area_ratio_p01":float(np.quantile(ar,.01)),"area_ratio_p99":float(np.quantile(ar,.99)),"max_displacement":float(np.linalg.norm(u-v,axis=1).max())}
def run():
    baseline=json.loads(Path("matched/report.json").read_text())
    rows=[]
    for item in baseline["cases"]:
        name=item["case"];folder=Path("prior")/name
        zdata=np.load(Path("matched")/(name+".npz"))
        mesh=trimesh.load(folder/"model.glb",force="mesh",process=False)
        assert hashlib.sha256((folder/"model.glb").read_bytes()).hexdigest()==item["glb_sha256"]
        v=np.ascontiguousarray(mesh.vertices,dtype=np.float64);f=np.ascontiguousarray(mesh.faces,dtype=np.int64)
        mask=zdata["source_mask"];n=mask.shape[0]
        R=rotation(item["yaw"],item["pitch"]);proj=frame(v,mask,R);q=proj(v)
        z=raster(q,f,n);meshmask=np.isfinite(z)
        assert iou(meshmask,zdata["mesh_mask"])>.999
        da=zdata["depth_anything"];mo=zdata["moge_depth"];mm=zdata["moge_mask"]
        valid=binary_erosion(mask&meshmask&mm,iterations=2)&np.isfinite(da)&np.isfinite(mo)
        ra,rb=rho(da,z,valid),rho(mo,z,valid)
        if min(ra,rb)<.6:
            rows.append({"case":name,"status":"skipped_low_depth_agreement","baseline_DA":ra,"baseline_MoGe":rb});continue
        # Robust affine scaling in overlapping visible pixels. Rank agreement is not ground truth.
        def scaled(d):
            dl,dh=np.percentile(d[valid],[10,90]);zl,zh=np.percentile(z[valid],[10,90])
            assert dh>dl and zh>zl
            return (d-dl)*(zh-zl)/(dh-dl)+zl
        d1,d2=scaled(da),scaled(mo)
        target=(d1+d2)/2
        x=np.clip(np.floor(q[:,0]).astype(int),0,n-1);y=np.clip(np.floor(q[:,1]).astype(int),0,n-1)
        diameter=float(np.ptp(v,axis=0).max())
        visible=valid[y,x]&(np.abs(q[:,2]-z[y,x])<diameter*.018)&(np.abs(d1[y,x]-d2[y,x])<diameter*.10)
        desired=np.clip(target[y,x]-q[:,2],-diameter*.025,diameter*.025)
        # At most one handle per 8px image bin; prefer most reliable depth agreement.
        chosen={}
        for i in np.flatnonzero(visible):
            key=(x[i]//8,y[i]//8)
            rank=abs(d1[y[i],x[i]]-d2[y[i],x[i]])+abs(q[i,2]-z[y[i],x[i]])
            if key not in chosen or rank<chosen[key][0]:chosen[key]=(rank,i)
        handles=np.array(sorted([t[1] for t in chosen.values()]),dtype=np.int32)
        if len(handles)<8:
            rows.append({"case":name,"status":"skipped_few_handles","handles":int(len(handles))});continue
        # Sparse rear constraints, and a fixed anchor on every component without a handle.
        edges=np.asarray(mesh.edges_unique,dtype=np.int64)
        graph=coo_matrix((np.ones(len(edges)*2),(np.r_[edges[:,0],edges[:,1]],np.r_[edges[:,1],edges[:,0]])),shape=(len(v),len(v))).tocsr()
        nc,labels=connected_components(graph,directed=False)
        rear=np.flatnonzero(q[:,2]<np.quantile(q[:,2],.18))
        anchors=set(rear[::max(1,len(rear)//150)].tolist())-set(handles.tolist())
        for k in range(nc):
            ids=np.flatnonzero(labels==k)
            if not len(ids):continue
            candidates=np.setdiff1d(ids,handles)
            if len(candidates):anchors.add(int(candidates[np.argmin(q[candidates,2])]))
        b=np.array(sorted(anchors.union(handles.tolist())),np.int32)
        hmask=np.isin(b,handles)
        data=igl.ARAPData()
        data.max_iter=12
        t=time.monotonic()
        igl.arap_precomputation(v,f,3,b,data)
        for amount in (.5,1.0):
            bc=v[b].copy()
            bc[hmask]+=desired[b[hmask],None]*amount*R[2]
            u=np.asarray(igl.arap_solve(np.ascontiguousarray(bc),data,v.copy()))
            assert u.shape==v.shape and np.isfinite(u).all()
            assert np.max(np.linalg.norm(u[b]-bc,axis=1))<diameter*1e-5
            after=raster(proj(u),f,n);newmask=np.isfinite(after)
            a=rho(da,after,valid);m=rho(mo,after,valid)
            g=geometry(v,u,f,edges)
            side=[]
            for yaw in (0,90,180,270):
                sproj=frame(v,mask,rotation(yaw,0))
                side.append(iou(np.isfinite(raster(sproj(v),f,n)),np.isfinite(raster(sproj(u),f,n))))
            candidate=trimesh.Trimesh(vertices=u,faces=f,vertex_colors=mesh.visual.vertex_colors,process=False)
            path=OUT/(name+"-"+str(amount)+".glb");candidate.export(path)
            check=trimesh.load(path,force="mesh",process=False)
            assert np.array_equal(check.faces,f) and np.array_equal(check.visual.vertex_colors,mesh.visual.vertex_colors)
            gate=bool(g["normal_flips"]==0 and g["new_degenerate"]==0 and g["edge_ratio_p01"]>=.8 and g["edge_ratio_p99"]<=1.2 and g["area_ratio_p01"]>=.7 and g["area_ratio_p99"]<=1.4 and min(side)>=.98 and check.is_watertight and a is not None and m is not None and a>=ra+.005 and m>=rb+.005)
            row={"case":name,"amount":amount,"handles":int(len(handles)),"anchors":int(len(b)-len(handles)),"baseline_DA":ra,"baseline_MoGe":rb,"candidate_DA":a,"candidate_MoGe":m,"front_silhouette_preserved":iou(meshmask,newmask),"side_silhouette_min":min(side),"geometry":g,"closed":bool(check.is_watertight),"numeric_gate":gate,"self_intersection_verified":False,"visual_360_verified":False,"quality_approved":False,"elapsed_seconds":time.monotonic()-t}
            rows.append(row);print(json.dumps(row),flush=True)
            panel=Image.new("RGB",(n*4,n+24),(25,25,30));dr=ImageDraw.Draw(panel)
            for j,(title,img) in enumerate([("source",Image.open(folder/"source.png").resize((n,n))),("baseline depth",gray(z,meshmask)),("ARAP depth",gray(after,newmask)),("MoGe reference",gray(mo,mask&mm))]):
                panel.paste(img,(j*n,24));dr.text((j*n+2,4),title,fill="white")
            panel.save(path.with_suffix(".png"))
    (OUT/"report.json").write_text(json.dumps({"cases":rows,"actual_libigl":True,"geometry_changed_in_candidates_only":True,"production_changed":False,"quality_approved":False},indent=2))
if __name__=="__main__":run()
