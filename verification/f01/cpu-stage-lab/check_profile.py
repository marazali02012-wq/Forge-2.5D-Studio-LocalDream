"""Validate additive CPU stage telemetry and unchanged output bytes for an A/B."""
import hashlib
import json
import math
from pathlib import Path
import sys

EXPECTED = {"imports", "prepare", "load", "forward", "extract",
            "winding_and_export", "relax_and_check", "reimport_and_check", "generate_total"}

def verify(before, after):
    a = json.loads((before / "report.json").read_text())
    b = json.loads((after / "report.json").read_text())
    assert a["real_generation"] and b["real_generation"]
    assert a["input_sha256"] == b["input_sha256"]
    times = b["lab_stage_seconds"]
    assert set(times) == EXPECTED
    assert all(math.isfinite(s) and s >= 0 for s in times.values())
    measured = sum(x for k, x in times.items() if k not in {"imports", "generate_total"})
    assert -0.00001 <= times["generate_total"] - measured < max(1, times["generate_total"] * .02)
    for key in {"vertices", "faces", "watertight", "relaxation", "normals_exported", "vertex_color"}:
        assert a[key] == b[key], key
    files = {}
    for name in ("input.png", "generated.glb", "relaxed.glb"):
        p, q = before / name, after / name
        assert p.is_file() == q.is_file()
        if p.is_file():
            d1 = hashlib.sha256(p.read_bytes()).hexdigest()
            d2 = hashlib.sha256(q.read_bytes()).hexdigest()
            assert d1 == d2, name
            files[name] = d2
    assert "generated.glb" in files
    return {"identical_sha256": files, "stages_seconds": times,
            "vertices": b["vertices"], "faces": b["faces"]}

if __name__ == "__main__":
    print(json.dumps(verify(*map(Path, sys.argv[1:])), indent=2))
