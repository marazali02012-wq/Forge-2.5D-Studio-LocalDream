"""F01.10 batch on this server's CPU with the production local provider and delivery step.

Same chain as the editor bridge with FORGE_PROVIDER=local: BiRefNet mask ->
TripoSG (CPU, float32) -> integrity check (LocalTripoSG.output) -> mobile LOD,
orientation, colour and Khronos check (private_api_kaggle.mobile_model). Jobs run
one after another (the provider admits one CPU job at a time). Each case keeps
the raw GLB, the delivered mobile GLB and the report (no private images).

Environment: FORGE_LOCAL_WORK_DIR, FORGE_LOCAL_PYTHON, FORGE_TRIPOSG_SOURCE,
FORGE_TRIPOSG_WEIGHTS, and for colour FORGE_TRIPOSR_SOURCE, FORGE_TRIPOSR_WEIGHTS.
Run it with a Python that has OpenMesh, trimesh and the TripoSR dependencies.
Usage: python local_batch.py STATE.json OUT_DIR case=image.jpg ...
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import time

ROOT = Path(__file__).resolve().parents[2] / "studio/cloud-ai"
sys.path.insert(0, str(ROOT))
# private_api_kaggle imports the HTTP server module, which refuses to load without an access
# token. No server is started here, so a random one-off value satisfies the guard.
os.environ.setdefault("FORGE_API_TOKEN", secrets.token_hex(32))
import local_triposg_provider  # noqa: E402
import private_api_kaggle  # noqa: E402


def main():
    state_path, out = Path(sys.argv[1]), Path(sys.argv[2])
    cases = dict(item.split("=", 1) for item in sys.argv[3:])
    provider = local_triposg_provider.from_environment()
    state = json.loads(state_path.read_text()) if state_path.exists() else {}

    def save():
        state_path.write_text(json.dumps(state, indent=1))

    for case, image in cases.items():
        raw = Path(image).read_bytes()
        job = hashlib.sha256(raw).hexdigest()
        row = state.setdefault(case, {"job": job, "phase": "new"})
        if row["job"] != job:
            raise SystemExit(f"{case}: image changed since the recorded job")
        if row["phase"] in ("ready", "error"):
            continue
        slug, dataset = f"forge-f01-job-{job[:32]}", f"forge-f01-input-{job[:32]}"
        if row["phase"] == "new":
            provider.create_dataset(dataset, raw, Path(image).suffix.lower().lstrip(".").replace("jpeg", "jpg"))
            row.update(phase="submitted", started=time.time())
            save()
            provider.submit(slug, dataset, job, job)
        while (status := provider.status(slug)) in ("queued", "running"):
            time.sleep(30)
        row["status"] = status
        if status != "complete":
            row.update(phase="error", reason=(provider.folder(slug) / "log.txt").read_text()[-600:])
            save()
            continue
        model, report = provider.output(slug, job, job)
        generated = time.time()
        folder = out / case
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "raw.glb").write_bytes(model)
        if report.get("engine_mask_png"):
            (folder / "mask.png").write_bytes(report["engine_mask_png"])   # silhouette checks
        try:
            mobile = private_api_kaggle.mobile_model(model, report)
            (folder / "mobile.glb").write_bytes(mobile)
            row["phase"] = "ready"
        except Exception as exc:   # the raw model stays for root-cause work; nothing is delivered
            report["mobile_error"] = f"{type(exc).__name__}: {exc}"[:400]
            row["phase"] = "error"
        report.pop("engine_mask_png", None)
        report.pop("engine_source_png", None)
        report["batch_seconds"] = {"generation": round(generated - row["started"]),
                                   "delivery": round(time.time() - generated)}
        (folder / "report.json").write_text(json.dumps(report, indent=1))
        row["seconds"] = report["batch_seconds"]
        save()
        print(json.dumps({case: row["phase"], "seconds": row["seconds"]}), flush=True)


if __name__ == "__main__":
    main()
