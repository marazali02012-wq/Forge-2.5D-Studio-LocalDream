"""Offline-provenance F32-to-BF16 converter for three pinned TripoSG weights.
No pickle, cache or full-width disk copy. Never publish output on failed SHA.
"""
import argparse, hashlib, json, os, re, shutil, struct, tempfile
from pathlib import Path
from urllib.request import Request, urlopen
import numpy as np

REV = "2c1c516d22d58db486a058d98d31bb6177344e06"
ROOT = f"https://huggingface.co/VAST-AI/TripoSG/resolve/{REV}"
CHUNK = 4 * 1024**2
RESERVE = 2 * 1024**3
WEIGHTS = {
    "image_encoder_dinov2/model.safetensors",
    "transformer/diffusion_pytorch_model.safetensors",
    "vae/diffusion_pytorch_model.safetensors",
}

def unique_pairs(items):
    d = {}
    for k, v in items:
        if k in d: raise ValueError("duplicate key in safetensors header")
        d[k] = v
    return d

def header(f, size):
    prefix = f.read(8)
    if len(prefix) != 8: raise ValueError("missing length")
    (n,) = struct.unpack("<Q", prefix)
    if not 2 <= n <= 2_000_000 or n + 8 >= size: raise ValueError("invalid length")
    body = f.read(n)
    if len(body) != n: raise ValueError("truncated header")
    data = json.loads(body, object_pairs_hook=unique_pairs)
    if not isinstance(data,dict): raise ValueError("invalid header")
    meta = data.pop("__metadata__", {})
    if not isinstance(meta,dict) or any(not isinstance(v,str) for v in meta.values()): raise ValueError("invalid metadata")
    offset = 0; result = {"__metadata__":meta}
    if any(not isinstance(v,dict) or set(v)!={"data_offsets","dtype","shape"} for v in data.values()):
        raise ValueError("invalid entries")
    for name, entry in sorted(data.items(), key=lambda z:z[1]["data_offsets"]):
        shape = entry["shape"]; a,b = entry["data_offsets"]; count = 1
        if not isinstance(shape,list) or any(type(x) is not int or x<0 for x in shape): raise ValueError("invalid shape")
        for x in shape: count *= x
        if entry["dtype"]!="F32" or type(a) is not int or type(b) is not int or a!=offset or b!=a+count*4:
            raise ValueError("unexpected dtype or offsets")
        result[name]={"shape":shape,"dtype":"BF16","data_offsets":[a//2,b//2]}
        offset=b
    if offset != size-(8+n): raise ValueError("wrong payload size")
    payload=json.dumps(result,separators=(",",":"),ensure_ascii=False).encode()
    payload+=b" "*((-len(payload))%8)
    return prefix+body,struct.pack("<Q",len(payload))+payload,offset

def convert(stream, size, expected, dest, reserve=RESERVE):
    if not re.fullmatch(r"[0-9a-f]{64}", expected): raise ValueError("invalid pinned SHA")
    dest=Path(dest)
    if dest.exists() or dest.is_symlink(): raise FileExistsError(str(dest))
    old, new, remaining = header(stream,size)
    if shutil.disk_usage(dest.parent).free < reserve + len(new) + remaining//2:
        raise OSError("insufficient disk; two GiB runtime reserve retained")
    source_sha=hashlib.sha256(old);out_sha=hashlib.sha256(new)
    with tempfile.NamedTemporaryFile(prefix=".bf16-", dir=dest.parent, delete=False) as out:
        temp=Path(out.name)
        try:
            out.write(new)
            processed=0
            while remaining:
                n=min(CHUNK,remaining); raw=stream.read(n)
                if len(raw)!=n:raise ValueError("truncated F32 weights")
                source_sha.update(raw)
                bits=np.frombuffer(raw,dtype="<u4")
                if np.any((bits & np.uint32(0x7f800000))==np.uint32(0x7f800000)): raise ValueError("nonfinite model weights")
                # IEEE round to nearest, ties to even then select upper 16 bits.
                bf=((bits + np.uint32(0x7fff) + ((bits >> np.uint32(16)) & np.uint32(1)))>>np.uint32(16)).astype("<u2")
                chunk=bf.tobytes();out.write(chunk);out_sha.update(chunk)
                remaining-=n;processed+=n
                if remaining and processed%(512*1024**2)==0: print(json.dumps({"processed_payload_bytes":processed}),flush=True)
            if stream.read(1) or source_sha.hexdigest()!=expected:raise ValueError("source SHA or length mismatch")
            out.flush(); os.fsync(out.fileno())
            os.link(temp,dest) # never overwrite an existing destination
        finally:
            temp.unlink(missing_ok=True)
    return {"source_bytes":size,"source_sha256":expected,"bf16_bytes":dest.stat().st_size,"bf16_sha256":out_sha.hexdigest()}

def main():
    p=argparse.ArgumentParser();p.add_argument("name",choices=sorted(WEIGHTS));p.add_argument("out",type=Path);p.add_argument("--manifest",type=Path,default=Path(__file__).with_name("official-weights.json"));a=p.parse_args()
    m=json.loads(a.manifest.read_text())[a.name]
    size=int(m["size"]);sha=m["lfs"]["oid"]
    # The output is never accepted without the pinned LFS object digest.
    dest=a.out/a.name;dest.parent.mkdir(parents=True,exist_ok=True)
    with urlopen(Request(f"{ROOT}/{a.name}?forge_bf16_source=1",headers={"Accept-Encoding":"identity"}),timeout=40) as res:
        if res.status!=200 or (res.headers.get("Content-Length") and int(res.headers["Content-Length"])!=size):
            raise ValueError("full response missing or wrong size")
        result=convert(res,size,sha,dest)
    print(json.dumps({"revision":REV,"file":a.name,**result}),flush=True)

if __name__=="__main__": main()
