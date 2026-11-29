"""One LIVE TRELLIS.2 image-to-3D run on Hugging Face ZeroGPU, with the user's own account.

Real generation only: the official Space microsoft/TRELLIS.2 (MIT) receives the
committed CC0 sample photo, runs its own preprocessing, image_to_3d and
extract_glb, and the GLB it returns in THIS run is saved and measured. No mock,
fixture or earlier artifact is used; if the Space refuses (quota, queue, access),
the exact refusal is recorded and the run fails.

The Hugging Face token comes from the environment (HF_TOKEN, filled by the
workflow from the repository secret FORGE2026). It is passed to gradio_client
only; it is never printed or written, and any error text is scrubbed of it.
Paid hardware is never requested: the public Space runs on ZeroGPU, which bills
the account's free daily ZeroGPU quota.

Writes test-sonuclari/trellis2-live/: trellis2_REAL.glb, preprocessed.png, report.json
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "test-sonuclari" / "trellis2-live"
SAMPLE = ROOT / "trellis2" / "samples" / "teapot_met_cc0.jpg"
SPACE = "microsoft/TRELLIS.2"
SEED, RESOLUTION = 0, "1024"
DECIMATION_TARGET, TEXTURE_SIZE = 300000, 2048


def glb_summary(data: bytes) -> dict:
    if data[:4] != b"glTF" or struct.unpack_from("<I", data, 8)[0] != len(data):
        raise ValueError("returned file is not a complete GLB")
    length = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + length])
    accessors = gltf.get("accessors", [])
    triangles = vertices = 0
    textured = False
    for mesh in gltf.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            if primitive.get("indices") is not None:
                triangles += accessors[primitive["indices"]]["count"] // 3
            else:
                triangles += accessors[primitive["attributes"]["POSITION"]]["count"] // 3
            vertices += accessors[primitive["attributes"]["POSITION"]]["count"]
            material = gltf.get("materials", [{}])[primitive["material"]] if "material" in primitive else {}
            if "TEXCOORD_0" in primitive.get("attributes", {}) and \
                    "baseColorTexture" in material.get("pbrMetallicRoughness", {}):
                textured = True
    return {"meshes": len(gltf.get("meshes", [])), "primitives": sum(len(m.get("primitives", [])) for m in gltf.get("meshes", [])),
            "triangles": triangles, "vertices": vertices, "materials": len(gltf.get("materials", [])),
            "images": len(gltf.get("images", [])), "uv_textured": textured,
            "extensions_used": gltf.get("extensionsUsed", []), "generator": gltf.get("asset", {}).get("generator")}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("HF_TOKEN", "")
    scrub = (lambda text: text.replace(token, "***")) if token else (lambda text: text)
    report = {"kind": "REAL_TRELLIS2_IMAGE_TO_3D", "space": SPACE, "engine_license": "MIT (microsoft/TRELLIS.2)",
              "uses_mock": False, "token_present": bool(token), "token_source": "secret FORGE2026 -> HF_TOKEN",
              "sample": SAMPLE.relative_to(ROOT).as_posix(), "sample_license": "CC0 1.0 (MET, Wikimedia Commons)",
              "sample_sha256": hashlib.sha256(SAMPLE.read_bytes()).hexdigest(),
              "parameters": {"seed": SEED, "resolution": RESOLUTION, "decimation_target": DECIMATION_TARGET,
                             "texture_size": TEXTURE_SIZE},
              "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "stages_seconds": {}, "glb_produced": False}

    def save():
        (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print("TRELLIS.2 LIVE:", json.dumps(report, ensure_ascii=False), flush=True)

    def stage(name, call):
        start = time.monotonic()
        try:
            return call()
        finally:
            report["stages_seconds"][name] = round(time.monotonic() - start, 1)

    if not token:
        report["error"] = "HF_TOKEN is empty: the FORGE2026 secret is not available to this run"
        save()
        return 1
    try:
        from gradio_client import Client, handle_file

        total = time.monotonic()
        client = stage("connect", lambda: Client(SPACE, hf_token=token, verbose=False))
        try:
            stage("start_session", lambda: client.predict(api_name="/start_session"))
        except Exception as error:  # the Space's session hook is optional
            report["start_session"] = scrub(f"{type(error).__name__}: {error}")[:300]
        pre = stage("preprocess_image", lambda: client.predict(handle_file(str(SAMPLE)), api_name="/preprocess_image"))
        pre_path = pre if isinstance(pre, str) else (pre or {}).get("path")
        if not pre_path or not Path(pre_path).exists():
            raise RuntimeError("preprocess_image returned no image")
        shutil.copyfile(pre_path, OUT / "preprocessed.png")
        stage("image_to_3d", lambda: client.predict(handle_file(pre_path), SEED, RESOLUTION, api_name="/image_to_3d"))
        result = stage("extract_glb", lambda: client.predict(DECIMATION_TARGET, TEXTURE_SIZE, api_name="/extract_glb"))
        paths = [p for p in (result if isinstance(result, (list, tuple)) else [result])
                 if isinstance(p, str) and p.lower().endswith(".glb") and Path(p).exists()]
        if not paths:
            raise RuntimeError("extract_glb returned no GLB file: " + str(result)[:200])
        report["generation_seconds"] = round(time.monotonic() - total, 1)
        report["returned_file"] = Path(paths[0]).name            # Space-side name carries the generation time
        data = Path(paths[0]).read_bytes()
        (OUT / "trellis2_REAL.glb").write_bytes(data)
        report.update(glb_produced=True, glb_bytes=len(data), glb_sha256=hashlib.sha256(data).hexdigest(),
                      glb=glb_summary(data))
    except Exception as error:
        message = scrub(f"{type(error).__name__}: {error}")
        report["error"] = message[:900]
        lowered = message.lower()
        report["refusal"] = ("zerogpu_quota" if "quota" in lowered else "queue" if "queue" in lowered
                             else "access" if any(k in lowered for k in ("401", "403", "unauthorized", "forbidden"))
                             else "other")
        import re
        wait = re.search(r"try again in (\d+):(\d{2}):(\d{2})", lowered)
        if wait:   # ZeroGPU's rolling window: when the same request can be made again
            seconds = int(wait[1]) * 3600 + int(wait[2]) * 60 + int(wait[3])
            report["retry_after_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + seconds))
    finally:
        report["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        save()
    return 0 if report["glb_produced"] else 1


if __name__ == "__main__":
    sys.exit(main())
