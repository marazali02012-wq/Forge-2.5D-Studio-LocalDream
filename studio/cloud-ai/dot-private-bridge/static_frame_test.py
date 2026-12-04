"""Compare actual raw and delivered guarded TripoSR snapshots."""
from pathlib import Path
import json
import struct
import sys

from static_frame import forge_upright

def split(data):
    n=struct.unpack_from("<I",data,12)[0]
    return json.loads(data[20:20+n]),data[28+n:]

raw,dest=map(lambda p:Path(p).read_bytes(),sys.argv[1:])
assert forge_upright(raw)==dest
a,x=split(raw)
b,y=split(dest)
p=a["meshes"][0]["primitives"][0]
assert a["meshes"]==b["meshes"] and a["nodes"]==b["nodes"]
for k,i in (("INDICES",p["indices"]),*p["attributes"].items()):
    acc=a["accessors"][i]
    v=a["bufferViews"][acc["bufferView"]]
    start=v.get("byteOffset",0)+acc.get("byteOffset",0)
    if k in ("POSITION","NORMAL"):
        for off in range(start,start+12*acc["count"],12):
            px,py,pz=struct.unpack_from("<fff",x,off)
            assert (py,pz,px)==struct.unpack_from("<fff",y,off)
    else:
        vstart=v.get("byteOffset",0)
        assert x[vstart:vstart+v["byteLength"]]==y[vstart:vstart+v["byteLength"]]
for bad in (b"garbage",raw[:-4],b"oops"+raw[4:]):
    try:
        forge_upright(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid input passed")
ext=lambda d:[hi-lo for lo,hi in zip(d["min"],d["max"])]
print(json.dumps({"triangles":a["accessors"][p["indices"]]["count"]//3,
    "vertices":a["accessors"][p["attributes"]["POSITION"]]["count"],
    "source_x_y_z":ext(a["accessors"][p["attributes"]["POSITION"]]),
    "delivered_x_y_z":ext(b["accessors"][p["attributes"]["POSITION"]]),
    "index_and_color_bytes_unchanged":True,"position_and_normal_exact_permutation":True,"bad_inputs_rejected":3}))
