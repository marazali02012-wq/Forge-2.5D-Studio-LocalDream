# Forge F01 permanent proxy (Cloudflare Worker, free plan)

Status: code and tests only. Nothing is deployed and no account was created; the
owner creates the free Cloudflare account, the KV namespace and the two secrets.
Until then the session's local server remains a temporary test, not a live service.

What it does, and does not:

- It is only a secure proxy. 3D generation, the mobile LOD and its quality gate run
  inside a private Kaggle **CPU** session (`triposg_kaggle_cpu_kernel.py` writes
  `mobile.glb` and its gate report). The Worker never computes geometry
  (Workers Free: 10 ms CPU and 128 MB per request).
- CPU only. It never requests a GPU or TPU. If Kaggle reports paid scaling as
  anything but `false` for any accelerator, or the quota cannot be read, no job starts.
- Job state lives in KV. The job id is the SHA-256 of the image: sending the same
  image again returns the stored job and never opens a second Kaggle job. Each status
  request advances one idempotent step; an interrupted submission is reconciled by
  looking the notebook up, not by submitting again.
- Keys stay server-side as Worker secrets. The editor holds only a Forge access key.
  Signed Kaggle output URLs are never returned or logged.
- A model is served only when the session report belongs to this job, the mobile gate
  passed, and the GLB's SHA-256, length and header match. Otherwise nothing is served.

- HTTPS only: a plain `http://` request is refused (403) before the key is read, so a
  mistyped URL cannot send the key in clear text.
- `FORGE_ACCESS_TOKEN` must be 32-256 characters of English letters, digits or `. _ ~ -`.
  HTTP headers carry ASCII only; a key with any other letter (the first deployment's key
  had a Turkish `ğ`) can never be sent, so the Worker answers 503 for every request
  until the key is replaced (fail closed, nothing runs).
- KV has no transactions. Admission (limits + job record) and the Kaggle submit step take
  a short claim (random nonce, wait, read back), so simultaneous requests in one location
  cannot upload or submit twice or pass `MAX_ACTIVE` together. KV is eventually
  consistent between locations (up to ~60 s); `MAX_ACTIVE=1` and the Kaggle existence
  check before every submit remain as further guards.

API (Authorization: Bearer <FORGE_ACCESS_TOKEN>; Origin must be in ALLOWED_ORIGINS):

| Request | Result |
| --- | --- |
| `POST /v1/jobs` (PNG/JPEG/WebP body, <= 5 MiB, F01.01 intake rules) | `202` new job or `200` existing job `{id, state, message}`; a refused image gets `400`/`413`/`415` with a Turkish `error` and an intake `code` |
| `GET /v1/jobs/<id>` | advances one step: `dataset`, `submitted`, `running`, `verifying`, `ready`, `rejected`, `error` |
| `GET /v1/jobs/<id>/model` | `model/gltf-binary` when `ready` |
| `GET /v1/health` | read-only: `{kv, kaggle: {reachable, paid_scaling_off}, limits, compute_enabled}`; creates and starts nothing |

The Worker applies the F01.01 checks a file header can answer (type, declared type,
size, dimensions, animation) before any Kaggle call. The checks that need a full
decode (truncated file, fully transparent, single colour) run in the Kaggle session
with `forge_image.py`; such an image ends the session as `error` without a model and
the editor sees the generic job error, not the specific reason.

Tests without any account: `python studio/cloud-ai/worker/bundle_kernel.py --check`
and `node verification/f01/worker_qa.mjs`.

Live deployment (`.github/workflows/forge-cloudflare-deploy.yml`, `deploy_live.py`): never
deletes or recreates; updates the existing Worker `forge-f01-proxy` in place with the one
KV namespace `forge-f01-jobs`, stops before any change if the account has a non-zero
subscription, sets `MAX_ACTIVE=1` and `MAX_NEW_PER_DAY` from the dispatch input (0-3,
default 0 = no compute), then checks the live URL: certificate, plain HTTP 403, missing or
wrong key 401 on every route, foreign Origin 403, unknown job 404, bad image 415, health
(KV, Kaggle reachable, paid scaling off) and, with limit 0, a valid image refused with 429.
