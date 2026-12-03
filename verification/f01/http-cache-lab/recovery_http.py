"""Controlled recovery smoke test of the pinned local Forge CPU service."""
import argparse
import functools
import importlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from http_ab import PINNED_IMPORTS, request_model, sha

def peak_kib(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1])
    raise RuntimeError("Process peak RSS missing")

def serve(api, evidence):
    sys.path.insert(0, str(api.parent))
    m = importlib.import_module("private_api")
    worker = m.MESH_WORKER
    generate=worker.generate
    calls=0
    seen=[]

    def record(**row):
        with evidence.open("a",encoding="utf-8") as f:
            f.write(json.dumps(row)+"\n")

    @functools.wraps(generate)
    def observe(output,sample,resolution,relax):
        nonlocal calls
        calls+=1
        if calls == 2:
            # Failure belongs to the local test's already warm child only.
            # Deliver the actual job over its pipe, then stop this child once.
            proc=worker.process
            channel=worker.channel
            if not proc or not proc.is_alive() or not channel or len(seen)!=1:
                raise RuntimeError("No previously verified warm worker")
            orig_send=channel.send
            def send_once(payload):
                orig_send(payload)
                start=time.monotonic()
                time.sleep(.45)
                if not proc.is_alive() or channel.poll(0):
                    raise RuntimeError("Worker ended or replied before controlled stop")
                rss=peak_kib(proc.pid)
                proc.kill()
                record(call=calls, event="controlled_stop", seconds_after_pipe_send=time.monotonic()-start,
                       worker_peak_rss_kib=rss)
            channel.send=send_once
            try:
                generate(output,sample,resolution,relax)
            except RuntimeError:
                record(call=calls,event="normal_api_error_path",worker_cleared=worker.process is None)
                raise
            finally:
                channel.send=orig_send
            raise AssertionError("Interrupted job should not produce a model")
        stats=generate(output,sample,resolution,relax)
        pid=worker.process.pid
        seen.append(pid)
        record(call=calls,event="generated",new_worker=len(seen)==1 or seen[-2]!=pid,
               model_reused=stats["model_reused"],worker_peak_rss_kib=peak_kib(pid))
        return stats
    worker.generate=observe
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
    with m.BoundedServer(("127.0.0.1",0),m.Handler) as server:
        print(server.server_address[1],flush=True)
        server.serve_forever()

@contextmanager
def start(api,out):
    import secrets
    import select
    token=secrets.token_hex(32)
    scratch=out/"scratch"
    scratch.mkdir()
    env=dict(os.environ,FORGE_API_TOKEN=token,FORGE_ALLOWED_ORIGINS="",FORGE_STATIC_LOD="0",
             TMPDIR=str(scratch))
    with (out/"local-test.log").open("wb") as log:
        proc=subprocess.Popen([sys.executable,__file__,"--serve",str(api),str(out/"events.jsonl")],
                              stdout=subprocess.PIPE,stderr=log,env=env,start_new_session=True)
        try:
            if not select.select([proc.stdout],[],[],15)[0]:
                raise RuntimeError("Local API start timed out")
            port=int(proc.stdout.readline())
            yield f"http://127.0.0.1:{port}",token,0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(8)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(5)
            proc.stdout.close()

def idle(url,scratch):
    for _ in range(50):
        with urlopen(url+"/health",timeout=3) as r:
            if json.load(r)["busy"] is False:
                break
        time.sleep(.05)
    else: raise RuntimeError("Request lock did not clear")
    if any(scratch.glob("forge-ai-*")):
        raise RuntimeError("Image or result job folder remained after request")

def failed_job(server,fixture):
    origin,token,_=server
    req=Request(origin+"/v1/generate",data=fixture.read_bytes(),
                headers={"Content-Type":"image/png","Authorization":"Bearer "+token},method="POST")
    t=time.monotonic()
    try:
        with urlopen(req,timeout=25):
            raise RuntimeError("Interrupted request succeeded")
    except HTTPError as err:
        try:
            response=json.loads(err.read(4096))
            if (err.code!=500 or response!={"error":"generation failed"} or
                    err.headers.get("X-Forge-GLB-SHA256") is not None):
                raise RuntimeError("Interrupted request produced unintended output") from err
            return {"status":err.code,"seconds":time.monotonic()-t,"glb_delivered":False}
        finally:
            err.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--serve",nargs=2,type=Path)
    for name in ("api","archer","teapot","reference","out"):
        p.add_argument("--"+name,type=Path)
    a=p.parse_args()
    if a.serve:
        return serve(*a.serve)
    if not all((a.api,a.archer,a.teapot,a.reference,a.out)):
        p.error("Use --api --archer --teapot --reference --out")
    a.api=a.api.resolve()
    for name,expected in PINNED_IMPORTS.items():
        if sha((a.api.parent/name).read_bytes())!=expected:
            raise ValueError("Unexpected pinned source hash")
    expected=json.loads(a.reference.read_text())["warm"]["jobs"]
    out=a.out.resolve()
    out.mkdir()
    with start(a.api,out) as server:
        first=request_model(server,a.archer,True,out/"01-archer.glb")
        idle(server[0],out/"scratch")
        fail=failed_job(server,a.teapot)
        idle(server[0],out/"scratch")
        second=request_model(server,a.teapot,False,out/"02-teapot-recovered.glb")
        idle(server[0],out/"scratch")
        third=request_model(server,a.archer,True,out/"03-archer-recovered.glb")
        idle(server[0],out/"scratch")
    rows=[first,second,third]
    keys=("input_sha256","sha256","joints","clips","triangles")
    for row,old in zip(rows,expected,strict=True):
        if any(row[k]!=old[k] for k in keys):
            raise RuntimeError("Recovered result differs from previous validated output")
    if [row["cache"] for row in rows]!=["miss","miss","hit"]:
        raise RuntimeError("Unexpected cache behavior")
    events=[json.loads(x) for x in (out/"events.jsonl").read_text().splitlines()]
    if [(r["call"],r["event"]) for r in events]!=[(1,"generated"),(2,"controlled_stop"),
        (2,"normal_api_error_path"),(3,"generated"),(4,"generated")]:
        raise RuntimeError("Fault and recovery not observed in order")
    if not events[2]["worker_cleared"] or not events[3]["new_worker"] or events[4]["new_worker"]:
        raise RuntimeError("Unexpected worker lifecycle")
    leftovers=[]
    for entry in (out/"scratch").rglob("*"):
        if entry.is_symlink(): raise RuntimeError("Unexpected temporary link")
        if not entry.is_file(): continue
        if not (entry.name=="_remote_module_non_scriptable.py" or
                entry.name.startswith("_remote_module_non_scriptable.cpython-") and entry.suffix==".pyc"):
            leftovers.append(entry.name)
    if leftovers:
        raise RuntimeError("Unexpected temporary artifacts")
    result={"local_api_restarted":False,"interrupted":fail,"output_rows":rows,"events":events,
            "no_job_directories_remained":True,"sha256_matches_prior_real_runs":True}
    (out/"recovery.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":main()
