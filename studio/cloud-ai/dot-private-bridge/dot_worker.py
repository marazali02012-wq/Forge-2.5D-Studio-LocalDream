"""Outbound-only Forge worker for a private test queue. No incoming port."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX = 1_500_000
AID = re.compile(r"[0-9a-f-]{36}")
SHA = re.compile(r"[0-9a-f]{64}")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class Queue:
    def __init__(self, url, token, access_id="", access_secret="", pilot_host=""):
        u = urlsplit(url)
        if (not u.hostname or u.username is not None or u.password is not None
                or u.path not in ("", "/") or u.query or u.fragment
                or (u.scheme != "https" and not (u.scheme == "http" and u.hostname == "127.0.0.1"))):
            raise ValueError("Özel HTTPS adresi veya yerel 127.0.0.1 gerekli.")
        if not 32 <= len(token) <= 128:
            raise ValueError("Ayrı işçi anahtarı eksik.")
        local = u.hostname == "127.0.0.1"
        self.access = {}
        if local and (access_id or access_secret or pilot_host):
            raise ValueError("Test loopback adresine Cloudflare Access sırrı gönderilmez.")
        if pilot_host:
            if local or u.hostname != pilot_host or bool(u.port) or access_id or access_secret:
                raise ValueError("Özel pilotun onaylanan HTTPS adresi gerekli; Access ile karıştırılamaz.")
            if not SHA.fullmatch(token):
                raise ValueError("Özel pilotta 32 bayt rastgele işçi anahtarı gerekli.")
        elif not local:
            if not access_id or not access_secret or any("\r" in v or "\n" in v for v in (access_id, access_secret)):
                raise ValueError("Uzak pilot için Cloudflare Access servis kimliği ve sırrı gerekli.")
            self.access = {"CF-Access-Client-Id": access_id, "CF-Access-Client-Secret": access_secret}
        self.url, self.token = url.rstrip("/"), token
        # Do not send a local-test secret through proxy environment variables.
        self.opener = build_opener(NoRedirect(), *([ProxyHandler({})] if u.hostname == "127.0.0.1" else []))

    def call(self, path, method="GET", data=None, lease=None, meta=None):
        h = {"Authorization": "Bearer " + self.token, **(meta or {}), **self.access}
        if lease:
            h["X-Forge-Lease"] = lease
        with self.opener.open(Request(self.url + path, data=data, headers=h, method=method), timeout=18) as result:
            body = result.read(MAX + 1)
            if len(body) > MAX:
                raise ValueError("Yanıt boyutu sınırı aşıldı.")
            return result.status, body

def generate(runtime, image, output, gpu_python, limit=300):
    cmd = [sys.executable, str(runtime / "manager.py"), "--runtime", str(runtime), "--image", str(image),
           "--output", str(output), "--device", "auto", "--threads", "4"]
    if gpu_python:
        cmd.extend(["--gpu-python", str(gpu_python.absolute())])
    # Keep diagnostics private. The real worker handles its own input validation and network isolation.
    with (image.parent / "compute.log").open("wb") as log:
        child = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                                 env=os.environ | {"FORGE_CPU_LOW_MEMORY": "1"})
        try:
            if child.wait(timeout=limit) != 0:
                raise RuntimeError("Forge üretimi geçmedi.")
        finally:
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()

def one(queue, runtime, gpu_python):
    state, raw = queue.call("/worker/claim", "POST", b"", meta={"X-Forge-Capability": "delivery-v2"})
    if state == 204:
        return None
    j = json.loads(raw)
    job, lease, digest = j["id"], j["lease"], j["input_sha256"]
    if not AID.fullmatch(job) or not AID.fullmatch(lease) or not SHA.fullmatch(digest):
        raise ValueError("İş kimliği veya görsel özeti geçersiz.")
    path = "/worker/jobs/" + job
    try:
        _, image_bytes = queue.call(path + "/input", lease=lease)
        if hashlib.sha256(image_bytes).hexdigest() != digest:
            raise ValueError("Kuyruktaki fotoğraf özeti tutmadı.")
        with tempfile.TemporaryDirectory(prefix="forge-private-worker-") as scratch:
            work = Path(scratch)
            image, output = work / "image", work / "output"
            image.write_bytes(image_bytes)
            limit = j.get("compute_limit", 300)
            if type(limit) is not int or not 30 <= limit <= 300:
                raise ValueError("Geçersiz çalışma süresi.")
            generate(runtime, image, output, gpu_python, *([limit] if limit != 300 else []))
            model = output / "generated.glb"
            report = json.loads((output / "report.json").read_text())
            if (report.get("real_generation") is not True or report.get("input_sha256") != digest
                    or report.get("network_guard") != "Linux seccomp AF_INET/AF_INET6 self-check passed"
                    or not 28 <= model.stat().st_size <= MAX):
                raise ValueError("Gerçek ve ağsız model çıktısı doğrulanamadı.")
            data = model.read_bytes()
            if j.get("upright") is True:
                from static_frame import forge_upright
                data = forge_upright(data)
                if len(data) > MAX:
                    raise ValueError("Dik model boyut sınırını aşıyor.")
            sha = hashlib.sha256(data).hexdigest()
            queue.call(path + "/result", "POST", data, lease=lease, meta={
                "Content-Type": "model/gltf-binary", "X-SHA256": sha, "X-Forge-Device": report["device"]
            })
            return {"status":"done", "device":report["device"], "sha256":sha,
                    "bytes":len(data), "worker_seconds":report["worker_wall_seconds"]}
    except Exception:
        # On failure no replacement or partial GLB is published.
        try:
            queue.call(path + "/fail", "POST", b"", lease=lease)
        except Exception:
            pass
        raise

def serve_continuously(queue, runtime, gpu_python, pause=time.sleep):
    """Keep polling, with recovery from network/worker interruption."""
    failures = 0
    while True:
        try:
            result = one(queue, runtime, gpu_python)
        except HTTPError as error:
            # Wrong credentials, endpoint or protocol cannot heal on retry.
            if error.code in (401, 403, 404, 426):
                raise
            failures += 1
            pause(min(30, 2 ** min(failures, 5)))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError):
            failures += 1
            pause(min(30, 2 ** min(failures, 5)))
        else:
            failures = 0
            if result is None:
                pause(3)
            else:
                print(json.dumps(result, ensure_ascii=False), flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--private-pilot-host", default="")
    p.add_argument("--gpu-python", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--wait-seconds", type=int, default=0)
    mode.add_argument("--continuous", action="store_true", help="Keep an already authorized private worker connected.")
    p.add_argument("--max-jobs", type=int, choices=range(1,7), default=1)
    a = p.parse_args()
    runtime = a.runtime.resolve()
    if not (runtime / "manager.py").is_file() or not (runtime / "runtime.json").is_file():
        p.error("Doğrulanmış Forge kurulumu gerekli.")
    if a.continuous and a.max_jobs != 1:
        p.error("--continuous uses the one-job worker loop.")
    if not 0 <= a.wait_seconds <= 1800:
        p.error("Bekleme sınırı 0–1800 saniye.")
    try:
        q = Queue(a.url, os.environ.get("FORGE_BRIDGE_WORKER_TOKEN", ""),
                  os.environ.get("FORGE_BRIDGE_ACCESS_ID", ""), os.environ.get("FORGE_BRIDGE_ACCESS_SECRET", ""),
                  a.private_pilot_host)
        if a.continuous:
            serve_continuously(q, runtime, a.gpu_python)
            return 0
        until = time.monotonic() + a.wait_seconds
        done = 0
        while done < a.max_jobs:
            result = one(q, runtime, a.gpu_python)
            if result:
                print(json.dumps(result, ensure_ascii=False), flush=True)
                done += 1
                continue
            if time.monotonic() >= until:
                if not done:
                    print(json.dumps({"status":"idle"}), flush=True)
                return 0
            time.sleep(min(3, max(0, until - time.monotonic())))
        return 0
    except HTTPError as e:
        print(f"Özel kuyruk isteği reddedildi (HTTP {e.code}).", file=sys.stderr)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError) as e:
        print(f"Özel üretim tamamlanamadı ({type(e).__name__}).", file=sys.stderr)
    return 1

if __name__ == "__main__":
    def stop_worker(_signal, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop_worker)
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(0)

