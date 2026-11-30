"""Validate user-returned native Android encoder evidence against pinned CI tensors.
A pass is a tensor consistency screen only: it is not device attestation or GLB quality.
"""
import argparse, hashlib, json, math, zipfile
from pathlib import Path
import numpy as np
NAMES=("chair","flamingo")
SIZE=491520*4
MODEL="0439dd35121fde195e73f93b0d81113be67ef9c1caa1db6498ae6c16e12fe089"
REF={"chair":"a83be4ca695417e8776f9e16839c12ded1d33ddea3e89f9b438e46e7bdabed48","flamingo":"7b71519b570e012bf6ac1224efbd3d8723e4240124f3040196e604e4c28d5b29"}
def require(cond,msg):
    if not cond:raise ValueError(msg)
def numeric(x):
    return type(x) in (int,float) and math.isfinite(x) and x>=0
def strict_json(raw):
    def pairs(p):
        d={}
        for k,v in p:
            require(k not in d,"duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def read_member(z,name,limit,exact=None):
    i=z.getinfo(name)
    require(i.file_size<=limit and (exact is None or i.file_size==exact),"invalid member size: "+name)
    require(not i.flag_bits&1,"encrypted entry")
    b=z.read(i)
    require(len(b)==i.file_size,"invalid entry length")
    return b
def verify(report_zip,reference_zip):
    require(Path(report_zip).stat().st_size<=10_000_000,"report ZIP too large")
    with zipfile.ZipFile(report_zip) as z,zipfile.ZipFile(reference_zip) as ref:
        names=z.namelist()
        require(len(names)==3 and set(names)=={"report.json",*(n+"-android.bin" for n in NAMES)},"unexpected or duplicate ZIP members")
        for n in NAMES:
            require(ref.namelist().count(n+"-native.bin")==1,"duplicate or missing reference")
        r=strict_json(read_member(z,"report.json",32768))
        require(isinstance(r,dict) and r.get("completed") is True and r.get("actualFull3D") is False and r.get("productionApproved") is False,"invalid report scope")
        require(r.get("runtime")=="onnxruntime-android 1.22.0 CPU" and r.get("abi")=="arm64-v8a" and type(r.get("sdk")) is int and r["sdk"]>=26,"runtime/ABI/SDK mismatch")
        require(r.get("weightSha256")==MODEL,"model SHA mismatch")
        require(numeric(r.get("sessionLoadMs")) and r["sessionLoadMs"]>0,"invalid load time")
        cases=r.get("cases")
        require(isinstance(cases,list) and len(cases)==2 and all(isinstance(x,dict) for x in cases),"invalid case count")
        require({x.get("object") for x in cases}==set(NAMES),"invalid case names")
        out=[]
        for n in NAMES:
            row=next(x for x in cases if x["object"]==n)
            require(all(numeric(row.get(k)) for k in ("ms","relativeL2","pssKiB")) and row["ms"]>0 and row["pssKiB"]>0,"invalid case measurements")
            a=read_member(ref,n+"-native.bin",SIZE,SIZE)
            require(hashlib.sha256(a).hexdigest()==REF[n],"reference SHA mismatch")
            b=read_member(z,n+"-android.bin",SIZE,SIZE)
            x=np.frombuffer(a,dtype="<f4").astype(np.float64)
            y=np.frombuffer(b,dtype="<f4").astype(np.float64)
            require(np.isfinite(x).all() and np.isfinite(y).all(),"nonfinite tensor")
            norm=np.linalg.norm(x)
            require(norm>0,"zero reference norm")
            rel=float(np.linalg.norm(y-x)/norm)
            require(math.isclose(rel,row["relativeL2"],rel_tol=1e-5,abs_tol=1e-7),"reported error does not match tensor")
            out.append({"object":n,"relative_l2":rel,"exact_sha_match":a==b,"reported_ms":row["ms"],"reported_pss_mib":row["pssKiB"]/1024,"tensor_screen_pass":rel<=.01})
        return {"cases":out,"tensor_screen_pass":all(x["tensor_screen_pass"] for x in out),"screen_threshold_relative_l2":.01,"reported_session_load_ms":r["sessionLoadMs"],"physical_device_independently_verified":False,"actual_full_3d":False,"quality_approved":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("report",type=Path);p.add_argument("reference",type=Path)
    a=p.parse_args();r=verify(a.report,a.reference);print(json.dumps(r,indent=2));raise SystemExit(0 if r["tensor_screen_pass"] else 2)
if __name__=="__main__":main()
