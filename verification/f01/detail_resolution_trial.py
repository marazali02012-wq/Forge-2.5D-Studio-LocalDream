"""F01 isolated detail trial: compare real TripoSR meshes, never replace production."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
import trimesh

SIZE = 256
SPAN = 224
CENTER = (SIZE - 1) / 2


def normalized_points(points):
    points = np.asarray(points, dtype=float)
    lo, hi = points.min(0), points.max(0)
    extent = max(hi - lo)
    if not np.isfinite(points).all() or extent <= 0:
        raise ValueError("invalid silhouette extent")
    return (points - (lo + hi) / 2) * (SPAN / extent) + CENTER


def source_mask(alpha):
    mask = np.asarray(alpha.convert("L")) >= 128
    ys, xs = np.nonzero(mask)
    if not len(xs) or min(np.ptp(xs), np.ptp(ys)) < 2:
        raise ValueError("source mask empty or too small")
    crop = Image.fromarray(mask[ys.min():ys.max()+1, xs.min():xs.max()+1])
    crop.thumbnail((SPAN, SPAN), Image.Resampling.NEAREST)
    # thumbnail never enlarges; normalize small images as well.
    scale = SPAN / max(crop.size)
    crop = crop.resize(tuple(max(1, round(x * scale)) for x in crop.size), Image.Resampling.NEAREST)
    out = Image.new("1", (SIZE, SIZE))
    out.paste(crop, ((SIZE-crop.width)//2, (SIZE-crop.height)//2))
    return np.asarray(out, dtype=bool)


def project(mesh, angle=0):
    v = np.asarray(mesh.vertices)[:, [1, 2, 0]]
    a = np.deg2rad(angle)
    xy = np.column_stack((v[:, 0]*np.cos(a)-v[:, 2]*np.sin(a), -v[:, 1]))
    p = normalized_points(xy)
    canvas = Image.new("1", (SIZE, SIZE))
    draw = ImageDraw.Draw(canvas)
    for face in np.asarray(mesh.faces):
        draw.polygon([tuple(p[j]) for j in face], fill=1)
    return np.asarray(canvas, dtype=bool)


def scores(target, observed):
    if not target.any() or not observed.any():
        raise ValueError("empty silhouette")
    intersection = np.count_nonzero(target & observed)
    thin = target & (distance_transform_edt(target) <= 3)
    return {
        "iou": intersection / np.count_nonzero(target | observed),
        "recall": intersection / np.count_nonzero(target),
        "thin_recall": np.count_nonzero(thin & observed) / np.count_nonzero(thin),
        "precision": intersection / np.count_nonzero(observed),
    }


def quality(mesh, path, target):
    return dict(scores(target, project(mesh)), triangles=len(mesh.faces),
                vertices=len(mesh.vertices), bytes=path.stat().st_size,
                closed=bool(mesh.is_watertight), winding=bool(mesh.is_winding_consistent),
                volume=float(mesh.volume), degenerate=int(np.count_nonzero(mesh.area_faces <= 1e-12)),
                components=len(mesh.split(only_watertight=False)),
                extents=mesh.extents.tolist())


def safe(row):
    return (row["closed"] and row["winding"] and row["volume"] > 0
            and row["degenerate"] == 0 and 100 < row["triangles"] <= 60000
            and 100 < row["vertices"] <= 30000 and row["bytes"] <= 8000000)


def compare(base, candidate):
    # Conservative experimental shortlist, not a visual acceptance decision.
    reasons = []
    if not safe(candidate):
        reasons.append("topology_or_mobile_budget")
    if candidate["components"] != base["components"]:
        reasons.append("component_count_changed")
    if candidate["iou"] < base["iou"] + .01:
        reasons.append("no_material_front_iou_gain")
    if candidate["thin_recall"] < base["thin_recall"]:
        reasons.append("thin_detail_regression")
    if candidate["precision"] < base["precision"] - .01:
        reasons.append("added_foreground")
    # Reject near-flat or excessive changes in the inferred depth. No rear
    # ground truth is available, so this is only a relative guard.
    ratio = candidate["extents"][0] / max(base["extents"][0], 1e-9)
    if not .85 <= ratio <= 1.15:
        reasons.append("depth_changed_over_15_percent")
    return reasons


def selftest():
    # Synthetic tests exercise scoring/selection only, never AI quality.
    a = np.zeros((SIZE, SIZE), bool); a[60:195, 100:150] = True; a[110:114, 150:200] = True
    b = a.copy(); b[110:114, 150:200] = False
    exact, missing = scores(a, a), scores(a, b)
    assert all(v == 1 for v in exact.values())
    assert missing["iou"] < 1 and missing["thin_recall"] < 1
    base = dict(missing, triangles=2000, vertices=1000, bytes=40000, closed=True,
                winding=True, volume=1, degenerate=0, components=1, extents=[1, 1, 1])
    good = dict(base, **exact)
    assert not compare(base, good)
    assert "topology_or_mobile_budget" in compare(base, dict(good, vertices=30001))
    assert "component_count_changed" in compare(base, dict(good, components=2))
    assert "thin_detail_regression" in compare(base, dict(good, thin_recall=0))
    assert "depth_changed_over_15_percent" in compare(base, dict(good, extents=[.7,1,1]))
    assert "no_material_front_iou_gain" in compare(base, base)
    box = trimesh.creation.box(extents=[.5, 1, 2])
    assert project(box).any() and project(box, 90).any()
    mask = source_mask(Image.fromarray(np.uint8(a)*255))
    assert mask.any() and mask.shape == a.shape
    print("10 synthetic metric/guard checks passed; not model inference")


def overlay(target, observed, dest):
    rgb = np.zeros((SIZE, SIZE, 3), np.uint8)
    rgb[target & observed] = (70, 210, 130)
    rgb[target & ~observed] = (240, 170, 45)
    rgb[~target & observed] = (215, 65, 80)
    Image.fromarray(rgb).save(dest)


def trial(inputs, output):
    from hard10_cpu_qa import render
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
    from cpu_probe import generate, mask_session
    from tsr.utils import remove_background
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in ("archer", "mage", "swordsman", "monster"):
        src = inputs / (name + ".png")
        with Image.open(src) as image:
            raw = image.convert("RGBA")
        raw.thumbnail((768, 768))
        if raw.getchannel("A").getextrema() == (255, 255):
            raw = remove_background(raw, mask_session())
        target = source_mask(raw.getchannel("A"))
        rows = {}
        for res in (128, 192):
            dest = output / name / str(res)
            dest.mkdir(parents=True, exist_ok=True)
            report = generate(dest, src, res, False)
            assert report["real_generation"] and report["input_sha256"] == hashlib.sha256(src.read_bytes()).hexdigest()
            path = dest / "generated.glb"
            mesh = trimesh.load(path, force="mesh", process=False)
            row = quality(mesh, path, target)
            row.update(seconds=report["seconds"], inference_seconds=report["inference_seconds"],
                       source_sha256=report["input_sha256"], model_reused=report["model_reused"])
            render(mesh, src, dest / "views.png")
            overlay(target, project(mesh), dest / "front-overlap.png")
            rows[str(res)] = row
        reasons = compare(rows["128"], rows["192"])
        results[name] = {"candidates": rows, "shortlisted_resolution": 128 if reasons else 192,
                         "rejection_reasons": reasons, "visual_accepted": False,
                         "note": "front silhouette proxy only; source mask may be imperfect"}
        (output / "comparison.json").write_text(json.dumps(results, indent=2))
        print(name, json.dumps(results[name]), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    selftest()
    if not args.self_test:
        if args.inputs is None or args.output is None:
            parser.error("--inputs and --output required")
        trial(args.inputs, args.output)
