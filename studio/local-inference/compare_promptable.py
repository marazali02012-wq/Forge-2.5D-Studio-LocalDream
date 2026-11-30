"""Real promptable cutout comparison, no oracle mask selection.
Reference alpha is used to define identical deterministic test clicks and score
the output, never provided to either model. This is a controlled benchmark.
"""
import argparse,hashlib,json,time,urllib.request,resource
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
import onnxruntime as ort
REV="1cf49585c39567bfc49e991ab8eb31f491ad4877"
URL=f"https://huggingface.co/yunyangx/EfficientSAM/resolve/{REV}/efficientsam_ti.onnx"
SHA="143c3198a7b2a15f23c21cdb723432fb3fbcdbabbdad3483cf3babd8b95c1397"
def setup(source,folder,click_count=1):
    im=Image.open(source).convert("RGBA");im.thumbnail((480,480),Image.Resampling.LANCZOS)
    rgba=np.asarray(im);truth=rgba[:,:,3]>=128
    if not .02<truth.mean()<.80:raise ValueError("unsuitable alpha reference")
    y,x=np.indices(truth.shape)
    bg=np.stack([60+((x//39+y//29)%2)*115,100+((x//33)%2)*50,125+((y//31)%2)*60],axis=-1)
    alpha=rgba[:,:,3,None]/255
    rgb=np.rint(rgba[:,:,:3]*alpha+bg*(1-alpha)).astype(np.uint8)
    points=[]
    # Spread positive test clicks over the actual foreground; truth is only
    # used for benchmark prompts and scoring, never as a model input.
    dist=distance_transform_edt(truth)
    yy,xx=np.indices(truth.shape)
    for _ in range(click_count):
        score=dist.copy()
        for px,py,label in points:
            score*=np.minimum(1,np.hypot(xx-px,yy-py)/(max(truth.shape)*.22))
        y0,x0=np.unravel_index(score.argmax(),score.shape)
        if score[y0,x0]<=0:break
        points.append([int(x0),int(y0),1])
    bg_dist=distance_transform_edt(~truth)
    y0,x0=np.unravel_index(bg_dist.argmax(),bg_dist.shape)
    points.append([int(x0),int(y0),0])
    folder.mkdir(parents=True,exist_ok=True)
    Image.fromarray(rgb).save(folder/"input.png");Image.fromarray(truth.astype(np.uint8)*255).save(folder/"truth.png")
    (folder/"points.json").write_text(json.dumps(points))
def download(path):
    with urllib.request.urlopen(URL,timeout=60) as resp:
        b=resp.read(60_000_001)
    if len(b)>60_000_000 or hashlib.sha256(b).hexdigest()!=SHA:raise ValueError("EfficientSAM digest mismatch")
    path.write_bytes(b)
def select(masks,scores,points):
    suitable=[]
    for i,m in enumerate(masks):
        coverage=m.mean()
        if coverage>=.01 and all(bool(m[y,x])==bool(l) for x,y,l in points):suitable.append(i)
    pool=[i for i in suitable if masks[i].mean()<=.6] or suitable or list(range(len(masks)))
    return max(pool,key=lambda i:scores[i])
def run(folders,model):
    if not model.exists():download(model)
    if hashlib.sha256(model.read_bytes()).hexdigest()!=SHA:raise ValueError("cached digest mismatch")
    opt=ort.SessionOptions();opt.intra_op_num_threads=2;opt.inter_op_num_threads=1
    t=time.monotonic();s=ort.InferenceSession(str(model),sess_options=opt,providers=["CPUExecutionProvider"]);load=time.monotonic()-t
    for folder in folders:
        im=np.asarray(Image.open(folder/"input.png").convert("RGB"));h,w=im.shape[:2]
        pts=json.loads((folder/"points.json").read_text())
        inputs={"batched_images":np.ascontiguousarray(im.transpose(2,0,1)[None],dtype=np.float32)/255,"batched_point_coords":np.array([[[[x,y] for x,y,l in pts]]],dtype=np.float32),"batched_point_labels":np.array([[[l for x,y,l in pts]]],dtype=np.float32)}
        if set(inputs)!={x.name for x in s.get_inputs()}:raise ValueError("unexpected EfficientSAM input contract")
        t=time.monotonic();out=s.run(None,inputs);elapsed=time.monotonic()-t
        logits=out[0][0,0];scores=out[1][0,0]
        if logits.ndim!=3 or logits.shape[1:]!=(h,w) or len(scores)!=len(logits):raise ValueError("unexpected output contract")
        masks=logits>=0;i=select(masks,scores,pts)
        Image.fromarray(masks[i].astype(np.uint8)*255).save(folder/"efficient.png")
        (folder/"efficient.json").write_text(json.dumps({"seconds":elapsed,"load_seconds":load,"model_bytes":model.stat().st_size,"peak_rss_mib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,"score":float(scores[i]),"chosen":int(i)},indent=2))
def score(folder):
    rgb=Image.open(folder/"input.png").convert("RGB");truth=np.asarray(Image.open(folder/"truth.png"))>=128
    points=json.loads((folder/"points.json").read_text());w,h=rgb.size
    sheet=Image.new("RGB",(w*4,h))
    sheet.paste(rgb,(0,0));results={}
    for i,name in enumerate(["truth","sam2","efficient"]):
        m=np.asarray(Image.open(folder/(name+".png")).convert("L"))>=128
        if m.shape!=truth.shape:raise ValueError("mask shape mismatch")
        im=rgb.copy();im.paste((30,200,80),(0,0,w,h),Image.fromarray(m.astype(np.uint8)*100));sheet.paste(im,((i+1)*w,0))
        if name=="truth":continue
        res=json.loads((folder/(name+".json")).read_text())
        res.update(iou=float((m&truth).sum()/max((m|truth).sum(),1)),clicks_correct=all(bool(m[y,x])==bool(l) for x,y,l in points),foreground_recall=float((m&truth).sum()/truth.sum()))
        results[name]=res
    sheet.save(folder/"prompt-comparison.png")
    (folder/"prompt-report.json").write_text(json.dumps(results,indent=2));print(folder.name,json.dumps(results),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["prepare","run","score"]);p.add_argument("--source",type=Path);p.add_argument("--folders",nargs="+",type=Path,required=True);p.add_argument("--model",type=Path);p.add_argument("--click-count",type=int,choices=[1,3],default=1);a=p.parse_args()
    if a.mode=="prepare":setup(a.source,a.folders[0],a.click_count)
    elif a.mode=="run":run(a.folders,a.model)
    else:
        for folder in a.folders:score(folder)
