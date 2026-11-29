"""Read-only: status and verified outputs of existing Forge Kaggle CPU sessions (no submission).

For each case=job (job = SHA-256 of the input image, as kaggle_cpu_batch.py names its
sessions) this asks Kaggle for the session status and, when it is complete, downloads
model.glb (raw), the session's own mobile.glb (LOD, orientation, colour) and mask.png,
each checked against the session report by the production provider. It never creates a
dataset or notebook and never starts compute.

Env: KAGGLE_JSON (legacy kaggle.json, preferred) or KAGGLE_API_TOKEN, KAGGLE_OWNER (default nurettindon)
Usage: python kaggle_fetch_outputs.py OUT_DIR case=job ...
"""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
from kaggle_provider import Kaggle, ProviderError  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kaggle_cpu_batch import store_report  # noqa: E402


def main():
    out = Path(sys.argv[1])
    owner = os.environ.get("KAGGLE_OWNER", "nurettindon")
    legacy = os.environ.get("KAGGLE_JSON", "").strip()
    # The legacy kaggle.json credential works where the KGAT token is now rejected (401).
    provider = Kaggle(owner, os.environ.get("KAGGLE_API_TOKEN", "").strip(), "unused-for-cpu", accelerator="cpu",
                      legacy=json.loads(legacy) if legacy else None)
    summary = {}
    for item in sys.argv[2:]:
        case, job = item.split("=", 1)
        slug = f"forge-f01-job-{job[:32]}"
        row = summary.setdefault(case, {"job": job, "slug": slug})
        try:
            row["status"] = provider.status(slug)
            # The session's own log (read-only), to find why an in-session step failed. Only the
            # tail and the error lines are kept; the notebook has no credentials to print.
            listing = provider.rpc("kernels.KernelsApiService", "ListKernelSessionOutput",
                                   {**provider.target(slug), "versionLabel": "v1", "pageSize": 100})
            log = listing.get("log")
            if isinstance(log, str) and log:
                folder = out / case
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "session.log.tail.txt").write_text(log[-60000:])
                row["log_chars"] = len(log)
            if row["status"] == "complete":
                model, report = provider.output(slug, job, job)
                folder = out / case
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "model.glb").write_bytes(model)
                mobile = provider.mobile_output(slug, report)
                if mobile is not None:
                    (folder / "mobile.glb").write_bytes(mobile)
                row.update(raw_bytes=len(model), mobile_bytes=len(mobile) if mobile else None,
                           mobile=(report.get("mobile") or {}).get("gate_passed"))
                store_report(folder, report)
        except ProviderError as error:
            row["provider_error"] = error.status
        except ValueError as error:
            row["integrity_error"] = str(error)[:200]
        print(json.dumps({case: row}), flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
