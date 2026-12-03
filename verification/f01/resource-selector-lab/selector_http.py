"""Exercise the resource decision against the exact local Forge API (no deployment)."""
from dataclasses import asdict
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import sys

from http_ab import PINNED_IMPORTS, api_server, request_model, sha
from apply_memory_candidate import candidate
from resource_policy import choose, detect

CHECKPOINT = {
    "model.ckpt":"429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee",
    "config.yaml":"74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62",
}
THREADS='torch.set_num_threads(max(1,min(4,int(os.getenv("FORGE_CPU_THREADS","4")))))'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for f in ("api","archer","teapot","reference","out"):
        p.add_argument("--"+f,type=Path,required=True)
    p.add_argument("--try-fast",action="store_true")
    p.add_argument("--verified-host-hierarchy",action="store_true",
                   help="Lab operator assertion only after validating hierarchy visibility and host allocation")
    a=p.parse_args()
    api=a.api.resolve()
    for f,h in PINNED_IMPORTS.items():
        if sha((api.parent/f).read_bytes())!=h:
            raise ValueError("Wrong pinned API files")
    if os.getenv("HF_HUB_OFFLINE")!="1":
        raise ValueError("Use the offline local fixture environment")
    b=detect()
    host_ok=a.verified_host_hierarchy and sys.platform=="linux" and platform.machine()=="x86_64"
    selected=choose(b,a.try_fast,host_ok)
    root=a.out.resolve()
    root.mkdir()
    sandbox=root/"isolated-api"
    shutil.copytree(api.parent,sandbox,ignore=shutil.ignore_patterns("__pycache__"))
    f=sandbox/"cpu_probe.py"
    raw=f.read_bytes()
    if selected.loader=="mmap":
        model=Path(os.environ["FORGE_MODEL_PATH"]).resolve()
        for name,h in CHECKPOINT.items():
            if sha((model/name).read_bytes())!=h:
                raise ValueError("Unexpected checkpoint. Refusing mmap")
        raw=candidate(raw)
    s=raw.decode()
    if s.count(THREADS)!=1:
        raise ValueError("No unique CPU thread anchor")
    setter=THREADS if selected.loader=="stock" else THREADS.replace("min(4,","min(6,")
    s=s.replace(THREADS,setter+'\n        with open(os.environ["FORGE_SELECTOR_THREADS_TRACE"],"a",encoding="utf-8") as trace:\n'
        '            trace.write(json.dumps({"threads":torch.get_num_threads(),'
        '"affinity":len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None})+"\\n")')
    compile(s,"cpu_probe.py","exec")
    f.write_text(s)
    os.environ["FORGE_CPU_THREADS"]=str(selected.threads)
    log=root/"worker-threads.jsonl"
    os.environ["FORGE_SELECTOR_THREADS_TRACE"]=str(log)
    results=[]
    with api_server(sandbox/api.name,root/"scratch",root/"server.log") as server:
        for file,rig,name in [(a.archer,True,"archer.glb"),(a.teapot,False,"teapot.glb")]:
            results.append(request_model(server,file,rig,root/name))
    old=json.loads(a.reference.read_text())["warm"]["jobs"][:2]
    for i,(row,ref) in enumerate(zip(results,old,strict=True)):
        if any(row[k]!=ref[k] for k in ("sha256","input_sha256","joints","clips","triangles")):
            raise RuntimeError(f"Unexpected output for {i}")
    actual=[json.loads(line) for line in log.read_text().splitlines()]
    if len(actual)!=2 or any(x["threads"]!=selected.threads or x["affinity"]!=b.affinity for x in actual):
        raise RuntimeError("The worker did not inherit the selected profile")
    (root/"selector.json").write_text(json.dumps({"actual_os_budget":asdict(b),"lab_opt_in":a.try_fast,
       "operator_verified_host":host_ok,"chosen":asdict(selected),"worker":actual,"jobs":results},indent=2)+"\n")


if __name__=="__main__": main()
