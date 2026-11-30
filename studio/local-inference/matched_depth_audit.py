"""Matched-source relative depth audit. No mesh deformation or production changes."""
import hashlib,json,time,urllib.request
from pathlib import Path
import numpy as np
import onnxruntime as ort
import trimesh
from PIL import Image,ImageDraw
from scipy.ndimage import binary_erosion
from scipy.stats import spearmanr
from numba import njit
from transformers import AutoImageProcessor

ROOT=Path("matched-depth");ROOT.mkdir(exist_ok=True)
PINS=[
 ("depth","onnx-community/depth-anything-v2-small","4472b7362082ad9968fee890ca0f1e5aca36b93d","onnx/model_uint8.onnx",27258801,"fcf51f1b230362b28690bb9d1809bf0431f29cad20534e3f589bd7285547f20d"),
 ("moge","Ruicheng/moge-2-vits-normal-onnx","e50ffda41565591092adea54c6ac83d6212e1e23","model.onnx",140852051,"24eacb5dc7a2c54c7bc98f7de085ffbed79ad006ea5b664c2c2cdc02ff3a52f0")]
def get(url,size,sha,path):
    with urllib.request.urlopen(url,timeout=120) as f: data=f.read(size+1)
    assert len(data)==size and hashlib.sha256(data).hexdigest()==sha
    path.write_bytes(data)
def session(pin):
    name,repo,rev,file,size,sha=pin
    base=f"https://huggingface.co/{repo}/resolve/{rev}/"
    root=Path("/tmp")/("matched-"+name);root.mkdir(exist_ok=True)
    get(base+file,size,sha,root/"model.onnx")
    if name=="depth":
        for n in ("preprocessor_config.json","config.json"):
            with urllib.request.urlopen(base+n,timeout=30) as f: data=f.read(100000)
            json.loads(data);(root/n).write_bytes(data)
    opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
    s=ort.InferenceSession(str(root/"model.onnx"),sess_options=opts,providers=["CPUExecutionProvider"])
    return s,root
@njit
def raster(v,f,size):
    z=np.full((size,size),-np.inf)
    for i in range(len(f)):
        a,b,c=v[f[i,0]],v[f[i,1]],v[f[i,2]]
        den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-12:continue
        for y in range(max(0,int(np.floor(min(a[1],b[1],c[1])))),min(size,int(np.ceil(max(a[1],b[1],c[1])))+1)):
            for x in range(max(0,int(np.floor(min(a[0],b[0],c[0])))),min(size,int(np.ceil(max(a[0],b[0],c[0])))+1)):
                u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den
                w=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den
                if u>=-1e-8 and w>=-1e-8 and u+w<=1+1e-8:
                    d=u*a[2]+w*b[2]+(1-u-w)*c[2]
                    if d>z[y,x]:z[y,x]=d
    return z
def project(v,faces,yaw,pitch,mask):
    a,b=np.deg2rad([yaw,pitch])
    ry=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
    rx=np.array([[1,0,0],[0,np.cos(b),-np.sin(b)],[0,np.sin(b),np.cos(b)]])
    q=v@(rx@ry).T
    lo=q[:,:2].min(0);hi=q[:,:2].max(0);yy,xx=np.nonzero(mask)
    scale=(yy.max()-yy.min()+1)/max(hi[1]-lo[1],1e-8)
    center=(lo+hi)/2
    q[:,0]=(q[:,0]-center[0])*scale+(xx.min()+xx.max()+1)/2
    q[:,1]=-(q[:,1]-center[1])*scale+(yy.min()+yy.max()+1)/2
    return raster(q,faces,mask.shape[0])
def resize(a,n,nearest=False):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((n,n),Image.Resampling.NEAREST if nearest else Image.Resampling.BILINEAR))
def iou(a,b):return float((a&b).sum()/max(1,(a|b).sum()))
def rho(a,b,m):
    if m.sum()<100:return None
    v=float(spearmanr(a[m],b[m]).statistic)
    return v if np.isfinite(v) else None
def gray(a,mask):
    m=mask&np.isfinite(a);o=np.zeros(a.shape,np.uint8)
    if m.any():
        l,h=np.percentile(a[m],[2,98])
        o[m]=np.round(np.clip((a[m]-l)/max(h-l,1e-8),0,1)*255).astype(np.uint8)
    return Image.fromarray(o).convert("RGB")
def main():
    n=192
    d,dp=session(PINS[0]);m,_=session(PINS[1])
    proc=AutoImageProcessor.from_pretrained(dp,local_files_only=True,trust_remote_code=False)
    assert {a.name for a in m.get_inputs()}=={"image","num_tokens"}
    assert {"points","normal","mask"}.issubset({a.name for a in m.get_outputs()})
    # Check depth raster front-most triangle, not a silhouette-only raster.
    vs=np.array([[1.,1.,1.],[8.,1.,1.],[1.,8.,1.],[1.,1.,3.],[8.,1.,3.],[1.,8.,3.]])
    zs=raster(vs,np.array([[0,1,2],[3,4,5]],np.int64),10)
    assert zs[2,2]==3 and not np.isfinite(zs[9,9])
    rows=[]
    for name in ("chair-predicted","horse-predicted","robot-predicted","police_woman-predicted"):
        folder=Path("prior")/name
        source=Image.open(folder/"source.png").convert("RGB");assert source.size==(512,512)
        # Exact encoder alpha framing, independent of AI depth predictions.
        rgba=Image.open(folder/"input-rgba.png").convert("RGBA")
        bbox=rgba.getchannel("A").point(lambda x:255 if x>=13 else 0).getbbox();assert bbox
        rgba=rgba.crop(bbox);factor=435/max(rgba.size)
        rgba=rgba.resize(tuple(max(1,round(x*factor)) for x in rgba.size),Image.Resampling.LANCZOS)
        recon=Image.new("RGB",(512,512),(128,128,128));offset=((512-rgba.width)//2,(512-rgba.height)//2);recon.paste(rgba,offset,rgba)
        assert np.array_equal(np.asarray(source),np.asarray(recon)),name
        alpha=Image.new("L",(512,512));alpha.paste(rgba.getchannel("A"),offset)
        mask=resize(np.asarray(alpha),n)>=128
        mesh=trimesh.load(folder/"model.glb",force="mesh",process=False)
        v=np.asarray(mesh.vertices,dtype=np.float64);f=np.asarray(mesh.faces,dtype=np.int64)
        assert mesh.is_watertight and np.isfinite(v).all()
        candidates=[]
        for yaw in (0,90,180,270):
            for pitch in (-20,-10,0,10,20,30,40):
                z=project(v,f,yaw,pitch,mask)
                candidates.append((iou(mask,np.isfinite(z)),yaw,pitch,z))
        score,yaw,pitch,z=max(candidates,key=lambda x:x[0]);meshmask=np.isfinite(z)
        start=time.monotonic()
        din=proc(images=source,return_tensors="np")["pixel_values"].astype(np.float32)
        depth=resize(d.run(None,{d.get_inputs()[0].name:din})[0].squeeze(),n)
        ds=time.monotonic()-start
        start=time.monotonic()
        rgb=np.asarray(source,np.float32).transpose(2,0,1)[None]/255
        out=dict(zip([x.name for x in m.get_outputs()],m.run(None,{"image":rgb,"num_tokens":np.asarray(1800,np.int64)})))
        ms=time.monotonic()-start
        mz=resize(-np.asarray(out["points"]).squeeze()[...,2],n)
        mm=resize(np.asarray(out["mask"]).squeeze(),n)>=.5
        valid=binary_erosion(mask&meshmask&mm,iterations=2)&np.isfinite(mz)&np.isfinite(depth)
        assert valid.sum()>100
        # Independent rank agreement; no metric scale/absolute distance claim.
        agreement=rho(depth,mz,valid);ra=rho(depth,z,valid);rb=rho(mz,z,valid)
        missing=mask&~meshmask
        normal=np.asarray(out["normal"]).squeeze()
        normal_img=Image.fromarray(np.round(np.clip(normal*.5+.5,0,1)*255).astype(np.uint8)).resize((n,n))
        overlay=np.asarray(source.resize((n,n))).copy();overlay[missing]=[225,45,55]
        panel=Image.new("RGB",(n*6,n+24),(22,25,30));draw=ImageDraw.Draw(panel)
        for j,(label,img) in enumerate([("source",source.resize((n,n))),("GLB depth",gray(z,meshmask)),("Depth Anything",gray(depth,mask)),("MoGe depth",gray(mz,mask&mm)),("MoGe normal",normal_img),("missing pixels",Image.fromarray(overlay))]):
            panel.paste(img,(j*n,24));draw.text((j*n+2,4),label,fill="white")
        panel.save(ROOT/(name+".png"))
        np.savez_compressed(ROOT/(name+".npz"),mesh_depth=z,depth_anything=depth,moge_depth=mz,source_mask=mask,mesh_mask=meshmask,moge_mask=mm)
        row={"case":name,"source_sha256":hashlib.sha256((folder/"source.png").read_bytes()).hexdigest(),"glb_sha256":hashlib.sha256((folder/"model.glb").read_bytes()).hexdigest(),"silhouette_iou":score,"yaw":yaw,"pitch":pitch,"valid_pixels":int(valid.sum()),"missing_pixels":int(missing.sum()),"missing_moge_valid_fraction":float((missing&mm).sum()/max(1,missing.sum())),"depth_model_rank_agreement":agreement,"mesh_vs_depth_anything_rank":ra,"mesh_vs_moge_rank":rb,"depth_seconds":ds,"moge_seconds":ms,"mesh_changed":False}
        rows.append(row);print(json.dumps(row),flush=True)
    assert len(rows)==4
    (ROOT/"report.json").write_text(json.dumps({"cases":rows,"actual_glb":True,"same_source_frame":True,"pose_fit_silhouette_only":True,"ground_truth_depth":False,"quality_gain_verified":False,"geometry_changed":False,"physical_android":False},indent=2))
if __name__=="__main__":main()
