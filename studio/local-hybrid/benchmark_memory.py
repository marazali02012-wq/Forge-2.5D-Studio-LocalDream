"""Linux-only measurements for the local capacity benchmark, not the inference path."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys


def _read(path):
    try:
        return path.read_bytes()
    except OSError:
        return b""


def _kib(raw, label):
    for line in raw.splitlines():
        if line.startswith(label + b":"):
            values = line.split()
            if len(values) == 3 and values[1].isdigit() and values[2] == b"kB":
                return int(values[1])
            break
    return None


def _parent_index(proc):
    links = {}
    try:
        entries = list(proc.iterdir())
    except OSError:
        return links
    for entry in entries:
        if not entry.name.isdecimal():
            continue
        # After the final parenthesis: process state, then parent PID.
        tail = _read(entry / "stat").rsplit(b")", 1)
        columns = tail[1].split() if len(tail) == 2 else ()
        if len(columns) >= 2 and columns[1].isdigit():
            links.setdefault(int(columns[1]), []).append(int(entry.name))
    return links


def snapshot(root_pid, runtime, proc=Path("/proc")):
    """Walk all threads' child lists, including the actual Python model worker."""
    expected = os.fsencode(Path(runtime).resolve() / "worker.py")
    parents = _parent_index(proc)
    seen, rows, todo = set(), {}, [root_pid]
    while todo:
        pid = todo.pop()
        if pid in seen:
            continue
        seen.add(pid)
        entry = proc / str(pid)
        todo.extend(parents.get(pid, ()))
        try:
            for task in list((entry / "task").iterdir()):
                todo.extend(int(s) for s in _read(task / "children").split() if s.isdigit())
        except OSError:
            pass
        raw = _read(entry / "status")
        rows[pid] = {
            "rss": _kib(raw, b"VmRSS"), "hwm": _kib(raw, b"VmHWM"),
            "pss": _kib(_read(entry / "smaps_rollup"), b"Pss"),
            "inference": expected in _read(entry / "cmdline").split(b"\0"),
        }
    return rows


class MemorySamples:
    def __init__(self):
        self.samples = 0
        self.inference = 0
        self.inference_pids = set()
        self.pss, self.rss, self.hwm = [], [], []
        self.max_processes = 0

    def add(self, rows):
        self.samples += 1
        inference = {pid: row for pid, row in rows.items()
                     if row["inference"] and row["rss"] is not None}
        if not inference:
            return
        self.inference += 1
        self.inference_pids.update(inference)
        self.max_processes = max(len(rows), self.max_processes)
        self.hwm.extend(row["hwm"] for row in inference.values() if row["hwm"] is not None)
        for field, target in (("pss", self.pss), ("rss", self.rss)):
            values = [row[field] for row in rows.values()]
            if all(v is not None for v in values):
                target.append(sum(values))

    def summary(self):
        return {
            "samples":self.samples, "inference_samples":self.inference,
            "distinct_inference_processes":len(self.inference_pids),
            "tree_max_processes_with_inference":self.max_processes,
            "complete_pss_samples":len(self.pss), "complete_rss_samples":len(self.rss),
            "sampled_tree_pss_kib_max":max(self.pss, default=None),
            "sampled_tree_rss_kib_max":max(self.rss, default=None),
            "inference_hwm_kib_max":max(self.hwm, default=None),
        }


def run_with_rusage(destination, command):
    # Linux RUSAGE_CHILDREN reports the largest waited descendant, not the sum.
    result = subprocess.run(command, check=False)
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    Path(destination).write_text(json.dumps({"largest_waited_process_peak_rss_kib":peak})+"\n")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(run_with_rusage(sys.argv[1], sys.argv[2:]))
