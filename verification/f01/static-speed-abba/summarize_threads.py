"""Summarize the ABBA real CPU run; use only equal-input, equal-output evidence."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median

ORDER = ("2a", "4a", "4b", "2b")

def summarize(root: Path) -> dict:
    results = {}
    for leg in ORDER:
        rdir = root / leg
        report = json.loads((rdir / "report.json").read_text())
        data = (rdir / "generated.glb").read_bytes()
        if not report.get("real_generation") or data[:4] != b"glTF":
            raise ValueError(f"{leg}: no real GLB")
        start, end = map(int, (rdir / "process_time_ns.txt").read_text().split())
        if not 0 < end - start < 600_000_000_000:
            raise ValueError(f"{leg}: implausible runtime")
        results[leg] = {
            "wall_seconds": (end - start) / 1e9,
            "model_and_mesh_seconds": report["seconds"],
            "model_load_seconds": report["load_seconds"],
            "peak_rss_kib": report["peak_rss_kib_linux"], "faces": report["faces"],
            "input_sha256": report["input_sha256"],
            "prepared_sha256": hashlib.sha256((rdir / "input.png").read_bytes()).hexdigest(),
            "glb_sha256": hashlib.sha256(data).hexdigest(),
        }
    for key in ("input_sha256", "prepared_sha256", "glb_sha256"):
        if len({r[key] for r in results.values()}) != 1:
            raise ValueError(f"{key} differs: no quality-equivalent speed claim")
    m = {n: median(v["wall_seconds"] for k,v in results.items() if k[0] == n) for n in ("2","4")}
    return {"order":ORDER, "samples":results, "wall_median_seconds":m,
            "four_thread_wall_reduction_pct":100*(1-m["4"]/m["2"])}

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    print(json.dumps(summarize(p.parse_args().root), indent=2))
