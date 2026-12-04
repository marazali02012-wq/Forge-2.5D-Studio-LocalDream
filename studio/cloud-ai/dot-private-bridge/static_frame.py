"""Bake the verified raw TripoSR coordinate frame into one static GLB."""
import json
import math
import struct

GLB = b"glTF"
JSON = b"JSON"
BIN = b"BIN\0"

def forge_upright(data):
    """Convert (x,y,z) to (y,z,x), including normals, without retessellation."""
    if len(data) < 32 or struct.unpack_from("<4sII", data) != (GLB, 2, len(data)):
        raise ValueError("Invalid TripoSR GLB")
    n, tag = struct.unpack_from("<I4s", data, 12)
    end = n + 20
    if n % 4 or tag != JSON or end+8 > len(data):
        raise ValueError("Invalid TripoSR JSON chunk")
    doc = json.loads(data[20:end])
    m, tag = struct.unpack_from("<I4s", data, end)
    if m % 4 or tag != BIN or end+8+m != len(data):
        raise ValueError("Invalid TripoSR binary chunk")
    if any(doc.get(k) for k in ("animations","skins","extensionsUsed","extensionsRequired")):
        raise ValueError("Only unrigged TripoSR geometry is accepted")
    if len(doc["meshes"])!=1 or len(doc["meshes"][0]["primitives"])!=1 or len(doc["buffers"])!=1:
        raise ValueError("Expected one self-contained mesh")
    if doc["buffers"][0].get("uri") is not None or any(
        any(k in node for k in ("matrix","translation","rotation","scale","skin")) for node in doc["nodes"]
    ):
        raise ValueError("Expected native mesh frame")
    p=doc["meshes"][0]["primitives"][0]
    if p.get("mode",4)!=4 or p.get("targets"):
        raise ValueError("Expected static triangles")
    part=bytearray(data[end+8:])
    used=[]
    for semantic in ("POSITION","NORMAL"):
        a=doc["accessors"][p["attributes"][semantic]]
        v=doc["bufferViews"][a["bufferView"]]
        start=v.get("byteOffset",0)+a.get("byteOffset",0)
        size=12*a["count"]
        if (a["type"]!="VEC3" or a["componentType"]!=5126 or a.get("sparse") or a.get("normalized")
            or v.get("byteStride",12)!=12 or v["buffer"]!=0 or start%4 or a.get("byteOffset",0)<0
            or start<0 or not 1<=a["count"]<=75000 or a.get("byteOffset",0)+size>v["byteLength"]
            or start+size>len(part) or any(start<hi and lo<start+size for lo,hi in used)):
            raise ValueError("Unexpected TripoSR vector layout")
        used.append((start,start+size))
        low=[math.inf]*3
        high=[-math.inf]*3
        for i in range(start,start+size,12):
            x,y,z=struct.unpack_from("<fff",part,i)
            values=(y,z,x)
            if not all(map(math.isfinite,values)):
                raise ValueError("Invalid TripoSR vectors")
            struct.pack_into("<fff",part,i,*values)
            for k,value in enumerate(values):
                low[k]=min(low[k],value)
                high[k]=max(high[k],value)
        if semantic=="POSITION" or "min" in a:
            a["min"]=low
        if semantic=="POSITION" or "max" in a:
            a["max"]=high
    j=json.dumps(doc,separators=(",",":")).encode()
    j+=b" "*(-len(j)%4)
    return struct.pack("<4sII",GLB,2,28+len(j)+len(part))+struct.pack("<I4s",len(j),JSON)+j+struct.pack("<I4s",len(part),BIN)+part
