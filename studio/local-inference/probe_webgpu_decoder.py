"""Real image-conditioned TripoSR decoder WebGPU fixture and output audit.
32^3 is diagnostic, not a production quality profile. No user images."""
import argparse,hashlib,json,shutil
from pathlib import Path
import numpy as np
import onnxruntime as ort
from PIL import Image
from skimage.measure import marching_cubes
import trimesh
from probe_full_int8 import REV,PINNED,NAMES,download
N=32
OBJECTS=("chair","flamingo")
def session(p):
    opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
    return ort.InferenceSession(str(p),sess_options=opts,providers=["CPUExecutionProvider"])
def prepare(root,weights,sources):
    root.mkdir(parents=True,exist_ok=True);weights.mkdir(parents=True,exist_ok=True)
    enc,dec=[download(REV,PINNED[n],weights)[0] for n in NAMES]
    shutil.copyfile(dec,root/"decoder.onnx")
    encoder=session(enc);decoder=session(dec)
    axis=np.linspace(-.87,.87,N,dtype=np.float32)
    points=np.stack(np.meshgrid(axis,axis,axis,indexing="ij"),axis=-1).reshape(1,-1,3).astype("<f4")
    points.tofile(root/"points.bin")
    for name in OBJECTS:
        folder=root/name;folder.mkdir(exist_ok=False)
        im=Image.open(sources/(name+".png")).convert("RGBA")
        box=im.getchannel("A").point(lambda v:255 if v>=13 else 0).getbbox()
        if box is None:raise ValueError("empty image")
        im=im.crop(box);scale=435/max(im.size)
        im=im.resize(tuple(max(1,round(x*scale)) for x in im.size),Image.Resampling.LANCZOS)
        canvas=Image.new("RGB",(512,512),(128,128,128));canvas.paste(im,((512-im.width)//2,(512-im.height)//2),im);canvas.save(folder/"source.png")
        x=np.ascontiguousarray(np.asarray(canvas,dtype=np.float32).transpose(2,0,1)[None]/255)
        planes=encoder.run(None,{encoder.get_inputs()[0].name:x})[0]
        if planes.shape!=(1,3,40,64,64) or not np.isfinite(planes).all():raise ValueError("invalid encoder output")
        planes.astype("<f4").tofile(folder/"planes.bin")
        density=[]
        for start in range(0,N**3,4096):
            v=decoder.run(["density"],{"scene_codes":planes,"points":points[:,start:start+4096]})[0]
            density.append(v.reshape(-1))
        field=np.concatenate(density)
        if not np.isfinite(field).all() or not field.min()<20<field.max():raise ValueError("native reference has no surface")
        field.astype("<f4").tofile(folder/"native.bin")
def audit(root):
    report=json.loads((root/"browser-report.json").read_text())
    rows=[]
    for name in OBJECTS:
        folder=root/name;ref=np.fromfile(folder/"native.bin",dtype="<f4")
        if len(ref)!=N**3:raise ValueError("reference shape")
        for kind in ("native","wasm-r1","wasm-r2","webgpu-r1","webgpu-r2"):
            p=folder/(kind+".bin")
            if not p.exists():continue
            field=np.fromfile(p,dtype="<f4")
            if field.shape!=ref.shape or not np.isfinite(field).all():raise ValueError("invalid field")
            delta=np.abs(ref-field)
            agree=float(np.mean((ref>=20)==(field>=20)))
            v,f,_,_=marching_cubes(field.reshape(N,N,N),level=20,spacing=(1.74/(N-1),)*3,allow_degenerate=False)
            m=trimesh.Trimesh(v-.87,f,process=False)
            if m.volume<0:m.invert()
            for angle,axis in [(-np.pi/2,[1,0,0]),(np.pi/2,[0,1,0])]:
                m.apply_transform(trimesh.transformations.rotation_matrix(angle,axis))
            m.export(folder/(kind+".glb"))
            rows.append({"object":name,"backend":kind,"mae":float(delta.mean()),"max_abs":float(delta.max()),"threshold_agreement":agree,"triangles":len(f),"watertight":bool(m.is_watertight),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
    report["geometry_diagnostics"]=rows
    report["physical_gpu_verified"]=False
    report["production_approved"]=False
    (root/"report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    if len(rows)!=10:raise ValueError("incomplete two-object/two-repeat backend test")
    if any(x["threshold_agreement"]<.999 or x["mae"]>.001 for x in rows):raise ValueError("numeric parity gate failed")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["prepare","audit"]);p.add_argument("root",type=Path);p.add_argument("--weights",type=Path);p.add_argument("--sources",type=Path);a=p.parse_args()
    prepare(a.root,a.weights,a.sources) if a.mode=="prepare" else audit(a.root)
