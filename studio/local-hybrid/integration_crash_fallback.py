"""Inject a real native exit and a follow-up probe; verify actual offline CPU output."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import manager

p = argparse.ArgumentParser(description=__doc__)
for name in ("runtime", "image", "output", "reference"):
    p.add_argument(name, type=Path)
a = p.parse_args()
assert not a.output.exists()
available = {"backend": "cuda", "torch_version": "test+cuda",
             "devices": [{"index": 0, "usable": True}]}
removed = {"backend": "cuda", "torch_version": "test+cuda", "devices": [],
           "reason": "No usable device or driver for this PyTorch runtime"}
base_run = manager.run
attempts = []
native_status = []

def run_attempt(args, device, interpreter):
    attempts.append(device)
    if device == "cuda:0":
        args.output.mkdir()
        (args.output / "partial-do-not-publish").touch()
        try:
            subprocess.run([sys.executable, "-I", "-c",
                "import os,resource,signal;resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.kill(os.getpid(),signal.SIGABRT)"],
                check=True, timeout=15)
        except subprocess.CalledProcessError as exc:
            native_status.append(exc.returncode)
            raise
        raise AssertionError("Expected a real signal exit")
    return base_run(args, device, interpreter)

argv = ["manager.py", "--runtime", str(a.runtime), "--image", str(a.image),
        "--output", str(a.output), "--gpu-python", sys.executable, "--threads", "4"]
with patch.object(sys, "argv", argv), patch.object(manager, "inspect_gpu", side_effect=[available, removed]) as probe:
    with patch.object(manager, "run", side_effect=run_attempt):
        manager.main()
assert attempts == ["cuda:0", "cpu"] and native_status == [-6] and probe.call_count == 2
assert not (a.output / "partial-do-not-publish").exists()
result = json.loads((a.output / "manager.json").read_text())
worker = json.loads((a.output / "report.json").read_text())
assert result["first_selected"] == "cuda:0" and result["selected"] == "cpu"
assert result["fallback_reason"] == "cuda_unavailable_after_worker_crash"
assert worker["device"] == "cpu" and worker["real_generation"] is True
glb = (a.output / "generated.glb").read_bytes()
assert glb == a.reference.read_bytes()
print(json.dumps({"injected_gpu_fault": True, "physical_gpu_disconnect": False,
    "real_native_exit": native_status[0], "actual_cpu_production": True,
    "attempts": attempts, "reason": result["fallback_reason"],
    "worker_seconds": worker["worker_wall_seconds"], "triangles": worker["faces"],
    "network_guard": worker["network_guard"], "reference_byte_identical": True,
    "sha256": hashlib.sha256(glb).hexdigest()}, indent=2))
