"""Same-ray TripoSR native radiance vs vertex-colored GLB, isolated 128 lab."""
import hashlib, json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
from scipy.ndimage import binary_erosion
import torch, trimesh
import cpu_probe as c
from tsr.utils import get_spherical_cameras

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def enc(x):return np.where(x<=.0031308,12.92*x,1.055*np.maximum(x,0)**(1/2.4)-.055)
def dec(x):return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)

def raster(v,faces,colors,o,rays):
    h,w=rays.shape[:2]
    f=-o/np.linalg.norm(o)
    q=rays/(rays@f)[...,None]
    a,b=q[0,1]-q[0,0],q[1,0]-q[0,0]
    dual=np.linalg.pinv(np.stack((a,b),axis=1))
    z=(v-o)@f
    if np.min(z)<=0:raise ValueError("behind camera")
    xy=((v-o)/z[:,None]-q[0,0])@dual.T
    depths=np.full((h,w),np.inf)
    out=np.ones((h,w,6))
    payload=np.concatenate((colors,dec(colors)),axis=1)
    for tri in faces:
        p=xy[tri]
        x0,y0=np.maximum(np.ceil(p.min(0)).astype(int),0)
        x1,y1=np.minimum(np.floor(p.max(0)).astype(int),[w-1,h-1])
        if x1<x0 or y1<y0:continue
        x,y=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1))
        (ax,ay),(bx,by)=p[1:]-p[0]; det=ax*by-ay*bx
        if abs(det)<1e-10:continue
        u=((x-p[0,0])*by-(y-p[0,1])*bx)/det
        t=(ax*(y-p[0,1])-ay*(x-p[0,0]))/det
        weights=np.stack([1-u-t,u,t],axis=-1)
        inv=weights/z[tri]; s=inv.sum(-1)
        d=np.divide(1.,s,out=np.full_like(s,np.inf),where=s>0)
        yes=(weights.min(-1)>=-1e-7)&(d<depths[y,x])
        if yes.any():
            yy,xx=y[yes],x[yes]
            depths[yy,xx]=d[yes]
            out[yy,xx]=(inv[yes]/s[yes,None])@payload[tri]
    return out,np.isfinite(depths)

def png(path,a):
    Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8)).save(path)

def run(d):
    if os.getenv("HF_HUB_OFFLINE")!="1" or sha(c.__file__)!="71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf":
        raise ValueError("Use the exact pinned offline production core")
    torch.set_num_threads(4)
    model=c.load_model(os.environ["FORGE_MODEL_PATH"])
    original=model.extract_mesh; captured=[]
    def collect(z,*args,**kw):
        captured.append(z.detach())
        return original(z,*args,**kw)
    model.extract_mesh=collect
    # Two opposite controls and the actual source-side +X all use native cameras.
    origins,rays=get_spherical_cameras(4,0.,1.9,40.,128,128)
    output=[]
    for label, photo_hash in (("iso_house","b6063cbbc55b9aa4a4785ddbfcd13ca86fb07eca5a4ea7f9dda5eebcf7c17765"),("flamingo","962d39dc6f1673e1c1d5a747e01325682ecf3df45f31fc3e5191f18bc5aa1274")):
        case=d/label;case.mkdir()
        photo=d/"source"/(label+".png")
        assert sha(photo)==photo_hash
        with Image.open(photo) as im:
            im=ImageOps.exif_transpose(im).convert("RGBA")
            im.thumbnail((768,768));im.save(case/"request.png")
        c.generate(case,case/"request.png",128,False)
        glb=case/"generated.glb"
        digest=sha(glb)
        s=trimesh.load(glb,force="scene",process=False);m=s.to_geometry()
        colors=m.visual.vertex_colors[:,:3].astype(float)/255.
        z=captured.pop()[0]
        for ix in (0,1,2):
            with torch.inference_mode():
                native=model.renderer(model.decoder,z,origins[ix],rays[ix]).detach().numpy()
            vals,mask=raster(m.vertices,m.faces,colors,origins[ix,0,0].numpy(),rays[ix].numpy())
            rendered=enc(vals[:,:,:3])
            cand=enc(vals[:,:,3:])
            # Interior-only masks reduce silhouettes, mutual occlusion and white volume background.
            cover=mask & (native.min(2)<.94)
            hi=binary_erosion(cover,iterations=3)
            if hi.sum()<130:raise ValueError("Insufficient shared interior pixels")
            delta=lambda arr,region:round(float(np.mean(np.abs(arr[region]-native[region]))*255),3) if region.any() else None
            row={"subject":label,"photo_sha256":photo_hash,"degrees":ix*90,"glb_sha256":digest,"interior_pixels":int(hi.sum()),
                 "screen_mae_stock":delta(rendered,hi),"screen_mae_decode_before_export":delta(cand,hi),
                 "stock_inner_6px":delta(rendered,binary_erosion(cover,iterations=6)),
                 "decode_inner_6px":delta(cand,binary_erosion(cover,iterations=6))}
            output.append(row);print(json.dumps(row),flush=True)
            for name,arr in [("native",native),("stock",rendered),("decode",cand)]:
                png(case/f"{ix}-{name}.png",arr)
            Image.fromarray(hi.astype(np.uint8)*255).save(case/f"{ix}-mask.png")
            (d/"progress.json").write_text(json.dumps(output,indent=2)+"\n")
    (d/"results.json").write_text(json.dumps(output,indent=2)+"\n")

if __name__=="__main__":run(Path(sys.argv[1]))



