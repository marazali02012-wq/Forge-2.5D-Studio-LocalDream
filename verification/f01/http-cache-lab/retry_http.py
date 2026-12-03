"""Verify exactly one retry of the same real HTTP request after a local worker stop."""
import argparse
from contextlib import contextmanager
import importlib
import json
import os
from pathlib import Path
import secrets
import select
import signal
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from http_ab import request_model
from recovery_http import idle


def serve(api, evidence):
    sys.path.insert(0, str(api.parent))
    m = importlib.import_module("private_api")
    worker = m.MESH_WORKER
    generate = worker.generate
    calls = 0

    def record(**row):
        with evidence.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    def observe(output, sample, resolution, relax, *args, **kwargs):
        nonlocal calls
        calls += 1
        call = calls
        record(event="start", call=call, output_exists=output.exists(), job=output.parent.name)
        if call != 2:
            result = generate(output, sample, resolution, relax, *args, **kwargs)
            record(event="returned", call=call)
            return result
        proc, channel = worker.process, worker.channel
        if not proc or not proc.is_alive() or not channel:
            raise RuntimeError("No warm test worker")
        orig_send = channel.send

        def stop_own_worker(payload):
            orig_send(payload)
            time.sleep(.45)
            if not proc.is_alive() or channel.poll(0):
                raise RuntimeError("Worker answered before injection")
            proc.kill()
            output.mkdir(exist_ok=True)
            (output / "partial-marker").write_text("tests cleanup only")
            record(event="controlled_stop", call=call)

        channel.send = stop_own_worker
        try:
            return generate(output, sample, resolution, relax, *args, **kwargs)
        finally:
            channel.send = orig_send

    worker.generate = observe
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    with m.BoundedServer(("127.0.0.1", 0), m.Handler) as server:
        print(server.server_address[1], flush=True)
        server.serve_forever()


@contextmanager
def start(api, out):
    token = secrets.token_hex(32)
    scratch = out / "scratch"
    scratch.mkdir()
    env = dict(os.environ, FORGE_API_TOKEN=token, FORGE_ALLOWED_ORIGINS="", FORGE_STATIC_LOD="0",
               FORGE_RETRY_WORKER_STOP="1", TMPDIR=str(scratch))
    with (out / "local-test.log").open("wb") as log:
        proc = subprocess.Popen([sys.executable, __file__, "--serve", str(api), str(out / "events.jsonl")],
                                stdout=subprocess.PIPE, stderr=log, env=env, start_new_session=True)
        try:
            if not select.select([proc.stdout], [], [], 15)[0]:
                raise RuntimeError("Local API start timed out")
            port = int(proc.stdout.readline())
            yield f"http://127.0.0.1:{port}", token, 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(8)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(5)
            proc.stdout.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--serve", nargs=2, type=Path)
    for name in ("api", "archer", "teapot", "reference", "out"):
        p.add_argument("--" + name, type=Path)
    a = p.parse_args()
    if a.serve:
        return serve(*a.serve)
    if not all((a.api, a.archer, a.teapot, a.reference, a.out)):
        p.error("Use --api --archer --teapot --reference --out")
    out = a.out.resolve()
    out.mkdir()
    rows = []
    with start(a.api.resolve(), out) as server:
        origin, token, _ = server
        bad = Request(origin + "/v1/generate", data=b"not actually a PNG", method="POST",
                      headers={"Content-Type": "image/png", "Authorization": "Bearer " + token})
        try:
            with urlopen(bad, timeout=5):
                raise AssertionError("Invalid upload accepted")
        except HTTPError as e:
            assert e.code == 400 and e.headers.get("X-Forge-GLB-SHA256") is None
            e.close()
        for file, animated, name in [(a.archer, True, "01-archer.glb"), (a.teapot, False, "02-teapot.glb"),
                                      (a.archer, True, "03-archer.glb")]:
            try:
                rows.append(request_model(server, file, animated, out / name))
            except HTTPError as e:
                raise AssertionError(f"One POST for {name} should return GLB; got HTTP {e.code}") from e
            idle(origin, out / "scratch")
    expected = json.loads(a.reference.read_text())["warm"]["jobs"]
    for row, old in zip(rows, expected, strict=True):
        for key in ("input_sha256", "sha256", "joints", "clips", "triangles"):
            assert row[key] == old[key], (key, row, old)
    assert [r["cache"] for r in rows] == ["miss", "miss", "hit"]
    ev = [json.loads(line) for line in (out / "events.jsonl").read_text().splitlines()]
    assert [(r["call"], r["event"]) for r in ev] == [(1,"start"),(1,"returned"),(2,"start"),
            (2,"controlled_stop"),(3,"start"),(3,"returned"),(4,"start"),(4,"returned")], ev
    assert ev[2]["job"] == ev[4]["job"] and not ev[4]["output_exists"], ev
    (out / "retry.json").write_text(json.dumps({"jobs": rows, "events": ev, "invalid_upload_status": 400,
        "same_http_request_recovered": True, "interrupted_attempt_output_removed": True,
        "no_job_directories_remained": True, "sha256_matches_prior_real_runs": True}, indent=2) + "\n")


if __name__ == "__main__":
    main()
