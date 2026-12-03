"""Sample simultaneous PSS/RSS of one exact Forge localhost production process tree."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import select
import signal
import subprocess
import sys
import threading
import time

from http_ab import PINNED_IMPORTS, request_model, sha

KIB_LINE = re.compile(r"^(Rss|Pss):\s+(\d+) kB$", re.M)


def read_tree(pid, proc=Path("/proc")):
    # /proc/PID/task/TID/children is not exposed in every container kernel.
    parent_map = {}
    for entry in proc.iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            # /proc/PID/stat field 4 is PPID; comm in parentheses can contain spaces.
            fields = (entry/"stat").read_text().rsplit(")", 1)[1].split()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        parent_map.setdefault(int(fields[1]), []).append(int(entry.name))
    seen, todo, roles = set(), [pid], {}
    incomplete = False
    while todo:
        item = todo.pop()
        if item in seen:
            continue
        seen.add(item)
        entry = proc / str(item)
        todo.extend(parent_map.get(item, ()))
        try:
            cmd = (entry / "cmdline").read_bytes()
            values = dict(KIB_LINE.findall((entry / "smaps_rollup").read_text()))
        except (FileNotFoundError, ProcessLookupError):
            incomplete = True
            continue
        if set(values) != {"Rss", "Pss"}:
            raise RuntimeError("Expected Linux RSS and PSS from smaps_rollup")
        if item == pid:
            role = "api"
        elif b"rig_adaptive.py" in cmd:
            role = "rig"
        elif b"spawn_main" in cmd:
            role = "inference"
        else:
            role = "aux"
        row = roles.setdefault(role, {"rss_kib": 0, "pss_kib": 0, "processes": 0})
        row["rss_kib"] += int(values["Rss"])
        row["pss_kib"] += int(values["Pss"])
        row["processes"] += 1
    return roles, incomplete


class Sampler(threading.Thread):
    def __init__(self, pid, period=.18):
        super().__init__(daemon=True)
        self.pid, self.period = pid, period
        self.stopped = threading.Event()
        self.rows = []
        self.failure = None

    def run(self):
        try:
            while not self.stopped.is_set():
                t = time.monotonic()
                parts, incomplete = read_tree(self.pid)
                elapsed = time.monotonic() - t
                if "api" not in parts:
                    return
                self.rows.append({"monotonic": t, "sample_s": elapsed, "incomplete": incomplete,
                                  "roles":parts, **{m:sum(r[m] for r in parts.values())
                                                     for m in ("rss_kib", "pss_kib")}})
                self.stopped.wait(max(0, self.period-elapsed))
        except Exception as e:
            self.failure = e


def summarize(rows):
    valid = [r for r in rows if not r["incomplete"]]
    if not valid:
        raise RuntimeError("No complete process samples")
    pss = max(valid, key=lambda r: r["pss_kib"])
    rss = max(valid, key=lambda r: r["rss_kib"])
    rig = [r for r in valid if "rig" in r["roles"] and "inference" in r["roles"]]
    def slim(row):
        return {k: row[k] for k in ("rss_kib", "pss_kib", "roles")}
    return {"samples":len(valid),"incomplete_samples":len(rows)-len(valid),
            "max_sample_read_s": max(r["sample_s"] for r in rows),
            "peak_pss": slim(pss), "peak_rss": slim(rss),
            "peak_pss_during_rig_overlap": slim(max(rig,key=lambda r:r["pss_kib"])) if rig else None}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("api","archer","teapot","reference","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--arm", choices=("baseline","mmap"), default="baseline")
    a=p.parse_args()
    api=a.api.resolve()
    for name,expected in PINNED_IMPORTS.items():
        if a.arm=="mmap" and name=="cpu_probe.py":
            expected="00db1f30b625ebdf86dd3abb4ae4c5972ee66f81d58628b5582247fe8089cbd3"
        if sha((api.parent/name).read_bytes()) != expected:
            raise ValueError("Unexpected pinned API or model implementation")
    a.out.mkdir()
    scratch=a.out/"scratch"
    scratch.mkdir()
    token=secrets.token_hex(32)
    env=dict(os.environ,FORGE_API_TOKEN=token,FORGE_ALLOWED_ORIGINS="",FORGE_STATIC_LOD="0", TMPDIR=str(scratch.resolve()))
    jobs=[]
    with (a.out/"server.log").open("wb") as log:
        proc=subprocess.Popen([sys.executable,str(Path(__file__).with_name("http_ab.py")),"--serve",str(api)],
                stdout=subprocess.PIPE,stderr=log,env=env,start_new_session=True)
        sample=Sampler(proc.pid)
        try:
            if not select.select([proc.stdout],[],[],15)[0]:
                raise RuntimeError("Local server did not listen")
            port=int(proc.stdout.readline())
            server=(f"http://127.0.0.1:{port}",token,0)
            sample.start()
            for i,(fixture,rig) in enumerate(((a.archer,True),(a.teapot,False),(a.archer,True)),1):
                start=time.monotonic()
                row=request_model(server,fixture,rig,a.out/f"{i}.glb")
                end=time.monotonic()
                jobs.append((row,start,end))
        finally:
            sample.stopped.set()
            if sample.ident is not None:
                sample.join(timeout=5)
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(8)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait(5)
            proc.stdout.close()
    if sample.is_alive() or sample.failure:
        raise RuntimeError("Process sampler failed") from sample.failure
    if any(scratch.glob("forge-ai-*")): raise RuntimeError("Job files remained")
    expected=json.loads(a.reference.read_text())["warm"]["jobs"]
    report=[]
    for (row, start,end), old in zip(jobs,expected,strict=True):
        assert all(row[k]==old[k] for k in ("sha256","triangles","joints","clips","input_sha256"))
        rows=[r for r in sample.rows if start <= r["monotonic"] and r["monotonic"]+r["sample_s"]<=end]
        stat=summarize(rows)
        if stat["samples"]<12 or bool(stat["peak_pss_during_rig_overlap"]) != (row["route"]=="rig"):
            raise RuntimeError("Insufficient memory sampling or missing rig overlap")
        report.append({**row,"memory":stat})
    if [x["cache"] for x in report] != ["miss","hit","hit"]:
        raise RuntimeError("Unexpected worker reuse")
    t0=sample.rows[0]["monotonic"]
    (a.out/"samples.jsonl").write_text("".join(json.dumps({**r,"monotonic":r["monotonic"]-t0})+"\n" for r in sample.rows))
    result={"arm":a.arm,"sampling_period_target_s":sample.period,
            "max_sample_start_gap_s":max(b["monotonic"]-a["monotonic"] for a,b in zip(sample.rows,sample.rows[1:])),
            "jobs":report,"sha256_matches_prior_real_runs":True}
    (a.out/"memory.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    main()
