"""Optional fast local cutout for F01 lab; never the default quality engine.
U2NetP (Apache-2.0 upstream), ONNX release from rembg. Verify pinned bytes.
"""
import argparse,hashlib,json,time,urllib.request
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps

SHA='309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8'
URL='https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx'

def model_file(path):
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with urllib.request.urlopen(URL,timeout=60) as r: data=r.read(6_000_001)
        if hashlib.sha256(data).hexdigest()!=SHA:raise ValueError('weight integrity failure')
        path.write_bytes(data)
    if path.stat().st_size>6_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=SHA:raise ValueError('weight integrity failure')
    return path

def session(path):
    import onnxruntime as ort
    o=ort.SessionOptions();o.intra_op_num_threads=2;o.inter_op_num_threads=1
    return ort.InferenceSession(str(model_file(path)),sess_options=o,providers=['CPUExecutionProvider'])

def predict(im,s,runtime="ort"):
    data=np.asarray(im.resize((320,320),Image.Resampling.LANCZOS),dtype=np.float32)
    data/=max(float(data.max()),1)
    data=(data-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
    x=np.ascontiguousarray(data.transpose(2,0,1)[None])
    pred=np.asarray(s.run(None,{s.get_inputs()[0].name:x})[0] if runtime=="ort" else s(x),dtype=np.float32).squeeze()
    if pred.shape!=(320,320):raise ValueError("invalid output shape")
    if not np.isfinite(pred).all() or pred.max()-pred.min()<1e-8:raise ValueError('invalid mask')
    pred=(pred-pred.min())/(pred.max()-pred.min())
    return Image.fromarray(np.rint(pred*255).astype(np.uint8)).resize(im.size,Image.Resampling.LANCZOS)

def compose(im,mask):
    if im.mode!='RGB' or mask.mode!='L' or im.size!=mask.size:raise ValueError('RGB/alpha contract mismatch')
    a=np.asarray(mask); fg=float((a>=128).mean()); transparent=float((a<13).mean())
    if not .01<fg<.85 or transparent<.03:raise ValueError('empty or whole-page cutout; use quality engine or manual review')
    result=im.copy();result.putalpha(mask)
    # No automatic quality approval: valid mask area does not prove correct subject.
    return result,{'foreground_share':fg,'transparent_share':transparent,'requires_visual_review':True,'quality_approved':False,'engine':'u2netp-fast-lab'}

def run(source,out,weights,runtime="ort"):
    with Image.open(source) as f:
        if f.width*f.height>12_000_000:raise ValueError('image too large')
        im=ImageOps.exif_transpose(f).convert('RGB')
    t=time.perf_counter()
    if runtime=="ort":s=session(weights);size=weights.stat().st_size
    else:
        from mobile_cutout_runtime import prepare
        s,size=prepare(weights,runtime)
    load=time.perf_counter()-t
    t=time.perf_counter();mask=predict(im,s,runtime);elapsed=time.perf_counter()-t
    result,report=compose(im,mask)
    out.parent.mkdir(parents=True,exist_ok=True);result.save(out,format='PNG')
    report.update(load_seconds=load,seconds=elapsed,model_sha256=SHA,model_bytes=size,runtime=runtime)
    out.with_suffix(out.suffix+'.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('out',type=Path);p.add_argument('--weights',type=Path,required=True);p.add_argument("--runtime",choices=["ort","mnn","ncnn"],default="ort");a=p.parse_args();run(a.source,a.out,a.weights,a.runtime)
