"""Controlled alpha benchmark, two backgrounds per object; truth only for scoring."""
import argparse, hashlib, json, resource, time, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

SHA = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"
URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"

def prepare(root, sources):
    valid=[]; rejected=[]
    for src in sources:
        im = Image.open(src).convert("RGBA")
        im.thumbnail((384, 384), Image.Resampling.LANCZOS)
        a = np.asarray(im)
        truth = a[:,:,3]
        if (truth < 13).mean() < .03 or (truth > 242).mean() < .03:
            rejected.append({"source":str(src),"reason":"invalid reference alpha"}); continue
        valid.append(src.stem)
        y,x = np.indices(truth.shape)
        for kind in ("pattern", "gradient"):
            folder = root / (src.stem + "-" + kind)
            folder.mkdir(parents=True, exist_ok=True)
            if kind == "pattern":
                bg = np.stack([70+((x//31+y//29)%2)*110,100+((x//29)%2)*60,125+((y//31)%2)*70], -1)
            else:
                bg = np.stack([35+180*x/max(x.max(),1), 210-140*y/max(y.max(),1), 90+90*(x+y)/max((x+y).max(),1)], -1)
            alpha=truth[:,:,None]/255
            rgb=np.rint(a[:,:,:3]*alpha+bg*(1-alpha)).astype(np.uint8)
            Image.fromarray(rgb).save(folder/"input.png")
            Image.fromarray(truth).save(folder/"truth.png")

    (root/"fixture-manifest.json").write_text(json.dumps({"valid":valid,"rejected":rejected},indent=2))
    if len(set(valid))<5: raise ValueError("need five distinct valid alpha references")

def run(root, model):
    import onnxruntime as ort
    if not model.exists():
        with urllib.request.urlopen(URL, timeout=60) as response:
            model.write_bytes(response.read(6_000_001))
    if hashlib.sha256(model.read_bytes()).hexdigest()!=SHA:
        raise ValueError("U2NetP digest mismatch")
    opt=ort.SessionOptions(); opt.intra_op_num_threads=2; opt.inter_op_num_threads=1
    t=time.perf_counter()
    sess=ort.InferenceSession(str(model),sess_options=opt,providers=["CPUExecutionProvider"])
    load=time.perf_counter()-t
    for folder in sorted(root.iterdir()):
        if not (folder/"input.png").is_file(): continue
        im=Image.open(folder/"input.png").convert("RGB")
        data=np.asarray(im.resize((320,320),Image.Resampling.LANCZOS),dtype=np.float32)
        data/=max(float(data.max()),1)
        data=(data-np.array([.485,.456,.406],np.float32))/np.array([.229,.224,.225],np.float32)
        feed={sess.get_inputs()[0].name:np.ascontiguousarray(data.transpose(2,0,1)[None])}
        times=[]
        for _ in range(2):
            t=time.perf_counter()
            pred=sess.run(None,feed)[0][0,0]
            times.append(time.perf_counter()-t)
        if not np.isfinite(pred).all() or pred.max()-pred.min()<1e-8: raise ValueError("invalid output")
        pred=(pred-pred.min())/(pred.max()-pred.min())
        Image.fromarray(np.rint(pred*255).astype(np.uint8)).resize(im.size,Image.Resampling.LANCZOS).save(folder/"u2netp.png")
        (folder/"u2netp.json").write_text(json.dumps(dict(seconds=times,load_seconds=load,model_bytes=model.stat().st_size,peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)))

def score(root):
    reports={}
    for folder in sorted(root.iterdir()):
        if not (folder/"input.png").is_file(): continue
        im=Image.open(folder/"input.png").convert("RGB")
        truth=np.asarray(Image.open(folder/"truth.png").convert("L"))
        q=truth>=128
        # Reference boundary band, not a model input.
        hard=Image.fromarray(q.astype(np.uint8)*255)
        edge=np.asarray(hard.filter(ImageFilter.MaxFilter(5)))!=np.asarray(hard.filter(ImageFilter.MinFilter(5)))
        sheet=Image.new("RGB",(im.width*4,im.height*2))
        reports[folder.name]={}
        for i,(name,a) in enumerate((("input",np.full_like(truth,255)),("truth",truth),("birefnet",np.asarray(Image.open(folder/"birefnet.png").convert("L"))),("u2netp",np.asarray(Image.open(folder/"u2netp.png").convert("L"))))):
            if a.shape!=truth.shape: raise ValueError("wrong mask size")
            if i>=2:
                p=a>=128; err=np.abs(a.astype(float)-truth)/255
                reports[folder.name][name]={**json.loads((folder/(name+".json")).read_text()),"iou":float((p&q).sum()/max(1,(p|q).sum())),"mae":float(err.mean()),"edge_mae":float(err[edge].mean()),"recall":float((p&q).sum()/max(1,q.sum()))}
            for row,color in enumerate(((30,32,40),(230,230,230))):
                tile=Image.new("RGB",im.size,color);tile.paste(im,(0,0),Image.fromarray(a));sheet.paste(tile,(i*im.width,row*im.height))
        sheet.save(folder/"comparison.png")
        print(folder.name,json.dumps(reports[folder.name]),flush=True)
    if len(reports)<10: raise ValueError("insufficient cases")
    (root/"report.json").write_text(json.dumps(reports,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["prepare","run","score"]);p.add_argument("root",type=Path);p.add_argument("--sources",nargs="+",type=Path);p.add_argument("--model",type=Path);a=p.parse_args()
    if a.mode=="prepare": prepare(a.root,a.sources)
    elif a.mode=="run":run(a.root,a.model)
    else:score(a.root)
