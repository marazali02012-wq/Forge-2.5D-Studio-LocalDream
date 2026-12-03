"""One real generation through the live Worker: submit an image, poll until the job ends, fetch the GLB.

The Worker creates at most one private Kaggle CPU session for the image (job id =
SHA-256 of the image; the same image never opens a second session) and serves only
a model whose hash, size, header and the session's own mobile gate all check out.
This script only talks to the Worker over HTTPS with the access key; it never sees
Kaggle credentials. Each poll advances the Worker's job by one idempotent step.

Env: URL (https://...workers.dev), ACCESS (key, never printed), IMAGE (path),
     WAIT_MINUTES (default 330), POLL_SECONDS (default 120), OUT (folder)
Writes OUT/report.json and, when ready, OUT/model.glb. Exit 0 only after verified download. Exit 2 when still pending and 1 for a terminal failure.
"""
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
TERMINAL = {"ready", "rejected", "error"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = urllib.request.build_opener(NoRedirect())
opener.addheaders = [("User-Agent", "ForgeLiveJob/1.0")]   # Cloudflare blocks the default Python-urllib UA (1010)


def call(url, path, access, method="GET", data=None, ctype=None):
    headers = {"Authorization": "Bearer " + access}
    if ctype:
        headers["Content-Type"] = ctype
    request = urllib.request.Request(url + path, data=data, method=method, headers=headers)
    try:
        with opener.open(request, timeout=90) as response:
            return response.status, response.read(), dict(response.headers)
    except urllib.error.HTTPError as error:
        return error.code, error.read(), dict(error.headers)
    except (OSError, TimeoutError) as error:
        return 0, type(error).__name__.encode(), {}


def main():
    url, access = os.environ["URL"].rstrip("/"), os.environ["ACCESS"].strip()
    if not url.startswith("https://"):
        raise SystemExit("LIVE: URL must be https")
    image = Path(os.environ["IMAGE"])
    out = Path(os.environ.get("OUT", "live-job"))
    out.mkdir(parents=True, exist_ok=True)
    wait = float(os.environ.get("WAIT_MINUTES", "330")) * 60
    every = float(os.environ.get("POLL_SECONDS", "120"))
    raw = image.read_bytes()
    report = {"image": image.as_posix(), "image_sha256": hashlib.sha256(raw).hexdigest(), "url": url,
              "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "states": []}

    def save():
        (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))

    animated = os.environ.get("FORGE_LIVE_MODE") == "animated"
    expected = hashlib.sha256(("forge:animated:v1:"+report["image_sha256"]).encode()).hexdigest() if animated else report["image_sha256"]
    path = "/v1/jobs?mode=animated" if animated else "/v1/jobs"
    admission_start = time.monotonic()
    while True:
        status, body, _ = call(url, path, access, "POST", raw, MEDIA[image.suffix.lower()])
        if status != 429 or time.monotonic() - admission_start >= 600:
            break
        # Only the previously admitted job is running. Its coordinator alarm advances
        # it independently. Do not retry a daily/account quota refusal.
        try:
            full = json.loads(body).get("error", "").startswith("Aynı anda")
        except ValueError:
            full = False
        if not full:
            break
        print("LIVE: waiting for the occupied free CPU slot",flush=True)
        time.sleep(30)
    report["admission_wait_seconds"] = round(time.monotonic()-admission_start,2)
    report["submit_http"] = status
    try:
        job = json.loads(body)
    except ValueError:
        job = {}
    print(f"LIVE: submit HTTP {status} {json.dumps(job, ensure_ascii=False)[:300]}", flush=True)
    if status not in (200, 202) or (job.get("id") != expected or (animated and job.get("mode") != "animated")):
        report["result"] = "NOT_STARTED"
        save()
        raise SystemExit(1)
    start, last = time.monotonic(), None
    while True:
        state = job.get("state")
        if state != last:
            minute = round((time.monotonic() - start) / 60, 1)
            report["states"].append({"state": state, "minute": minute, "message": job.get("message")})
            print(f"LIVE: {minute} min -> {state}: {job.get('message')}", flush=True)
            last = state
            save()
        if state in TERMINAL or time.monotonic() - start > wait:
            break
        time.sleep(every)
        for attempt in range(5):                     # transient network or 5xx: the job is server-side
            status, body, _ = call(url, "/v1/jobs/" + job["id"], access)
            if status == 200:
                job = json.loads(body)
                break
            print(f"LIVE: poll HTTP {status} (attempt {attempt + 1})", flush=True)
            time.sleep(30)
    report["final_state"] = job.get("state")
    if job.get("created"):
        from datetime import datetime, timezone
        report["seconds_since_admission"] = round((datetime.now(timezone.utc)-datetime.fromisoformat(job["created"].replace("Z","+00:00"))).total_seconds(),2)
    report["minutes"] = round((time.monotonic() - start) / 60, 1)
    if job.get("state") == "ready":
        transfer_start = time.monotonic()
        report["submit_to_ready_observed_seconds"] = round(transfer_start - admission_start, 3)
        status, data, headers = call(url, f"/v1/jobs/{job['id']}/model", access)
        transfer_end = time.monotonic()
        report["model_download_seconds"] = round(transfer_end - transfer_start, 3)
        summary = job.get("model") or {}
        ok = (status == 200 and headers.get("Content-Type") == "model/gltf-binary"
              and hashlib.sha256(data).hexdigest() == summary.get("sha256"))
        report.update(model_http=status, model_bytes=len(data), model_sha256=hashlib.sha256(data).hexdigest(),
                      model_summary=summary, model_verified=ok)
        if ok:
            (out / "model.glb").write_bytes(data)
            written = time.monotonic()
            report["model_verify_write_seconds"] = round(written - transfer_end, 3)
            report["submit_to_verified_file_seconds"] = round(written - admission_start, 3)
    if report.get("model_verified"):
        report["result"] = "MODEL_READY"
    elif job.get("state") in TERMINAL:
        report["result"] = f"NO_MODEL ({job.get('state')})"
    else:
        # Still running when this run's wait ended (a Kaggle CPU session takes 2-4 h). Not a result:
        # reported as PENDING, and a later run polls the same job. Run 46275583394 showed a running
        # job as a failed test.
        report["result"] = f"PENDING ({job.get('state')})"
    save()
    print("LIVE: " + report["result"], flush=True)
    if report["result"].startswith("PENDING"):
        print(f"::warning::Job {job.get('id', '')[:12]} is still {job.get('state')}; no result yet. Run again later to poll it.")
        raise SystemExit(2)
    elif not report.get("model_verified"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
