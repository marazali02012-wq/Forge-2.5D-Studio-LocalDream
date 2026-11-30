"""Real IS-Net general-use vs U2NetP, same CPU, inputs and repeated inference."""
import argparse,hashlib,json,resource,time,urllib.request
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter,ImageDraw
import onnxruntime as ort
from portable_cutout import model_file,predict
SHA='60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a'
URL='https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx'

def weights(path):
    if not path.exists():
        tmp=path.with_suffix('.part')
        with urllib.request.urlopen(URL,timeout=120) as r,tmp.open('wb') as f:
            n=0
            while True:
                chunk=r.read(1024*1024)
                if not chunk:break
                n+=len(chunk)
                if n>190_000_000:raise ValueError('oversized ISNet weights')
                f.write(chunk)
        if hashlib.file_digest(tmp.open('rb'),'sha256').hexdigest()!=SHA:raise ValueError('ISNet checksum')
        tmp.replace(path)
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:raise ValueError('ISNet checksum')
    return path

def session(path):
    o=ort.SessionOptions();o.intra_op_num_threads=2;o.inter_op_num_threads=1
    return ort.InferenceSession(str(path),sess_options=o,providers=['CPUExecutionProvider'])

def isnet(im,s):
    # rembg DisSession, 1024x1024, mean .5, std 1, max normalization as BaseSession.
    a=np.asarray(im.resize((1024,1024),Image.Resampling.LANCZOS),dtype=np.float32)
    a/=max(float(a.max()),1);a-=.5
    y=np.asarray(s.run([s.get_outputs()[0].name],{s.get_inputs()[0].name:np.ascontiguousarray(a.transpose(2,0,1)[None])})[0],dtype=np.float32).squeeze()
    if y.shape!=(1024,1024) or not np.isfinite(y).all() or np.ptp(y)<1e-8:raise ValueError('invalid ISNet mask')
    y=(y-y.min())/np.ptp(y)
    return Image.fromarray(np.rint(y*255).astype(np.uint8)).resize(im.size,Image.Resampling.LANCZOS)

def main(root,cache):
    cache.mkdir(parents=True,exist_ok=True)
    models={'u2netp':model_file(cache/'u2netp.onnx'),'isnet':weights(cache/'isnet-general-use.onnx')}
    report={}
    folders=[p for p in sorted(root.iterdir()) if (p/'truth.png').exists()]
    if len(folders)<12:raise ValueError('need six different objects, two backgrounds')
    for name,path in models.items():
        start=time.perf_counter();s=session(path);load=time.perf_counter()-start
        for d in folders:
            im=Image.open(d/'input.png').convert('RGB');fn=predict if name=='u2netp' else isnet
            arr=[];times=[]
            for rep in range(2):
                start=time.perf_counter();arr.append(np.asarray(fn(im,s)).copy());times.append(time.perf_counter()-start)
            if not np.array_equal(*arr):raise ValueError('repeated mask differs')
            a=arr[0];Image.fromarray(a).save(d/(name+'.png'))
            truth=np.asarray(Image.open(d/'truth.png').convert('L'));q=truth>=128;p=a>=128
            edge=np.asarray(Image.fromarray(q.astype(np.uint8)*255).filter(ImageFilter.MaxFilter(5)))!=np.asarray(Image.fromarray(q.astype(np.uint8)*255).filter(ImageFilter.MinFilter(5)))
            err=np.abs(a.astype(float)-truth)/255
            report.setdefault(d.name,{})[name]={'iou':float((p&q).sum()/max(1,(p|q).sum())),'mae':float(err.mean()),'edge_mae':float(err[edge].mean()),'recall':float((p&q).sum()/max(1,q.sum())),'seconds':times,'load_seconds':load,'model_bytes':path.stat().st_size,'cumulative_peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024}
            print(name,d.name,report[d.name][name],flush=True)
        del s
    for d in folders:
        im=Image.open(d/'input.png').convert('RGB');sheet=Image.new('RGB',(4*im.width,2*im.height))
        for j,name in enumerate(('input','truth','u2netp','isnet')):
            a=Image.new('L',im.size,255) if name=='input' else Image.open(d/(name+'.png')).convert('L')
            for k,bg in enumerate(((28,32,40),(230,230,230))):
                tile=Image.new('RGB',im.size,bg);tile.paste(im,(0,0),a);sheet.paste(tile,(j*im.width,k*im.height))
        sheet.save(d/'views.png')
    (root/'report.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('cache',type=Path);a=p.parse_args();main(a.root,a.cache)
