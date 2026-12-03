"""Z-up to glTF Y-up lab candidate for only the two verified static test assets."""
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

SOURCES={
    "83d67e61b7e8efff385326ecac403c0c8d44ac02745c66a18eb15e1edce65d2c",
    "bc9a824fd802608dda6c7906097aa9d18d4d39941a6eb4fb35b8156491d3172b",
}


def chunks(raw):
    magic,version,size=struct.unpack_from("<4sII",raw)
    if (magic,version,size)!=(b"glTF",2,len(raw)):
        raise ValueError("Bad GLB")
    n,kind=struct.unpack_from("<I4s",raw,12)
    end=20+n
    bn,bkind=struct.unpack_from("<I4s",raw,end)
    if kind!=b"JSON" or bkind!=b"BIN\0" or end+8+bn!=len(raw):
        raise ValueError("Expected only JSON and BIN")
    return json.loads(raw[20:end]), bytearray(raw[end+8:])


def basis_bytes(raw):
    if hashlib.sha256(raw).hexdigest() not in SOURCES:
        raise ValueError("Only the pinned benchmark outputs are supported")
    j,b=chunks(raw)
    if (len(j["meshes"])!=1 or j.get("skins") or j.get("animations") or j.get("extensionsUsed") or
        any(set(n)&{"translation","rotation","scale","matrix","skin"} for n in j["nodes"])):
        raise ValueError("Only plain static nodes")
    attrs=j["meshes"][0]["primitives"][0]["attributes"]
    for n in ("POSITION","NORMAL"):
        a=j["accessors"][attrs[n]]
        v=j["bufferViews"][a["bufferView"]]
        offset=v.get("byteOffset",0)
        if not (a["type"]=="VEC3" and a["componentType"]==5126 and a.get("byteOffset",0)==0
                and v["buffer"]==0 and v.get("byteStride",12)==12 and v["byteLength"]==a["count"]*12
                and offset>=0 and offset+v["byteLength"]<=len(b)):
            raise ValueError("Unexpected vertex vector accessor")
        bits=np.frombuffer(b,dtype="<u4",count=a["count"]*3,offset=offset).reshape((-1,3))
        before=bits.copy()
        bits[:,1]=before[:,2]
        bits[:,2]=before[:,1]^np.uint32(0x80000000)
        undone=np.column_stack((bits[:,0],bits[:,2]^np.uint32(0x80000000),bits[:,1]))
        assert np.array_equal(undone,before)
        f=bits.view("<f4")
        assert np.isfinite(f).all()
        for k in ("min","max"):
            if k in a:
                a[k]=getattr(f,k)(axis=0).tolist()
    d=json.dumps(j,ensure_ascii=False,separators=(",",":")).encode()
    d+=b" "*(-len(d)%4)
    return struct.pack("<4sII",b"glTF",2,28+len(d)+len(b))+struct.pack("<I4s",len(d),b"JSON")+d+struct.pack("<I4s",len(b),b"BIN\0")+b


if __name__=="__main__":
    source,dest=map(Path,sys.argv[1:])
    if dest.exists():raise ValueError("Will not overwrite existing files")
    dest.write_bytes(basis_bytes(source.read_bytes()))
