"""Server-path delivery for raw TripoSG models fetched from Kaggle sessions (F01.10).

Runs the production delivery step (private_api_kaggle.mobile_model: OpenMesh LOD and gate,
orientation, TripoSR colour, Khronos) on a session's verified raw model, the way the editor
bridge does when the session itself delivered no mobile model. The colour source is the
original upload with the session's engine mask as alpha (what the session would use).

Each CASE_DIR holds model.glb, report.json and mask.png (kaggle_fetch_outputs.py); IMAGE is
the original upload. Writes CASE_DIR/mobile.server.glb when the gate passes and always
CASE_DIR/server_delivery.json (result, seconds, colour decision).
Env: FORGE_TRIPOSR_SOURCE / FORGE_TRIPOSR_WEIGHTS (colour), OpenMesh/trimesh/TripoSR deps.
Usage: python server_delivery.py CASE_DIR=IMAGE ...
"""
import io
import json
import os
from pathlib import Path
import secrets
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
# private_api_kaggle imports the HTTP server module, which refuses to load without an access
# token. No server is started here, so a random one-off value satisfies the guard.
os.environ.setdefault("FORGE_API_TOKEN", secrets.token_hex(32))
import private_api_kaggle  # noqa: E402
from PIL import Image  # noqa: E402


def deliver(folder, image):
    raw = (folder / "model.glb").read_bytes()
    report = json.loads((folder / "report.json").read_text())
    mask = (folder / "mask.png").read_bytes()
    report["engine_mask_png"] = mask
    source = Image.open(image).convert("RGB")
    rgba = source.copy()
    rgba.putalpha(Image.open(io.BytesIO(mask)).convert("L").resize(source.size))
    buffer = io.BytesIO()
    rgba.save(buffer, format="PNG")
    report["engine_source_png"] = buffer.getvalue()
    started = time.time()
    try:
        (folder / "mobile.server.glb").write_bytes(private_api_kaggle.mobile_model(raw, report))
        result = "delivered"
    except Exception as exc:  # reported, nothing is substituted
        result = f"{type(exc).__name__}: {exc}"[:300]
    out = {"case": folder.name, "result": result, "seconds": round(time.time() - started),
           "mobile_color": report.get("mobile_color")}
    (folder / "server_delivery.json").write_text(json.dumps(out, indent=1))
    return out


def main():
    for item in sys.argv[1:]:
        folder, image = item.split("=", 1)
        print(json.dumps(deliver(Path(folder), Path(image))), flush=True)


if __name__ == "__main__":
    main()
