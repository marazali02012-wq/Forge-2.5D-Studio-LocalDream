"""F01.10 measurements for one batch result folder per case (local_batch.py or kaggle_cpu_batch.py).

Raw model: faces, vertices, connected parts, closed surface, positive volume.
Delivered mobile model: Khronos validator, size, triangles/vertices, vertex colours,
and the silhouette agreement of each horizontal side with the engine mask
(forge_orient.side_scores: aspect kept, camera pitch 0-40 degrees), so a model
whose photographed side is not the front, or whose outline does not follow the
photo, shows up as a number before anyone looks at the pictures.
Timing comes from the generation report and the batch driver.

Usage: python f01_10_eval.py OUT.json CASE_DIR ...   (needs trimesh, NumPy, Pillow; Node + gltf-validator)
"""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "studio/cloud-ai"))
import forge_orient  # noqa: E402


def khronos(path):
    run = subprocess.run(["node", str(HERE / "khronos_check.mjs"), str(path)], capture_output=True, text=True)
    return json.loads(run.stdout.strip().splitlines()[-1])


def raw_stats(path):
    import trimesh

    mesh = trimesh.load(path, force="mesh", process=False)
    merged = trimesh.Trimesh(mesh.vertices, mesh.faces, process=True)   # welded, for topology only
    return {"faces": int(len(mesh.faces)), "vertices": int(len(mesh.vertices)),
            "parts": int(len(merged.split(only_watertight=False))), "closed": bool(merged.is_watertight),
            "volume_positive": bool(merged.volume > 0), "bytes": path.stat().st_size}


def evaluate(folder):
    report = json.loads((folder / "report.json").read_text())
    raw = folder / ("raw.glb" if (folder / "raw.glb").exists() else "model.glb")
    row = {"case": folder.name, "raw": raw_stats(raw), "report": {
        key: report.get(key) for key in ("engine", "model_revision", "device", "steps", "seed", "inference_seconds",
                                         "denoise_seconds", "batch_seconds", "mobile_error")}}
    mobile = folder / "mobile.glb"
    if not mobile.exists():
        row["mobile"] = None
        return row
    data = mobile.read_bytes()
    gltf, _ = forge_orient._split(data)
    attributes = forge_orient._primitive(gltf)["attributes"]
    vertices = forge_orient.read_attribute(data, "POSITION").astype(float)
    faces = forge_orient.read_indices(data)
    row["mobile"] = {"bytes": len(data), "triangles": int(len(faces)), "vertices": int(len(vertices)),
                     "vertex_colours": "COLOR_0" in attributes, "khronos": khronos(mobile)}
    for key in ("mobile_color", "mobile_orientation"):
        if key in report:
            row["mobile"][key] = report[key]
    if isinstance(report.get("mobile"), dict):          # Kaggle in-session mobile step
        session = report["mobile"]
        row["mobile"]["session"] = {k: session.get(k) for k in ("gate_passed", "orientation", "color", "error")}
    if (folder / "mask.png").exists():
        mask = forge_orient.mask_of(folder / "mask.png")
        scores, pitches = forge_orient.side_scores(vertices, faces, mask, with_pitch=True)
        row["mobile"]["silhouette"] = {"scores": scores, "pitch": pitches, "front": scores["front"],
                                       "front_is_best": scores["front"] >= max(scores.values()) - 1e-9}
    return row


def main():
    out = Path(sys.argv[1])
    rows = [evaluate(Path(folder)) for folder in sys.argv[2:]]
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    for row in rows:
        m = row["mobile"] or {}
        print(row["case"], row["raw"]["faces"], row["raw"]["parts"], row["raw"]["closed"],
              m.get("triangles"), (m.get("khronos") or {}).get("errors"), m.get("vertex_colours"),
              (m.get("silhouette") or {}).get("front"))


if __name__ == "__main__":
    main()
