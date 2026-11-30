"""Compare permissive, CPU-only F01 LOD candidates on uncolored TripoSG GLBs."""
import argparse
import io
import json
from pathlib import Path
import time

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import trimesh
import vtk

from openmvs_mobile_lod import distances, poly, topo
from vtk.util.numpy_support import vtk_to_numpy


def parts(mesh):
    """Group faces by shared vertices and retain all referenced geometry."""
    edges = mesh.edges_unique
    graph = coo_matrix(
        (np.ones(len(edges), dtype=bool), (edges[:, 0], edges[:, 1])),
        shape=(len(mesh.vertices), len(mesh.vertices)),
    ).tocsr()
    _, labels = connected_components(graph, directed=False)
    groups = labels[mesh.faces[:, 0]]
    order = np.argsort(groups, kind="stable")
    for indices in np.split(order, np.flatnonzero(np.diff(groups[order])) + 1):
        used, inverse = np.unique(mesh.faces[indices], return_inverse=True)
        yield trimesh.Trimesh(mesh.vertices[used], inverse.reshape(-1, 3), process=False)


def closed_surface(mesh):
    if (mesh.is_empty or not np.isfinite(mesh.vertices).all()
            or not mesh.is_watertight or not mesh.is_winding_consistent
            or np.any(mesh.area_faces <= 1e-12)):
        return False
    # Edge incidence alone accepts two shells that touch at a pinched vertex.
    # Follow the incident face ring at each vertex and require a single ring.
    faces = np.asarray(mesh.faces)
    corner = np.arange(faces.size).reshape(-1, 3)
    start, end = corner.ravel(), np.roll(corner, -1, axis=1).ravel()
    forward = faces.ravel() < np.roll(faces, -1, axis=1).ravel()
    lo, hi = np.where(forward, start, end), np.where(forward, end, start)
    pair = np.argsort(mesh.edges_unique_inverse, kind="stable").reshape(-1, 2)
    links = np.vstack((lo[pair], hi[pair]))
    graph = coo_matrix(
        (np.ones(len(links), dtype=bool), links.T), shape=(faces.size, faces.size),
    ).tocsr()
    rings = connected_components(graph, directed=False, return_labels=False)
    return rings == len(np.unique(faces))


def weld_exact_duplicates(part):
    if np.all(part.area_faces > 1e-12):
        return part
    vertices, inverse = np.unique(part.vertices, axis=0, return_inverse=True)
    welded = trimesh.Trimesh(vertices, inverse[part.faces], process=False)
    welded.update_faces(welded.unique_faces() & (welded.area_faces > 1e-12))
    welded.remove_unreferenced_vertices()
    return welded


def simplify(part, target, method):
    if len(part.faces) <= target:
        return part
    if method == "meshoptimizer":
        from meshoptimizer import simplify as simplify_indices

        indices = np.ascontiguousarray(part.faces.ravel(), dtype=np.uint32)
        positions = np.ascontiguousarray(part.vertices, dtype=np.float32)
        output = np.empty_like(indices)
        count = simplify_indices(output, indices, positions, target_index_count=target * 3,
                                 target_error=.005)
        if count == 0:
            raise ValueError("Decimation removed a component")
        used, inverse = np.unique(output[:count], return_inverse=True)
        return trimesh.Trimesh(positions[used], inverse.reshape(-1, 3), process=False)
    if method == "preserve":
        decimator = vtk.vtkDecimatePro()
        decimator.PreserveTopologyOn()
        decimator.SplittingOff()
        decimator.BoundaryVertexDeletionOff()
    else:
        decimator = vtk.vtkQuadricDecimation()
        decimator.VolumePreservationOn()
    decimator.SetInputData(poly(part))
    decimator.SetTargetReduction(1 - target / len(part.faces))
    decimator.Update()
    result = decimator.GetOutput()
    if not result.GetNumberOfPolys():
        raise ValueError("Decimation removed a component")
    return trimesh.Trimesh(
        vtk_to_numpy(result.GetPoints().GetData()).copy(),
        vtk_to_numpy(result.GetPolys().GetConnectivityArray()).reshape(-1, 3).copy(),
        process=False,
    )


def intersections_without_shared_vertices(mesh):
    """Count crossing triangle pairs with disjoint vertex indices."""
    data = poly(mesh)
    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(data)
    locator.BuildLocator()
    triangles = mesh.triangles
    lower, upper = triangles.min(axis=1), triangles.max(axis=1)
    bounds = np.stack([lower, upper], axis=2).reshape(-1, 6)
    faces = mesh.faces
    ids = vtk.vtkIdList()
    count = 0
    for index, box in enumerate(bounds):
        locator.FindCellsWithinBounds(box, ids)
        adjacent = np.fromiter((ids.GetId(i) for i in range(ids.GetNumberOfIds())), dtype=np.int64)
        adjacent = adjacent[adjacent > index]
        if not len(adjacent):
            continue
        overlap = np.all((lower[adjacent] <= upper[index]) & (upper[adjacent] >= lower[index]), axis=1)
        adjacent = adjacent[overlap]
        shared = (faces[adjacent, :, None] == faces[index]).any(axis=(1, 2))
        for other in adjacent[~shared]:
            count += int(vtk.vtkTriangle.TrianglesIntersect(*triangles[index], *triangles[other]))
    return count


def compare(source, output, method, budget):
    started = time.monotonic()
    if source.is_empty or source.visual.defined or not np.isfinite(source.vertices).all():
        raise ValueError("Expected a finite, uncolored triangle mesh")
    scale = np.linalg.norm(source.extents)
    if not scale or source.area <= 0:
        raise ValueError("Empty source surface")
    pieces = list(parts(source))
    counts = np.asarray([len(part.faces) for part in pieces])
    minimum = np.minimum(counts, 48)
    if minimum.sum() > budget:
        raise ValueError("Component minimums exceed the triangle budget")
    remaining = counts - minimum
    if counts.sum() > budget:
        targets = minimum + remaining * (budget - minimum.sum()) // remaining.sum()
    else:
        targets = counts

    models = []
    for index, (part, target) in enumerate(zip(pieces, targets), start=1):
        welded = weld_exact_duplicates(part)
        model = simplify(welded, int(target), method)
        if (not closed_surface(model) or model.euler_number != part.euler_number
                or len(model.split(only_watertight=False, repair=False)) != 1):
            topology = topo(model)
            detail = {
                "component": index,
                "source_triangles": len(part.faces),
                "source_euler": int(part.euler_number),
                "source_degenerate_faces": int(np.count_nonzero(part.area_faces <= 1e-12)),
                "triangles": len(model.faces),
                "degenerate_faces": int(np.count_nonzero(model.area_faces <= 1e-12)),
                "topology": topology,
            }
            raise ValueError(f"Rejected component: {json.dumps(detail)}")
        models.append(model)
    data = trimesh.util.concatenate(models).export(file_type="glb", include_normals=True)
    result = trimesh.load(io.BytesIO(data), file_type="glb", force="mesh", process=False)
    if not closed_surface(result):
        raise ValueError("GLB round-trip changed closed-surface topology")
    delta = np.r_[distances(source, result), distances(result, source)] * (100 / scale)
    topology = topo(result)
    area_change = float(abs(result.area / source.area - 1) * 100)
    in_budget = len(result.faces) <= 60000 and len(result.vertices) <= 30000 and len(data) <= 8_000_000
    intersections = intersections_without_shared_vertices(result) if in_budget else None
    report = {
        "method": method,
        "source_triangles": len(source.faces),
        "source_components": len(pieces),
        "target_triangles": budget,
        "triangles": len(result.faces),
        "vertices": len(result.vertices),
        "bytes": len(data),
        "topology": topology,
        "p99_surface_pct": float(np.quantile(delta, .99)),
        "max_sample_surface_pct": float(delta.max()),
        "area_change_pct": area_change,
        "intersecting_pairs_without_shared_vertices": intersections,
        "elapsed_seconds": round(time.monotonic() - started, 2),
    }
    report["candidate_gate_passed"] = (
        in_budget and intersections == 0 and topology["components"] == len(pieces)
        and report["p99_surface_pct"] < .1 and report["max_sample_surface_pct"] < .5
        and area_change < 1
    )
    output.mkdir(mode=0o700, exist_ok=False)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    if report["candidate_gate_passed"]:
        (output / "candidate.glb").write_bytes(data)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--method", choices=("preserve", "quadric", "meshoptimizer"), default="preserve")
    parser.add_argument("--budget", type=int, default=58500)
    args = parser.parse_args()
    if not 48 <= args.budget <= 59000:
        parser.error("--budget must be between 48 and 59000")
    source = trimesh.load(args.source, force="mesh", process=False)
    try:
        report = compare(source, args.output, args.method, args.budget)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(report))
    if not report["candidate_gate_passed"]:
        raise SystemExit("Candidate failed the geometry checks")


if __name__ == "__main__":
    main()
