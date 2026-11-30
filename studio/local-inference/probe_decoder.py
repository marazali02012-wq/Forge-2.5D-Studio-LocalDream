"""F01 research-only real ONNX decoder probe. No cloud job, no user data.
Small downloaded model graphs are verified against immutable upstream metadata.
Random feature values are only component-test inputs, never presented as 3D output.
"""
import argparse, hashlib, json, re, time, urllib.request
from pathlib import Path
import numpy as np
import onnxruntime as ort

REPO="yapaymizeka/image-to-3d"
BASE="https://huggingface.co"
LIMIT=2*1024*1024
NAMES=("mlp.onnx","mlp_quantized.onnx")
def get(url, limit):
    request=urllib.request.Request(url,headers={"User-Agent":"ForgeStudioLocalProbe/1.0"})
    with urllib.request.urlopen(request,timeout=45) as response:
        data=response.read(limit+1)
    if len(data)>limit: raise ValueError("response too large")
    return data
def sha(data):
    return hashlib.sha256(data).hexdigest()
def verify_blob(data, item):
    lfs=item.get("lfs") or {}
    expected=lfs.get("sha256")
    if expected:
        if sha(data)!=expected: raise ValueError("LFS SHA256 mismatch")
    else:
        expected=item.get("blobId")
        if not expected or hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()!=expected:
            raise ValueError("git blob checksum mismatch")
    if item.get("size") is not None and len(data)!=item["size"]: raise ValueError("file size mismatch")
def read_model(rev, item, directory):
    name=item["rfilename"]
    if name not in NAMES: raise ValueError("unexpected model")
    data=get(f"{BASE}/{REPO}/resolve/{rev}/{name}",LIMIT)
    verify_blob(data,item)
    path=directory/name
    path.write_bytes(data)
    return path,{"name":name,"bytes":len(data),"sha256":sha(data)}
def signature(session):
    return [{"name":x.name,"shape":x.shape,"type":x.type} for x in session.get_inputs()]
def feeds(session):
    rng=np.random.default_rng(17)
    result={}
    for x in session.get_inputs():
        if x.type!="tensor(float)": raise ValueError("unsupported input dtype: "+x.type)
        shape=[d if isinstance(d,int) and d>0 else 32 for d in x.shape]
        if np.prod(shape)>2_000_000: raise ValueError("unexpected large input")
        result[x.name]=rng.normal(0,.5,size=shape).astype(np.float32)
    return result
def run(path):
    options=ort.SessionOptions()
    options.intra_op_num_threads=2
    session=ort.InferenceSession(str(path),sess_options=options,providers=["CPUExecutionProvider"])
    return session
def measured(session, inputs):
    result=session.run(None,inputs)
    if not result or any(not np.isfinite(x).all() for x in result): raise ValueError("nonfinite output")
    t=time.perf_counter()
    for _ in range(20): session.run(None,inputs)
    return result,(time.perf_counter()-t)*1000/20
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    raw=json.loads(get(f"{BASE}/api/models/{REPO}?blobs=true",LIMIT))
    rev=raw["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}",rev): raise ValueError("bad upstream revision")
    items={x["rfilename"]:x for x in raw["siblings"]}
    models=[];sessions=[]
    for name in NAMES:
        path,info=read_model(rev,items[name],args.out)
        session=run(path);sessions.append(session)
        info["inputs"]=signature(session)
        info["outputs"]=[{"name":x.name,"shape":x.shape,"type":x.type} for x in session.get_outputs()]
        models.append(info)
    a,b=sessions
    if signature(a)!=signature(b): raise ValueError("decoder input signatures differ")
    if [x.name for x in a.get_outputs()]!=[x.name for x in b.get_outputs()]: raise ValueError("decoder output names differ")
    inputs=feeds(a)
    av,at=measured(a,inputs);bv,bt=measured(b,inputs)
    errors=[]
    for x,y in zip(av,bv):
        if x.shape!=y.shape: raise ValueError("output shape mismatch")
        diff=np.abs(x.astype(np.float64)-y.astype(np.float64))
        errors.append({"shape":list(x.shape),"mae":float(diff.mean()),"max_abs":float(diff.max()),"relative_l2":float(np.linalg.norm(diff.ravel())/max(np.linalg.norm(x.ravel()),1e-12))})
    encoder=items.get("image_to_triplanes.onnx",{})
    result={"revision":rev,"provider":"CPUExecutionProvider","models":models,"encoder_metadata":{"bytes":encoder.get("size"),"lfs_sha256":(encoder.get("lfs") or {}).get("sha256"),"downloaded":False},"fp32_ms":at,"int8_ms":bt,"comparison":errors,"real_model_component_inference":True,"full_image_to_3d":False,"physical_android_test":False,"quality_approved":False}
    (args.out/"decoder-report.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result))
if __name__=="__main__":main()
