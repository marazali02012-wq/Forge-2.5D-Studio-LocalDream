"""Real image -> INT8 TripoSR encoder -> field -> colored GLB (lab only).
Contract: https://huggingface.co/fernandotonon/QtMeshEditor-triposr-onnx
MIT upstream Tripo AI & Stability AI. No templates, no Kaggle, no user image.
"""
import argparse, hashlib, json, resource, re, time, urllib.request
from pathlib import Path
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from skimage.measure import marching_cubes
import trimesh

REPO="fernandotonon/QtMeshEditor-triposr-onnx"
BASE="https://huggingface.co"
NAMES=("triposr_encoder_int8.onnx","triposr_decoder.onnx")
REV="01b2f1add36601f964a89fd8a3159919ced4aa40"
PINNED={
    NAMES[0]:{"rfilename":NAMES[0],"size":436065556,"lfs":{"sha256":"0439dd35121fde195e73f93b0d81113be67ef9c1caa1db6498ae6c16e12fe089"}},
    NAMES[1]:{"rfilename":NAMES[1],"size":180692,"lfs":{"sha256":"68ab06fb5ed4646c6dc15293ec83de62ba11d50294030795e860bea96cd81706"}},
}
def download(rev,item,folder,offline=False):
    name=item["rfilename"]
    size=item.get("size")
    expected=(item.get("lfs") or {}).get("sha256")
    if name not in NAMES or not isinstance(size,int) or not 0<size<=500_000_000 or not re.fullmatch(r"[0-9a-f]{64}",expected or ""):
        raise ValueError("model not within pinned LFS limits")
    p=folder/name
    digest=hashlib.sha256(); n=0
    if p.exists() and p.stat().st_size==size:
        with p.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()==expected:
                print("verified cached",name,size,flush=True)
                return p,{"name":name,"bytes":size,"sha256":expected}
    if offline:raise ValueError("offline weight missing or integrity failure: "+name)
    partial=p.with_suffix(".onnx.part")
    with urllib.request.urlopen(f"{BASE}/{REPO}/resolve/{rev}/{name}",timeout=90) as response,partial.open("wb") as f:
        while True:
            chunk=response.read(1024*1024)
            if not chunk:break
            n+=len(chunk)
            if n>size:raise ValueError("oversized weights")
            digest.update(chunk);f.write(chunk)
    if n!=size or digest.hexdigest()!=expected:raise ValueError("model integrity failure")
    partial.replace(p)
    print("verified",name,n,flush=True)
    return p,{"name":name,"bytes":n,"sha256":expected}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--image",type=Path,required=True)
    p.add_argument("--mask",type=Path,help="Real predicted RGBA, same source; must retain meaningful transparency")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--weights",type=Path,required=True)
    p.add_argument("--resolution",type=int,default=96,choices=[64,96,128,192])
    p.add_argument("--threads",type=int,default=2,choices=[1,2,4])
    p.add_argument("--batch",type=int,default=4096,choices=[2048,4096,8192,16384])
    p.add_argument("--threshold",type=float,default=25.0,choices=[15.0,20.0,25.0])
    p.add_argument("--offline",action="store_true",help="Do not contact network; require verified cached weights")
    p.add_argument("--fill-mode",choices=["legacy","fit85"],default="legacy")
    p.add_argument("--field-close",type=int,choices=[0,1],default=0,help="Experimental 3x3x3 density closing; default disabled")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);a.weights.mkdir(parents=True,exist_ok=True)
    started=time.monotonic()
    rev=REV
    files=[]; records=[]
    for n in NAMES:
        f,info=download(rev,PINNED[n],a.weights,offline=a.offline);files.append(f);records.append(info)
    downloaded=time.monotonic()
    original=ImageOps.exif_transpose(Image.open(a.image)).convert("RGBA")
    im=Image.open(a.mask).convert("RGBA") if a.mask else original
    if im.size!=original.size:raise ValueError("mask source dimensions mismatch")
    if a.mask:
        a8=np.asarray(im.getchannel("A"))
        coverage=float((a8>=128).mean())
        if not .01<coverage<.85 or float((a8<13).mean())<.03:raise ValueError("invalid or whole-page mask")
    alpha=im.getchannel("A")
    bbox=alpha.point(lambda x:255 if x>=13 else 0).getbbox()
    if bbox is None:raise ValueError("empty input")
    im=im.crop(bbox)
    cropped_size=im.size
    if a.fill_mode=="fit85":
        scale=435/max(im.size)
        im=im.resize(tuple(max(1,round(x*scale)) for x in im.size),Image.Resampling.LANCZOS)
    else:im.thumbnail((435,435),Image.Resampling.LANCZOS)
    framed_size=im.size
    canvas=Image.new("RGB",(512,512),(128,128,128))
    canvas.paste(im,((512-im.width)//2,(512-im.height)//2),im)
    canvas.save(a.out/"source.png")
    x=np.asarray(canvas,dtype=np.float32).transpose(2,0,1)[None]/255.0
    x=np.ascontiguousarray(x)
    opts=ort.SessionOptions();opts.intra_op_num_threads=a.threads;opts.inter_op_num_threads=1
    enc=ort.InferenceSession(str(files[0]),sess_options=opts,providers=["CPUExecutionProvider"])
    if len(enc.get_inputs())!=1:raise ValueError("unexpected encoder inputs")
    t=time.monotonic()
    planes=enc.run(None,{enc.get_inputs()[0].name:x})[0]
    encode_seconds=time.monotonic()-t
    if planes.shape!=(1,3,40,64,64) or not np.isfinite(planes).all():raise ValueError("invalid triplanes")
    del enc
    dec=ort.InferenceSession(str(files[1]),sess_options=opts,providers=["CPUExecutionProvider"])
    input_names=[v.name for v in dec.get_inputs()];output_names=[v.name for v in dec.get_outputs()]
    if set(input_names)!={"scene_codes","points"} or set(output_names)!={"density","color"}:raise ValueError("decoder contract changed")
    def query(points, color=False):
        points=np.ascontiguousarray(points,dtype=np.float32)[None]
        name="color" if color else "density"
        v=dec.run([name],{"scene_codes":planes,"points":points})[0]
        if v.shape!=(1,points.shape[1],3 if color else 1) or not np.isfinite(v).all():raise ValueError("bad decoder output")
        return v[0]
    n=a.resolution;axis=np.linspace(-.87,.87,n,dtype=np.float32)
    field=np.empty(n**3,dtype=np.float32);batch=a.batch;t=time.monotonic()
    for offset in range(0,len(field),batch):
        k=np.arange(offset,min(offset+batch,len(field)))
        points=np.stack([axis[k//(n*n)],axis[(k//n)%n],axis[k%n]],axis=1)
        field[offset:offset+len(k)]=query(points)[:,0]-a.threshold
    density_seconds=time.monotonic()-t
    field_changed=0;field_close_seconds=0.0
    if a.field_close:
        from scipy.ndimage import grey_closing
        tclose=time.monotonic()
        grid=field.reshape(n,n,n)
        closed=grey_closing(grid,size=(3,3,3),mode="nearest")
        if not np.isfinite(closed).all():raise ValueError("invalid closed density")
        field_changed=int(np.count_nonzero((closed>=0)!=(grid>=0)))
        # Do not let a filter create a surface touching the extraction boundary.
        if any(np.any(np.take(closed,i,axis=ax)>=0) for ax in range(3) for i in (0,-1)):raise ValueError("closing crosses extraction boundary")
        field=closed.ravel();field_close_seconds=time.monotonic()-tclose
    if not (field.min()<0<field.max()):raise ValueError("no real iso surface")
    spacing=1.74/(n-1)
    t=time.monotonic()
    verts,faces,_,_=marching_cubes(field.reshape(n,n,n),level=0,spacing=(spacing,)*3,allow_degenerate=False)
    verts=np.asarray(verts,dtype=np.float32)-.87
    # skimage gradient direction may differ from the reference C++ implementation.
    # Enforce outward winding by checking the actual signed volume.
    colors=np.concatenate([query(verts[i:i+batch],True) for i in range(0,len(verts),batch)])
    if colors.min()<-.001 or colors.max()>1.001:raise ValueError("decoder color contract violated")
    mesh=trimesh.Trimesh(vertices=verts,faces=faces,vertex_colors=np.round(np.clip(colors,0,1)*255).astype(np.uint8),process=False)
    if mesh.volume<0:mesh.invert()
    for angle,axis in [(-np.pi/2,[1,0,0]),(np.pi/2,[0,1,0])]:
        mesh.apply_transform(trimesh.transformations.rotation_matrix(angle,axis))
    mesh.export(a.out/"model.glb")
    model=trimesh.load(a.out/"model.glb",force="mesh",process=False)
    if len(model.faces)==0 or len(model.vertices)==0 or not np.isfinite(model.vertices).all():raise ValueError("GLB reimport failed")
    report={"revision":rev,"offline":a.offline,"weights":records,"source_sha256":hashlib.sha256(a.image.read_bytes()).hexdigest(),"mask_sha256":hashlib.sha256(a.mask.read_bytes()).hexdigest() if a.mask else None,"resolution":n,"field_close":a.field_close,"field_changed_voxels":field_changed,"field_close_seconds":field_close_seconds,"fill_mode":a.fill_mode,"cropped_size":cropped_size,"framed_size":framed_size,"density_threshold":a.threshold,"threads":a.threads,"batch":batch,"encoder_seconds":encode_seconds,"density_seconds":density_seconds,"mesh_and_color_seconds":time.monotonic()-t,"end_to_end_seconds_excluding_download":time.monotonic()-downloaded,"peak_rss_mib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,"vertices":len(model.vertices),"triangles":len(model.faces),"watertight":bool(model.is_watertight),"glb_bytes":(a.out/"model.glb").stat().st_size,"actual_image_to_3d":True,"physical_android":False,"quality_approved":False}
    (a.out/"full-report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report),flush=True)
if __name__=="__main__":main()
