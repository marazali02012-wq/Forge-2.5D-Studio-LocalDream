"""Timing accounting against a replay of a real GLB. Never contacts a provider."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("forge_live", root / "studio/cloud-ai/worker/live_job.py")
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)
model = Path(sys.argv[1]).read_bytes()
expected = hashlib.sha256(model).hexdigest()
input_bytes = b"isolated timing test only"
sha = hashlib.sha256(input_bytes).hexdigest()
job = hashlib.sha256(("forge:animated:v1:" + sha).encode()).hexdigest()
clock = [100.0]
def tick(seconds):
    clock[0] += seconds
def call(url, path, access, method="GET", data=None, ctype=None):
    if method == "POST":
        assert path == "/v1/jobs?mode=animated"
        tick(2)
        return 202, json.dumps(dict(id=job, state="running", mode="animated")).encode(), {}
    if path.endswith("/model"):
        tick(3.25)
        return 200, model, {"Content-Type": "model/gltf-binary"}
    tick(1)
    return 200, json.dumps(dict(id=job, state="ready", mode="animated", model=dict(sha256=expected))).encode(), {}

with tempfile.TemporaryDirectory() as base:
    p = Path(base)
    source = p / "input.png"
    source.write_bytes(input_bytes)
    out = p / "proof"
    with patch.dict(os.environ, dict(URL="https://replay.invalid", ACCESS="unused", IMAGE=str(source), OUT=str(out),
                   POLL_SECONDS="20", FORGE_LIVE_MODE="animated")), patch.object(target,"call",call),          patch.object(target.time,"monotonic",lambda: clock[0]), patch.object(target.time,"sleep",tick):
        target.main()
    r = json.loads((out / "report.json").read_text())
    assert r["result"] == "MODEL_READY"
    assert (out / "model.glb").read_bytes() == model
    assert r["submit_to_ready_observed_seconds"] == 23
    assert r["model_download_seconds"] == 3.25
    assert r["model_verify_write_seconds"] == 0
    assert r["submit_to_verified_file_seconds"] == 26.25
    print("1 timing-accounting replay passed (injected test clock; not live performance)")
