"""Measure the pinned Forge HTTP pipeline on 127.0.0.1 only. No deploy or credentials."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import select
import signal
import struct
import subprocess
import sys
import time
from urllib.request import Request, urlopen

PNG = bytes.fromhex("89504e470d0a1a0a")
MAX_GLB = 8_000_000
CLIPS = {"idle", "walk", "attack", "hurt", "death"}
PINNED_IMPORTS = {
    "private_api.py": "52c033e9e780fe17c60a13d560d4473dd6f00ede3ee757787ad29efba5874269",
    "inference_worker.py": "d05668243f55236cbc70b55b9d40939d3b5e608f6f1b79636f7e881cbbace411",
    "cpu_probe.py": "71ae93cabaed9498627558e3849058a7eb498a9da7e34bce84ddf66867e7dcdf",
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def verify_glb(raw, claimed, animated):
    if claimed != sha(raw) or not 20 <= len(raw) <= MAX_GLB:
        raise ValueError("Invalid response checksum or byte budget")
    magic, version, total, n, kind = struct.unpack_from("<4sIIII",raw)
    if (magic, version, total, kind) != (b"glTF",2,len(raw),0x4e4f534a) or n < 2 or n % 4 or 20+n > total:
        raise ValueError("Invalid GLB framing")
    d = json.loads(raw[20:20+n])
    skins = d.get("skins", [])
    clips = [a.get("name") for a in d.get("animations",[])]
    joints = [len(s["joints"]) for s in skins]
    if animated:
        if joints != [26] or len(clips) != 5 or set(clips) != CLIPS or not any(
                x.get("skin") == 0 and x.get("mesh") == 0 for x in d.get("nodes", [])):
            raise ValueError("Missing expected animated skin and clips")
    elif joints or clips:
        raise ValueError("Static output should not be skinned or animated")
    p = d["meshes"][0]["primitives"][0]
    vertices = d["accessors"][p["attributes"]["POSITION"]]["count"]
    indices = d["accessors"][p["indices"]]["count"]
    if not 0 < vertices <= 30000 or not 0 < indices <= 180000 or indices % 3:
        raise ValueError("Geometry exceeds or violates mobile budget")
    return {"sha256": claimed, "bytes":len(raw), "vertices":vertices,
            "triangles":indices//3, "joints":sum(joints), "clips":clips}

def parse_timing(header, animated):
    out={}
    for field in header.split(","):
        m=re.fullmatch(r'\s*(mesh|inference|load|rig);dur=([0-9]+(?:\.[0-9]+)?)\s*',field)
        if m:
            k=m[1]+"_ms"
            value=float(m[2])
        else:
            m=re.fullmatch(r'\s*model-cache;desc="(hit|miss)"\s*',field)
            if not m: raise ValueError("Unknown timing field")
            k,value="cache",m[1]
        if k in out or isinstance(value,float) and not math.isfinite(value):
            raise ValueError("Duplicate or non-finite timing")
        out[k]=value
    expected={"mesh_ms","inference_ms","load_ms","cache"} | ({"rig_ms"} if animated else set())
    if set(out) != expected or out["inference_ms"]+out["load_ms"] > out["mesh_ms"]+0.2:
        raise ValueError("Missing or inconsistent stage timing")
    return out

def serve(api):
    sys.path.insert(0,str(api.resolve().parent))
    from private_api import BoundedServer, Handler
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    with BoundedServer(("127.0.0.1",0),Handler) as s:
        print(s.server_address[1],flush=True)
        s.serve_forever()

@contextmanager
def api_server(api, tempdir, log_path):
    token=secrets.token_hex(32)
    tempdir.mkdir()
    t=time.monotonic()
    with log_path.open("wb") as log:
        env=dict(os.environ,FORGE_API_TOKEN=token,FORGE_ALLOWED_ORIGINS="",FORGE_STATIC_LOD="0",
                 TMPDIR=str(tempdir.resolve()))
        p=subprocess.Popen([sys.executable,__file__,"--serve",str(api)],env=env,
                           stdout=subprocess.PIPE,stderr=log,start_new_session=True)
        try:
            if not select.select([p.stdout],[],[],15)[0]:
                raise RuntimeError("Local API did not bind within 15 seconds")
            port=int(p.stdout.readline().decode().strip())
            url=f"http://127.0.0.1:{port}"
            with urlopen(url+"/health",timeout=4) as response:
                if json.load(response).get("busy") is not False:
                    raise RuntimeError("Local API not idle")
            yield url, token, time.monotonic()-t
        finally:
            if p.poll() is None:
                p.terminate()
                try: p.wait(10)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid,signal.SIGKILL)
                    p.wait(5)
            p.stdout.close()
    # torch.distributed RPC can leave its generated helper when the inference
    # subprocess is stopped. Reject any job files, then remove helper-only data.
    for entry in tempdir.rglob("*"):
        if not entry.is_dir() and not (
            entry.name == "_remote_module_non_scriptable.py" or
            entry.parent.name == "__pycache__" and
            re.fullmatch(r"_remote_module_non_scriptable\.cpython-[0-9]+\.pyc",entry.name)
        ):
            raise RuntimeError("Unexpected temporary files after server teardown")
        if entry.is_symlink() or entry.is_dir() and entry.name.startswith("forge-ai-"):
            raise RuntimeError("Job directory remained after server teardown")
    shutil.rmtree(tempdir)

def request_model(server,fixture,animated,dest):
    origin,token,_=server
    raw=fixture.read_bytes()
    if not raw.startswith(PNG) or len(raw)>5*1024*1024:
        raise ValueError("Use only a small vetted PNG fixture")
    request=Request(origin+("/v1/generate-rig" if animated else "/v1/generate"),data=raw,
                    headers={"Content-Type":"image/png","Authorization":"Bearer "+token},method="POST")
    t=time.monotonic()
    with urlopen(request,timeout=440) as r:
        header_time=time.monotonic()
        if r.headers.get_content_type() != "model/gltf-binary":
            raise ValueError("Expected a GLB response")
        declared=int(r.headers["Content-Length"])
        if not 20 <= declared <= MAX_GLB: raise ValueError("Invalid HTTP Content-Length")
        body=r.read(declared+1)
        got=time.monotonic()
        if len(body)!=declared:raise ValueError("Truncated or oversized GLB")
        row=verify_glb(body,r.headers.get("X-Forge-GLB-SHA256"),animated)
        row.update(parse_timing(r.headers.get("Server-Timing",""),animated))
    dest.write_bytes(body)
    row.update(post_to_headers_s=header_time-t, download_s=got-header_time,
               verify_write_s=time.monotonic()-got,input_sha256=sha(raw),
               output=dest.name, route="rig" if animated else "static")
    return row

def run_sequence(mode,api,out,jobs):
    path=out/mode
    path.mkdir()
    enqueued=time.monotonic()
    rows=[]
    def all_jobs(shared=None):
        for i,(name,fixture,animated) in enumerate(jobs):
            dispatched=time.monotonic()
            if shared is None:
                with api_server(api,path/f"tmp-{i}",path/f"server-{i}.log") as server:
                    row=request_model(server,fixture,animated,path/f"{i}-{name}.glb")
                    row["server_start_s"]=server[2]
                    end=time.monotonic()
            else:
                row=request_model(shared,fixture,animated,path/f"{i}-{name}.glb")
                row["server_start_s"]=0
                end=time.monotonic()
            row.update(client_fifo_wait_s=0 if i==0 else dispatched-enqueued,enqueued_to_verified_file_s=end-enqueued)
            rows.append(row)
    if mode=="warm":
        with api_server(api,path/"tmp",path/"server.log") as server:
            all_jobs(server)
            rows[0]["server_start_s"]=server[2]
    else:
        all_jobs()
    return {"mode":mode,"batch_s_including_shutdown":time.monotonic()-enqueued,"jobs":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--serve",type=Path)
    for flag in ("api","archer","teapot","out"):
        p.add_argument("--"+flag,type=Path)
    args=p.parse_args()
    if args.serve: return serve(args.serve)
    if not all((args.api,args.archer,args.teapot,args.out)):p.error("--api, --archer, --teapot and --out are required")
    for name, expected in PINNED_IMPORTS.items():
        if sha((args.api.parent/name).read_bytes()) != expected:
            raise ValueError(f"Wrong pinned version: {name}")
    args.out.mkdir()
    jobs=[("archer",args.archer,True),("teapot",args.teapot,False),("archer",args.archer,True)]
    cold,warm=(run_sequence(mode,args.api,args.out,jobs) for mode in ("cold","warm"))
    cj,wj=cold["jobs"],warm["jobs"]
    if [x["cache"] for x in cj]!=["miss"]*3 or [x["cache"] for x in wj]!=["miss","hit","hit"]:
        raise RuntimeError("Unexpected model cache behavior")
    for x,y in zip(cj,wj,strict=True):
        if (x["sha256"],x["input_sha256"])!=(y["sha256"],y["input_sha256"]):
            raise RuntimeError("Model output changed between cold and warm runs")
    if cj[0]["sha256"]!=cj[2]["sha256"] or cj[0]["input_sha256"]==cj[1]["input_sha256"]:
        raise RuntimeError("A–B–A isolation check failed")
    print(json.dumps({"cold":cold,"warm":warm},indent=2))

if __name__=="__main__":main()
