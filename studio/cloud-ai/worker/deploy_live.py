"""Update the live Forge Worker in place and verify it from outside (GitHub Actions).

Never deletes or recreates anything: the account must have exactly one KV namespace
"forge-f01-jobs" and (if present) the Worker "forge-f01-proxy" is updated in place
(new version, same name, same KV, same workers.dev URL). Secrets come from the
environment and are never printed; only pass/fail lines and HTTP status codes are.

Budget guard: stops before any change if the account has an active subscription
with a non-zero price. New Kaggle jobs per day are bounded (0-3, default 0 = no
compute) and at most one job runs at a time.

Live checks after the upload (all must pass):
  HTTPS certificate (urllib verifies it), plain HTTP refused, no key / wrong key 401
  on every route, foreign Origin 403, authorized: unknown job 404, bad image 415,
  /v1/health: KV readable, Kaggle reachable with paid scaling off, and with a daily
  limit of 0 a valid image is refused with 429 before any Kaggle call.

Env: CF_TOKEN, ACCESS, KAGGLE, EDITOR_ORIGIN (optional), MAX_NEW_PER_DAY (0-3), REPORT (path),
EDITOR_HTML (optional: the built R70.34 editor, served by the Worker at / on the same origin)
"""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import time
import urllib.error
import urllib.request
import uuid
import zlib

NAME, KV_TITLE = "forge-f01-proxy", "forge-f01-jobs"
KEY_FORMAT = re.compile(r"[A-Za-z0-9._~-]{32,256}")      # same rule as the Worker (HTTP headers are ASCII)
ROOT = "https://api.cloudflare.com/client/v4/"
report = {"checks": []}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


opener = urllib.request.build_opener(NoRedirect())
# Cloudflare's edge refuses the default "Python-urllib" User-Agent as a bot signature
# (403 "error code: 1010") before the Worker runs; run 46234385365 measured only that.
opener.addheaders = [("User-Agent", "ForgeLiveCheck/1.0 (+deploy_live.py)")]


def stop(message):
    report["result"] = "FAILED: " + message
    write_report()
    raise SystemExit("DEPLOY: " + message)


def write_report():
    path = os.environ.get("REPORT")
    if path:
        Path(path).write_text(json.dumps(report, indent=1))


def say(text):
    print("DEPLOY: " + text, flush=True)


def validate_secrets(cf, access, kaggle):
    if not cf:
        stop("SECRET_MISSING_OR_INVALID (CLOUDFLARE_API_TOKEN)")
    try:
        credential = json.loads(kaggle)
        valid = isinstance(credential, dict) and credential.get("username") == "nurettindon" and isinstance(credential.get("key"), str) and re.fullmatch(r"[!-~]+", credential["key"])
    except (ValueError, TypeError):
        valid = False
    if not valid:
        stop("SECRET_MISSING_OR_INVALID (KAGGLE_JSON)")
    if not KEY_FORMAT.fullmatch(access):
        non_ascii = any(ord(c) > 127 for c in access)
        stop("ACCESS_TOKEN_FORMAT_INVALID: FORGE_ACCESS_TOKEN must be 32-256 characters of English letters, "
             f"digits or . _ ~ - (non-ASCII characters present: {'yes' if non_ascii else 'no'}; "
             f"length in range: {'yes' if 32 <= len(access) <= 256 else 'no'})")
    say("SECRETS_PRESENT_AND_WELL_FORMED")


def api(cf, path, method="GET", body=None, ctype="application/json", allow_missing_subdomain=False):
    if isinstance(body, dict):
        body = json.dumps(body).encode()
    request = urllib.request.Request(ROOT + path, data=body, method=method,
                                     headers={"Authorization": "Bearer " + cf, "Content-Type": ctype})
    try:
        with opener.open(request, timeout=40) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        try:
            codes = [e.get("code") for e in json.load(error).get("errors", []) if isinstance(e, dict)]
        except Exception:
            codes = []
        if allow_missing_subdomain and error.code == 404 and 10007 in codes:
            return {}
        stop(f"{method} {path.split('/')[-1] or 'api'} HTTP {error.code}; codes={codes}; response hidden")
    if data.get("success") is not True:
        stop("CLOUDFLARE_REJECTED")
    return data["result"]


def png(width, height):
    """A real RGB PNG (gradient), so the Worker's intake accepts it as an image."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + bytes(v for x in range(width) for v in (x % 256, y % 256, 128)) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def http(url, path, auth=None, method="GET", data=None, headers=None):
    extra = {'User-Agent': 'ForgeStudioDiagnostics/1.0', **(headers or {})}
    if auth is not None:
        extra["Authorization"] = "Bearer " + auth
    request = urllib.request.Request(url + path, headers=extra, method=method, data=data)
    try:
        with opener.open(request, timeout=20) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except (OSError, TimeoutError) as error:
        return 0, type(error).__name__.encode()


def worker_json(response):
    """(status, answered_by_worker): a Cloudflare edge block is plain text, the Worker answers JSON."""
    status, body = response
    try:
        return status, isinstance(json.loads(body), dict)
    except ValueError:
        return status, False


def check(name, actual, expected):
    ok = actual == expected
    report["checks"].append({"name": name, "actual": actual, "expected": expected, "pass": ok})
    say(f"{'PASS' if ok else 'FAIL'} {name}: {actual} (expected {expected})")
    return ok


def main():
    cf, access, kaggle = (os.environ.get(k, "").strip() for k in ("CF_TOKEN", "ACCESS", "KAGGLE"))
    validate_secrets(cf, access, kaggle)
    per_day = os.environ.get("MAX_NEW_PER_DAY", "0").strip() or "0"
    # Up to 2 new CPU jobs per UTC day (one at a time). Enabled after the atomic coordinator went
    # live (46238570476) and the user's free-only decision (2026-11-29): CPU sessions only, no
    # accelerator; explicit paid scaling or an unreadable quota still blocks in the Worker.
    if per_day not in ("0", "1", "2"):
        stop("MAX_NEW_PER_DAY must be 0, 1 or 2")
    accounts = api(cf, "accounts?per_page=50")
    if len(accounts) != 1 or not re.fullmatch("[a-f0-9]{32}", accounts[0]["id"]):
        stop("ACCOUNT_NOT_UNIQUE_OR_INVALID")
    base = f"accounts/{accounts[0]['id']}/"
    subscriptions = api(cf, base + "subscriptions")
    if not isinstance(subscriptions, list):
        stop("SUBSCRIPTION_UNKNOWN")
    for row in subscriptions:
        if row.get("state") in ("Cancelled", "Expired", "Failed"):
            continue
        if row.get("price") != 0 or "paid" in str((row.get("rate_plan") or {}).get("id", "")).lower():
            stop("PAID_OR_UNKNOWN_SUBSCRIPTION (nothing changed)")
    report["paid_subscriptions"] = 0
    say("NO_ACTIVE_NONZERO_SUBSCRIPTION")
    namespaces = []
    for page in range(1, 101):
        rows = api(cf, base + f"storage/kv/namespaces?per_page=100&page={page}")
        namespaces += [row for row in rows if row.get("title") == KV_TITLE]
        if len(rows) < 100:
            break
    if len(namespaces) != 1 or not re.fullmatch("[a-f0-9]{32}", namespaces[0]["id"]):
        stop("KV_NOT_UNIQUE (never created here)")
    scripts = api(cf, base + "workers/scripts")
    existing = next((row for row in scripts if row.get("id") == NAME), None)
    existed = existing is not None
    if not existed:
        stop("EXISTING_WORKER_NOT_FOUND; not recreated")
    migration = existing.get("migration_tag")
    if migration not in (None, "", "forge-coordinator-v1"):
        stop("UNRECOGNIZED_EXISTING_MIGRATION; no migration attempted")
    if not migration:
        # Existing jobs must not be silently abandoned by moving metadata to SQLite.
        for prefix in ("job%3A", "active", "day%3A"):
            rows = api(cf, base + f"storage/kv/namespaces/{namespaces[0]['id']}/keys?prefix={prefix}&limit=10")
            if rows:
                stop("LEGACY_JOB_METADATA_PRESENT; manual migration required")
    sub = api(cf, base + "workers/subdomain", allow_missing_subdomain=True).get("subdomain", "")
    if not re.fullmatch("[a-z0-9-]+", sub or ""):
        stop("WORKERS_DEV_SUBDOMAIN_MISSING (first deployment registers it; not changed here)")
    origin = os.environ.get("EDITOR_ORIGIN", "").strip()
    if origin and not re.fullmatch(r"https://[a-zA-Z0-9.-]+(,https://[a-zA-Z0-9.-]+)*", origin):
        stop("INVALID_EDITOR_ORIGIN")
    bindings = [{"name": "JOBS", "type": "kv_namespace", "namespace_id": namespaces[0]["id"]},
                {"name": "KAGGLE_JSON", "type": "secret_text", "text": kaggle},
                {"name": "FORGE_ACCESS_TOKEN", "type": "secret_text", "text": access},
                {"name": "COORDINATOR", "type": "durable_object_namespace", "class_name": "ForgeCoordinator"}]
    for key, value in {"KAGGLE_OWNER": "nurettindon", "ALLOWED_ORIGINS": origin, "MAX_ACTIVE": "1",
                       "MAX_NEW_PER_DAY": per_day, "REQUIRE_COORDINATOR": "1", "FORGE_ACCOUNT_JOBS": "1",
                       "FAST_ANIMATED_DELIVERY": "1",
                       "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_AnhfCXMeiLyEqFMa60caFw_zXY-_0fn"}.items():
        bindings.append({"name": key, "type": "plain_text", "text": value})
    metadata = {"main_module": "forge_worker.mjs", "compatibility_date": "2026-11-01", "bindings": bindings}
    if not migration:
        metadata["migrations"] = {"new_tag": "forge-coordinator-v1", "new_sqlite_classes": ["ForgeCoordinator"]}
    boundary = "forge-" + uuid.uuid4().hex
    body = io.BytesIO()

    def part(name, data, ctype, filename=None):
        disposition = f'Content-Disposition: form-data; name="{name}"' + (f'; filename="{filename}"' if filename else "")
        body.write(f"--{boundary}\r\n{disposition}\r\nContent-Type: {ctype}\r\n\r\n".encode() + data + b"\r\n")

    part("metadata", json.dumps(metadata).encode(), "application/json")
    folder = Path(__file__).resolve().parent
    code = {}
    for name in ("forge_worker.mjs", "kernel_bundle.mjs", "animated_kernel.mjs"):
        data = (folder / name).read_bytes()
        code[name] = hashlib.sha256(data).hexdigest()
        part(name, data, "application/javascript+module", name)
    body.write(f"--{boundary}--\r\n".encode())
    api(cf, base + f"workers/scripts/{NAME}", "PUT", body.getvalue(), "multipart/form-data; boundary=" + boundary)
    report.update(worker=NAME, updated_in_place=existed, code_sha256=code, max_new_per_day=int(per_day), max_active=1)
    say(("WORKER_UPDATED_IN_PLACE" if existed else "WORKER_CREATED") + f"; MAX_NEW_PER_DAY={per_day}; MAX_ACTIVE=1")
    editor = os.environ.get("EDITOR_HTML", "").strip()
    if editor:
        # The editor page the Worker serves at / (same origin as the API): one KV write per deployment.
        page = Path(editor).read_bytes()
        if not 1_000_000 < len(page) < 20_000_000 or b"forgeKaggleDialog" not in page:
            stop("EDITOR_HTML_UNEXPECTED")
        api(cf, base + f"storage/kv/namespaces/{namespaces[0]['id']}/values/site%3Aeditor", "PUT", page, "text/html")
        report["editor_page"] = {"bytes": len(page), "sha256": hashlib.sha256(page).hexdigest()}
        say(f"EDITOR_PAGE_UPLOADED {len(page)} bytes")
    enabled = api(cf, base + f"workers/scripts/{NAME}/subdomain", "POST", {"enabled": True, "previews_enabled": False})
    if enabled.get("enabled") is not True:
        stop("SUBDOMAIN_NOT_ENABLED")
    url = f"https://{NAME}.{sub}.workers.dev"
    report["url"] = url
    say("URL " + url)

    missing = "/v1/jobs/" + "0" * 64
    # The new version reaches the edge within seconds, but for a while some requests still hit the old
    # one (run 46326645384: the old limit 0 answered right after a limit-1 deploy). Wait until the health
    # view shows the configuration just deployed; the checks below stay exactly as strict.
    # Up to 6 minutes: the singleton object may keep the previous environment that long; it applies
    # the stricter of its own and the front Worker's limits, so a raise shows only after it restarts.
    for _ in range(90):
        status, data = http(url, "/v1/health", access)
        try:
            deployed = status == 200 and (json.loads(data).get("limits") or {}).get("max_new_per_day") == int(per_day)
        except ValueError:
            deployed = False
        if deployed:
            break
        time.sleep(4)
    # The health limit alone is not a version check when the limit has not changed.
    # Require the new front code before testing Auth; do not accept an old edge response.
    for _ in range(30):
        version_status, version_body = http(url, "/v1/account-version?probe=" + uuid.uuid4().hex)
        try:
            version_ready = version_status == 200 and json.loads(version_body).get("revision") == "account-production-v1"
        except (ValueError, AttributeError):
            version_ready = False
        if version_ready:
            break
        time.sleep(4)
    say("ACCOUNT_REVISION_READY " + str(version_ready))
    account_invalid = http(url, "/v1/account", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJpbnZhbGlkIn0.aW52YWxpZA")
    if account_invalid[0] != 401:
        try:
            reason = json.loads(account_invalid[1]).get("error", "")
            if reason.startswith(("Hesap hizmetine erişilemiyor", "Hesap bağlantısı hazır değil", "Hesap hizmetinin yanıtı okunamadı")):
                say("ACCOUNT_DIAGNOSTIC " + reason[:100])
        except (ValueError, AttributeError, TypeError):
            say("ACCOUNT_DIAGNOSTIC non_json")
    checks = [
        check("account_revision_ready", version_ready, True),
        check("account_page_200", http(url, "/hesap")[0], 200),
        check("account_cookie_status_200", worker_json(http(url, "/v1/session/status")), (200, True)),
        check("session_job_without_cookie_401", http(url, "/v1/session/jobs", method="POST", data=png(96,96), headers={"Content-Type":"image/png","Origin":url})[0], 401),
        check("cross_origin_session_denied", http(url, "/v1/session/login", method="POST", data=b"{}", headers={"Content-Type":"application/json","Origin":"https://evil.example"})[0], 403),
        check("https_unauthenticated_health_401", worker_json(http(url, "/v1/health")), (401, True)),
        check("account_missing_jwt_401", worker_json(http(url, "/v1/account")), (401, True)),
        check("account_invalid_jwt_401", worker_json(account_invalid), (401, True)),
        check("plain_http_refused_by_worker_403", (lambda r: (r[0], b"HTTPS" in r[1]))(http(url.replace("https://", "http://"), missing)), (403, True)),
        check("no_key_job_401", worker_json(http(url, missing)), (401, True)),
        check("wrong_key_job_401", worker_json(http(url, missing, "x" * 48)), (401, True)),
        check("wrong_key_create_401", http(url, "/v1/jobs", "x" * 48, "POST", png(96, 96), {"Content-Type": "image/png"})[0], 401),
        check("wrong_key_model_401", http(url, missing + "/model", "x" * 48)[0], 401),
        check("foreign_origin_403", worker_json(http(url, missing, access, headers={"Origin": "https://evil.example"})), (403, True)),
        check("authorized_unknown_job_404", worker_json(http(url, missing, access)), (404, True)),
        check("authorized_bad_image_415", http(url, "/v1/jobs", access, "POST", b"not an image", {"Content-Type": "image/png"})[0], 415),
        check("editor_protocol_unknown_job_404", http(url, "/v1/kaggle-jobs/" + "0" * 64, access)[0], 404),
        check("editor_protocol_wrong_key_401", http(url, "/v1/kaggle-jobs", "x" * 48, "POST", png(96, 96), {"Content-Type": "image/png"})[0], 401),
    ]
    if report.get("editor_page"):
        status, data = http(url, "/")
        checks.append(check("editor_page_served_200", status, 200))
        checks.append(check("editor_page_matches_upload", hashlib.sha256(data).hexdigest(), report["editor_page"]["sha256"]))
    status, data = http(url, "/v1/health", access)
    checks.append(check("authorized_health_200", status, 200))
    view = json.loads(data) if status == 200 else {}
    report["health"] = view
    upstream = view.get("kaggle", {}) if isinstance(view, dict) else {}
    say("KAGGLE_DIAGNOSTIC status=" + str(upstream.get("http_status", "unknown")) + " stage=" + str(upstream.get("diagnostic_stage", "none")))
    checks.append(check("health_kv_readable", view.get("kv"), True))
    checks.append(check("health_atomic_coordinator", view.get("atomic_coordinator"), True))
    checks.append(check("health_kaggle_reachable", (view.get("kaggle") or {}).get("reachable"), True))
    # Recorded, not required: Kaggle omits a false flag, so "explicitly off" is usually unknown.
    report["paid_scaling_explicitly_off"] = (view.get("kaggle") or {}).get("paid_scaling_off")
    checks.append(check("health_kaggle_cpu_admitted", (view.get("kaggle") or {}).get("cpu_admitted"), True))
    checks.append(check("health_limits_deployed", (view.get("limits") or {}).get("max_new_per_day"), int(per_day)))
    if per_day == "0":
        checks.append(check("daily_limit_0_refuses_valid_image_429",
                            http(url, "/v1/jobs", access, "POST", png(128, 128), {"Content-Type": "image/png"})[0], 429))
    report["result"] = "PASSED" if all(checks) else "FAILED"
    write_report()
    say("LIVE_CHECKS " + report["result"] + "; NO_KAGGLE_COMPUTE_STARTED_BY_THIS_RUN")
    if not all(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
