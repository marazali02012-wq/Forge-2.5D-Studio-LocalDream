"""F01 gate for a textured TRELLIS.2 mobile candidate (trellis2_mobile.py).

Same quality limits as the TripoSG mobile gate, measured more strictly where
the geometry allows it, plus the checks a textured model needs:

- Khronos glTF-Validator: 0 errors, 0 warnings.
- <= 60,000 triangles, <= 30,000 vertices, <= 8,000,000 bytes.
- Every normal finite and unit length; every UV finite and inside [0, 1].
- Surface deviation from the repaired source (zero-area triangles removed):
  p99 < 0.1 % and max < 0.5 % of the bounding-box diagonal, area change < 1 %.
  Sampled on the SURFACE in both directions (not only at vertices), because the
  simplifier keeps source vertex positions and errors sit inside faces.
- Every welded part of the source survives (no part dropped).
- Topology no worse than the engine output: boundary and non-manifold edge
  counts after welding may not exceed the source's.
- Texture: colours sampled on the source surface are compared with the
  candidate's colours at the same places; reported, and the median error must
  stay below 8/255 (about the WebP q95 re-encode noise floor) as a sanity
  check. The 5-view textured comparison is the visual acceptance.

Self-intersections are reported for source and candidate: TRELLIS.2's own
output already has them, and removing them is geometry repair (F04).

Usage: python trellis2_mobile_gate.py SOURCE.glb CANDIDATE.glb REPORT.json
Exit status 0 only when every gate passes.
"""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import trimesh
import vtk

from openmvs_mobile_lod import poly
from trellis2_mobile import bilinear, closest_points, drop_degenerate, load_source, unit_rows

HERE = Path(__file__).resolve().parent


def welded(positions, faces):
    keys, inverse = np.unique(positions, axis=0, return_inverse=True)
    return keys, inverse.reshape(-1)[faces]


def edge_counts(faces):
    edges = np.sort(np.r_[faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]], axis=1)
    unique, counts = np.unique(edges, axis=0, return_counts=True)
    return unique, counts


def parts(vertices, faces):
    unique, _ = edge_counts(faces)
    graph = coo_matrix((np.ones(len(unique)), (unique[:, 0], unique[:, 1])), shape=(len(vertices), len(vertices)))
    _, labels = connected_components(graph, directed=False)
    return len(np.unique(labels[np.unique(faces)]))


def surface_samples(vertices, faces, count, seed):
    mesh = trimesh.Trimesh(vertices, faces, process=False)
    points, face_index = trimesh.sample.sample_surface(mesh, count, seed=seed)
    return points, face_index


def directed_distance(points, vertices, faces):
    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(poly(trimesh.Trimesh(vertices, faces, process=False)))
    locator.BuildLocator()
    nearest, cell, sub, squared = [0.0, 0.0, 0.0], vtk.reference(0), vtk.reference(0), vtk.reference(0.0)
    out = np.empty(len(points))
    for i, point in enumerate(points):
        locator.FindClosestPoint(point, nearest, cell, sub, squared)
        out[i] = float(squared) ** 0.5
    return out


def self_intersections(vertices, faces):
    from meshlib import mrmeshnumpy, mrmeshpy

    mesh = mrmeshnumpy.meshFromFacesVerts(faces.astype(np.int32), vertices.astype(np.float32))
    return len(mrmeshpy.findSelfCollidingTriangles(mrmeshpy.MeshPart(mesh)))


def colours(images, uv):
    return [bilinear(image["pixels"], uv) for image in images]


def texture_error(src, cand, samples=100_000, k=16):
    """Colour at source surface points vs candidate colour at the closest same-facing candidate point."""
    s_pos, s_uv, s_faces, s_images = src
    c_pos, c_uv, c_faces, c_images = cand
    points, face_index = surface_samples(s_pos, s_faces, samples, seed=11)
    f = s_faces[face_index]
    _, bary = closest_points(points[:, None, :], s_pos[f[:, 0]][:, None], s_pos[f[:, 1]][:, None], s_pos[f[:, 2]][:, None])
    bary = bary[:, 0]
    src_uv = (bary[:, :, None] * s_uv[f]).sum(1)
    src_normal = unit_rows(np.cross(s_pos[f[:, 1]] - s_pos[f[:, 0]], s_pos[f[:, 2]] - s_pos[f[:, 0]]))
    a, b, c = (c_pos[c_faces[:, j]] for j in range(3))
    normals = unit_rows(np.cross(b - a, c - a))
    from scipy.spatial import cKDTree

    tree = cKDTree((a + b + c) / 3)
    _, cand_idx = tree.query(points, k=k)
    q, bc = closest_points(points[:, None, :], a[cand_idx], b[cand_idx], c[cand_idx])
    d2 = ((q - points[:, None, :]) ** 2).sum(-1)
    agree = (normals[cand_idx] * src_normal[:, None, :]).sum(-1) > 0
    pick = np.where(agree, d2, d2 + 1e6).argmin(1)
    rows = np.arange(len(points))
    cf = c_faces[cand_idx[rows, pick]]
    cand_uv = (bc[rows, pick][:, :, None] * c_uv[cf]).sum(1)
    out = []
    for s_img, c_img in zip(s_images, c_images):
        channels = min(3, s_img["pixels"].shape[2])
        s_col = bilinear(s_img["pixels"], src_uv)[:, :channels]
        c_col = bilinear(c_img["pixels"], cand_uv)[:, :channels]
        err = np.linalg.norm(s_col - c_col, axis=1) / np.sqrt(channels)
        out.append({"mode": s_img["mode"], "median": float(np.median(err)), "p95": float(np.quantile(err, .95)),
                    "mean": float(err.mean())})
    return out


def main():
    source_path, candidate_path, report_path = map(Path, sys.argv[1:4])
    run = subprocess.run(["node", str(HERE / "khronos_check.mjs"), str(candidate_path)], capture_output=True, text=True)
    khronos = json.loads(run.stdout.strip().splitlines()[-1])
    _, s_pos, _, s_uv, s_faces_raw, s_images = load_source(source_path)
    _, c_pos, c_nrm, c_uv, c_faces, c_images = load_source(candidate_path)
    scale = float(np.linalg.norm(s_pos.max(0) - s_pos.min(0)))
    s_faces, dropped = drop_degenerate(s_pos, s_faces_raw, 1e-12 * scale * scale)
    sw_pos, sw_faces = welded(s_pos, s_faces)
    sw_faces, _ = drop_degenerate(sw_pos, sw_faces, 1e-12 * scale * scale)
    cw_pos, cw_faces = welded(c_pos, c_faces)
    s_edges = edge_counts(sw_faces)[1]
    c_edges = edge_counts(cw_faces)[1]
    lengths = np.linalg.norm(c_nrm, axis=1)
    sp, _ = surface_samples(sw_pos, sw_faces, 50_000, seed=5)
    cp, _ = surface_samples(cw_pos, cw_faces, 50_000, seed=6)
    deviation = np.r_[directed_distance(sp, cw_pos, cw_faces), directed_distance(cp, sw_pos, sw_faces)] / scale * 100
    s_area = trimesh.Trimesh(sw_pos, sw_faces, process=False).area
    c_area = trimesh.Trimesh(cw_pos, cw_faces, process=False).area
    report = {
        "khronos": khronos,
        "triangles": int(len(c_faces)), "vertices": int(len(c_pos)), "bytes": candidate_path.stat().st_size,
        "normals_unit": bool(np.isfinite(lengths).all() and np.abs(lengths - 1).max() < 1e-3),
        "uv_in_unit_square": bool(np.isfinite(c_uv).all() and c_uv.min() >= 0 and c_uv.max() <= 1),
        "p99_surface_pct": float(np.quantile(deviation, .99)), "max_surface_pct": float(deviation.max()),
        "area_change_pct": float(abs(c_area / s_area - 1) * 100),
        "parts": {"source": parts(sw_pos, sw_faces), "candidate": parts(cw_pos, cw_faces)},
        "boundary_edges": {"source": int((s_edges == 1).sum()), "candidate": int((c_edges == 1).sum())},
        "nonmanifold_edges": {"source": int((s_edges > 2).sum()), "candidate": int((c_edges > 2).sum())},
        "self_intersection_pairs": {"source": self_intersections(sw_pos, sw_faces),
                                    "candidate": self_intersections(cw_pos, cw_faces)},
        "texture_error_0_255": texture_error((s_pos, s_uv, s_faces, s_images), (c_pos, c_uv, c_faces, c_images)),
        "source_zero_area_triangles_removed": dropped,
    }
    gates = {
        "khronos_clean": khronos["errors"] == 0 and khronos["warnings"] == 0,
        "mobile_budget": report["triangles"] <= 60000 and report["vertices"] <= 30000 and report["bytes"] <= 8_000_000,
        "normals_unit": report["normals_unit"],
        "uv_valid": report["uv_in_unit_square"],
        "surface": report["p99_surface_pct"] < 0.1 and report["max_surface_pct"] < 0.5 and report["area_change_pct"] < 1,
        "parts_kept": report["parts"]["candidate"] == report["parts"]["source"],
        "topology_not_worse": report["boundary_edges"]["candidate"] <= report["boundary_edges"]["source"]
        and report["nonmanifold_edges"]["candidate"] <= report["nonmanifold_edges"]["source"],
        "texture_median_below_8": all(t["median"] < 8 for t in report["texture_error_0_255"]),
    }
    report["gates"] = gates
    report["accepted"] = all(gates.values())
    report_path.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))
    if not report["accepted"]:
        raise SystemExit("REJECTED: " + ", ".join(k for k, v in gates.items() if not v))


if __name__ == "__main__":
    main()
