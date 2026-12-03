"""Repack only the uniquely owned COLOR_0 buffer view of three pinned static GLBs."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
from float_reference import read,pack,dec,KNOWN

HOLDOUT="91847ea377d070807b2de5b067a2b18fdab3fb469d2d56c5eff4013836a42778"
KNOWN_STATIC=KNOWN|{HOLDOUT}

def enc(x):
    return np.where(x<=.0031308,12.92*x,1.055*np.maximum(x,0)**(1/2.4)-.055)

def layout(raw):
    if hashlib.sha256(raw).hexdigest() not in KNOWN_STATIC:
        raise ValueError("Unknown, already converted, rigged, or third-party GLB")
    j,dat=read(raw)
    p=j["meshes"][0]["primitives"][0]
    ia=p["attributes"]["COLOR_0"]; a=j["accessors"][ia]; i=a["bufferView"]
    views=j["bufferViews"]; v=views[i]; lo=v.get("byteOffset",0); hi=lo+v["byteLength"]
    attrs={"POSITION","COLOR_0","NORMAL"}
    if set(j)-{"scene","scenes","asset","accessors","meshes","nodes","buffers","bufferViews"} or set(p["attributes"])!=attrs or len(j["meshes"])!=1 or len(j["meshes"][0]["primitives"])!=1 or len(j["buffers"])!=1 or len(j["accessors"])!=4 or len(views)!=4:
        raise ValueError("Not the pinned simple static layout")
    if sum(x["bufferView"]==i for x in j["accessors"])!=1 or a.get("sparse") or a.get("byteOffset",0)!=0 or a["type"]!="VEC4" or a["componentType"]!=5121 or not a.get("normalized") or "byteStride" in v or lo%4 or hi%4 or hi>len(dat) or hi-lo!=a["count"]*4:
        raise ValueError("No safe exclusive aligned input view")
    ranges=sorted((x.get("byteOffset",0),x.get("byteOffset",0)+x["byteLength"]) for x in views if x["buffer"]==0 and "extensions" not in x)
    if len(ranges)!=len(views) or ranges[0][0]!=0 or ranges[-1][1]!=len(dat) or any(x[1]!=y[0] for x,y in zip(ranges,ranges[1:])):
        raise ValueError("BIN must be partitioned, with no overlaps or gaps")
    return j,dat,ia,i,lo,hi

def make(raw, bits):
    if bits not in (8,16):raise ValueError("Unsupported quantization")
    j,dat,ia,i,lo,hi=layout(raw);a=j["accessors"][ia];views=j["bufferViews"]
    old=np.frombuffer(dat[lo:hi],np.uint8).reshape(-1,4)
    if np.any(old[:,3]!=255):raise ValueError("Opaque only")
    linear=old.astype(np.float64)/255
    linear[:,:3]=dec(linear[:,:3]);top=(1<<bits)-1
    q=np.rint(linear*top).astype("u1" if bits==8 else "<u2")
    rawcolor=q.tobytes();delta=len(rawcolor)-(hi-lo)
    updated=dat[:lo]+rawcolor+dat[hi:]
    for k,v in enumerate(views):
        if k==i:v["byteLength"]=len(rawcolor)
        elif v.get("byteOffset",0)>=hi:v["byteOffset"]=v.get("byteOffset",0)+delta
    a["componentType"]=5121 if bits==8 else 5123
    for k,reduce in (("min",np.min),("max",np.max)):
        if k in a:a[k]=reduce(q,axis=0).astype(int).tolist()
    j["buffers"][0]["byteLength"]=len(updated)
    error=np.abs(q.astype(float)/top-linear)
    display=np.abs(enc(q[:,:3].astype(float)/top)-enc(linear[:,:3]))*255
    stats={"bits":bits,"sha256":hashlib.sha256(pack(j,updated)).hexdigest(),
           "max_linear_quantization":float(error.max()),"max_srgb_255_quantization":float(display.max()),
           "mean_srgb_255_quantization":float(display.mean())}
    return pack(j,updated),stats

def run(d):
    results=[]
    for subject in ("horse","bust","teapot"):
        path=d/subject/"generated.glb"
        raw=path.read_bytes()
        for b in (8,16):
            out,s=make(raw,b)
            (d/subject/f"compact-{b}.glb").write_bytes(out)
            s.update(subject=subject,old_bytes=len(raw),bytes=len(out));results.append(s)
    (d/"compact-results.json").write_text(json.dumps(results,indent=2)+"\n")

if __name__=="__main__":run(Path(sys.argv[1]))
