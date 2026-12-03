"""Run a pinned local endpoint with phase timing and exact known outputs."""
import argparse
import json
import os
from pathlib import Path
import shutil

from http_ab import PINNED_IMPORTS, api_server, request_model, sha

NAMES=("image_encoder","transformer","detokenize","triplane_upsample")


def seconds(start,end):
    if end < start:
        raise ValueError("Out-of-order timing span")
    return (end-start)/1e9


def disjoint(trace,row):
    stages=trace["spans"]
    start,end=trace["start"],trace["finish"]
    once=("load","forward","extract")
    primary=[stages[key] for key in once]
    if set(stages)!=(set(once)|set(NAMES)) or not (
            start<=primary[0][0]<=primary[0][1]<=primary[1][0]<=primary[1][1]<=primary[2][0]<=primary[2][1]<=end):
        raise ValueError("Missing or overlapping main stages")
    child=[stages[key] for key in NAMES]
    if not (primary[1][0]<=child[0][0] and child[-1][1]<=primary[1][1] and
            all(a[1]<=b[0] for a,b in zip(child,child[1:]))):
        raise ValueError("Nested phases overlap or escape the model forward step")
    data={key:seconds(*stages[key]) for key in NAMES}
    data["worker_preprocess"]=seconds(start,primary[0][0])
    data["checkpoint_load"]=seconds(*primary[0])
    data["forward_other"]=seconds(*primary[1])-sum(data[key] for key in NAMES)
    data["marching_grid_and_mesh"]=seconds(*primary[2])
    data["mesh_export_and_checks"]=seconds(primary[2][1],end)
    worker_total=seconds(start,end)
    data["worker_between_stages"]=worker_total-sum(data.values())
    mesh=row["mesh_ms"]/1000
    data["worker_ipc_boot_other"]=mesh-worker_total
    data["rig"]=row.get("rig_ms",0)/1000
    data["upload_api_and_headers_other"]=row["post_to_headers_s"]-mesh-data["rig"]
    if any(t < -.004 for t in data.values()) or abs(sum(data.values())-row["post_to_headers_s"])>.004:
        raise ValueError("Inconsistent service timing")
    data["download"]=row["download_s"]
    data["client_verify_and_write"]=row["verify_write_s"]
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("api","archer","teapot","reference","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--threads",type=int,choices=(4,6))
    a=p.parse_args()
    api=a.api.resolve()
    for name,digest in PINNED_IMPORTS.items():
        if sha((api.parent/name).read_bytes())!=digest:
            raise ValueError("Wrong pinned Forge source")
    a.out.mkdir()
    root=a.out.resolve()
    src=root/"isolated-api"
    shutil.copytree(api.parent,src,ignore=shutil.ignore_patterns("__pycache__"))
    worker=src/"inference_worker.py"
    text=worker.read_text()
    anchor="from cpu_probe import generate"
    if text.count(anchor)!=1:
        raise ValueError("Missing profiler anchor")
    worker.write_text(text.replace(anchor,"from profile_probe import generate"))
    shutil.copyfile(Path(__file__).with_name("profile_probe.py"),src/"profile_probe.py")
    if a.threads==6:
        probe=src/"cpu_probe.py"
        text=probe.read_text()
        anchor='min(4,int(os.getenv("FORGE_CPU_THREADS","4")))'
        if text.count(anchor)!=1:
            raise ValueError("Thread cap anchor mismatch")
        probe.write_text(text.replace(anchor,'min(6,int(os.getenv("FORGE_CPU_THREADS","6")))'))
    os.environ["FORGE_CPU_THREADS"]=str(a.threads or 4)
    os.environ["FORGE_LOCAL_PROFILE_FILE"]=str(root/"worker.jsonl")
    rows=[]
    with api_server(src/api.name,root/"scratch",root/"server.log") as server:
        for i,(fixture,animated) in enumerate(((a.archer,True),(a.teapot,False),(a.archer,True)),1):
            rows.append(request_model(server,fixture,animated,root/f"{i}.glb"))
    trace=[json.loads(line) for line in (root/"worker.jsonl").read_text().splitlines()]
    expected=json.loads(a.reference.read_text())["warm"]["jobs"]
    assert len(trace)==len(rows)==len(expected)==3
    mismatch=[]
    for i,(t,row,old) in enumerate(zip(trace,rows,expected,strict=True)):
        keys=("sha256","input_sha256","joints","clips","triangles")
        row["exact_reference"]=all(row[k]==old[k] for k in keys)
        if not row["exact_reference"]:
            mismatch.append(i+1)
        if (row["cache"]=="hit")!=(i>0) or t["cache_hit"]!=(i>0) or t["threads"]!=(a.threads or 4):
            raise RuntimeError("Unexpected process reuse or thread setting")
        row["exclusive_stage_s"]=disjoint(t,row)
    (root/"profile.json").write_text(json.dumps({"threads":a.threads or 4,"jobs":rows},indent=2)+"\n")
    if mismatch:
        raise RuntimeError(f"GLB differs from reference on job(s) {mismatch}")


if __name__=="__main__":
    main()
