"""Experiment only: honor glTF linear COLOR_0 for two SHA-pinned TripoSR outputs."""
import hashlib,json,struct,sys
from pathlib import Path
import numpy as np

KNOWN={
 "bc9a824fd802608dda6c7906097aa9d18d4d39941a6eb4fb35b8156491d3172b",
 "83d67e61b7e8efff385326ecac403c0c8d44ac02745c66a18eb15e1edce65d2c",
}

def read(raw):
    if len(raw)<28 or struct.unpack_from("<4sII",raw)!=(b"glTF",2,len(raw)):
        raise ValueError("Expected embedded GLB 2")
    n,k=struct.unpack_from("<II",raw,12)
    if k!=0x4e4f534a or n%4:raise ValueError("JSON chunk")
    length,kind=struct.unpack_from("<II",raw,20+n)
    if kind!=0x004e4942 or length!=len(raw)-28-n:raise ValueError("BIN chunk")
    return json.loads(raw[20:20+n]),raw[28+n:]

def pack(j,data):
    b=json.dumps(j,separators=(",",":")).encode()
    b+=b" "*(-len(b)%4)
    return struct.pack("<4sIIII",b"glTF",2,28+len(b)+len(data),len(b),0x4e4f534a)+b+struct.pack("<II",len(data),0x004e4942)+data

def dec(x):
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)

def make(raw):
    if hashlib.sha256(raw).hexdigest() not in KNOWN:
        raise ValueError("Refuse unknown or previously converted GLB")
    j,data=read(raw)
    a=j["accessors"][j["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"]]
    view=j["bufferViews"][a["bufferView"]]
    if (a["type"],a["componentType"],a.get("normalized"))!=("VEC4",5121,True) or view["buffer"]!=0 or a.get("sparse") or view.get("byteStride",4)!=4:
        raise ValueError("Unexpected source color layout")
    off=view.get("byteOffset",0)+a.get("byteOffset",0)
    source=np.frombuffer(data,dtype=np.uint8,count=a["count"]*4,offset=off).reshape(-1,4)
    if np.any(source[:,3]!=255) or len(data)%4:
        raise ValueError("Require opaque aligned fixture")
    c=source.astype(np.float64)/255
    c[:,:3]=dec(c[:,:3])
    c=c.astype("<f4")
    appended=c.tobytes()
    if "min" in a:a["min"]=c.min(axis=0).astype(float).tolist()
    if "max" in a:a["max"]=c.max(axis=0).astype(float).tolist()
    a.update(bufferView=len(j["bufferViews"]),byteOffset=0,componentType=5126)
    a.pop("normalized")
    j["bufferViews"].append({"buffer":0,"byteOffset":len(data),"byteLength":len(appended)})
    j["buffers"][0]["byteLength"]=len(data)+len(appended)
    return pack(j,data+appended)

if __name__=="__main__":
    for arg in sys.argv[1:]:
        p=Path(arg)
        p.with_name("candidate.glb").write_bytes(make(p.read_bytes()))
