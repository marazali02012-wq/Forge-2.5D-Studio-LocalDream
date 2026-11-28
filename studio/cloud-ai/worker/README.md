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

API (Authorization: Bearer <FORGE_ACCESS_TOKEN>; Origin must be in ALLOWED_ORIGINS):

| Request | Result |
| --- | --- |
| `POST /v1/jobs` (PNG/JPEG/WebP body, <= 5 MiB, F01.01 intake rules) | `202` new job or `200` existing job `{id, state, message}`; a refused image gets `400`/`413`/`415` with a Turkish `error` and an intake `code` |
| `GET /v1/jobs/<id>` | advances one step: `dataset`, `submitted`, `running`, `verifying`, `ready`, `rejected`, `error` |
| `GET /v1/jobs/<id>/model` | `model/gltf-binary` when `ready` |

The Worker applies the F01.01 checks a file header can answer (type, declared type,
size, dimensions, animation) before any Kaggle call. The checks that need a full
decode (truncated file, fully transparent, single colour) run in the Kaggle session
with `forge_image.py`; such an image ends the session as `error` without a model and
the editor sees the generic job error, not the specific reason.

Tests without any account: `python studio/cloud-ai/worker/bundle_kernel.py --check`
and `node verification/f01/worker_qa.mjs`.
