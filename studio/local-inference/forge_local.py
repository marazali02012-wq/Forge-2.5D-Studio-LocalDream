"""Forge F01 local workflow. Explicit cutout review, real GLB, no cloud service.
The existing live provider is not replaced. Run from repo root with pinned dependencies.
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

HERE=Path(__file__).resolve().parent
ORIENT=HERE.parent/'cloud-ai'/'forge_orient.py'

def load(path):
    with Image.open(path) as f:
        if f.width*f.height>12_000_000:raise ValueError('image too large')
        return ImageOps.exif_transpose(f).convert('RGBA')

def reviewed_mask(source,mask):
    original=np.asarray(load(source))
    with Image.open(mask) as f:
        if f.mode!='RGBA':raise ValueError('reviewed mask must be RGBA')
        a=np.asarray(f)
    if a.shape!=original.shape or not np.array_equal(a[:,:,:3],original[:,:,:3]):
        raise ValueError('mask RGB must match the oriented source image')
    alpha=a[:,:,3]
    if np.any(alpha>original[:,:,3]):raise ValueError('mask restores user transparency')
    if not .01<float((alpha>=128).mean())<.85 or float((alpha<13).mean())<.03:
        raise ValueError('empty or whole-page mask')
    return Image.fromarray(a.copy(),'RGBA')

def run(args):
    subprocess.run([str(x) for x in args],check=True)

def prepare(source,out,weights,engine,runtime="ort"):
    if engine!="fast" and runtime!="ort":raise ValueError("alternate runtime requires fast engine")
    if out.exists():raise ValueError('output exists')
    out.parent.mkdir(parents=True,exist_ok=True)
    original=load(source)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        temp=Path(tmp);rgb=temp/'rgb.png';mask=temp/'cutout.png'
        original.convert('RGB').save(rgb)
        if engine=='fast':
            run([sys.executable,HERE/'portable_cutout.py',rgb,mask,'--weights',weights/'u2netp.onnx','--runtime',runtime])
        else:
            run(['node',HERE/'probe_mask.mjs',rgb,mask])
        result=np.array(Image.open(mask).convert('RGBA'))
        result[:,:,3]=np.minimum(result[:,:,3],np.asarray(original)[:,:,3])
        Image.fromarray(result,'RGBA').save(mask)
        reviewed_mask(source,mask).save(out)
    print(json.dumps({'engine':engine,'runtime':runtime,'mask':str(out),'review_required':True,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}))

def generate(source,mask,out,weights,detail,offline=False):
    reviewed_mask(source,mask)
    if out.exists():raise ValueError('output directory exists')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work=Path(tmp)/'result'
        cmd=[sys.executable,HERE/'probe_full_int8.py','--image',source,'--mask',mask,'--out',work,'--weights',weights,'--threads',2,'--batch',8192,'--resolution',128 if detail else 96,'--threshold',20 if detail else 25,'--fill-mode','fit85' if detail else 'legacy']
        if offline:cmd.append('--offline')
        run(cmd)
        raw=work/'raw.glb';(work/'model.glb').rename(raw)
        ori=subprocess.run([sys.executable,str(ORIENT),str(raw),str(mask),str(work/'model.glb')],check=True,capture_output=True,text=True)
        (work/'orientation.json').write_text(ori.stdout)
        run([sys.executable,HERE/'audit_connected_surfaces.py',work])
        run([sys.executable,HERE/'review_quality.py',work])
        validate="const fs=require('fs');const p=process.argv[1];require('gltf-validator').validateBytes(new Uint8Array(fs.readFileSync(p+'/model.glb'))).then(r=>{fs.writeFileSync(p+'/validator.json',JSON.stringify(r,null,2));if(r.issues.numErrors)process.exitCode=1}).catch(e=>{console.error(e);process.exitCode=1})"
        run(['node','-e',validate,work])
        (work/'workflow.json').write_text(json.dumps({'mask_review_confirmed_by_caller':True,'quality_approved':False,'physical_android':False,'model_sha256':hashlib.sha256((work/'model.glb').read_bytes()).hexdigest(),'profile':'detail' if detail else 'standard'},indent=2))
        work.rename(out)
    print(json.dumps({'model':str(out/'model.glb'),'quality_approved':False,'inspect_before_use':True}))

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
    c=sub.add_parser('cutout');c.add_argument('source',type=Path);c.add_argument('out',type=Path);c.add_argument('--weights',type=Path,required=True);c.add_argument('--engine',choices=['quality','fast'],default='quality');c.add_argument('--runtime',choices=['ort','mnn','ncnn'],default='ort')
    g=sub.add_parser('generate');g.add_argument('source',type=Path);g.add_argument('mask',type=Path);g.add_argument('out',type=Path);g.add_argument('--weights',type=Path,required=True);g.add_argument('--reviewed',action='store_true',required=True);g.add_argument('--detail',action='store_true');g.add_argument('--offline',action='store_true')
    a=p.parse_args()
    if a.action=='cutout':prepare(a.source,a.out,a.weights,a.engine,a.runtime)
    else:generate(a.source,a.mask,a.out,a.weights,a.detail,a.offline)
if __name__=='__main__':main()
