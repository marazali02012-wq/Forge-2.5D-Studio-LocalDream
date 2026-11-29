"""F01 topology-preserving mobile LOD for TripoSG meshes, permissive libraries only.

Why: the research path (triposg_mobile_repair_qa.py) needs MeshLib (non-commercial
licence) and PyMeshFix (AGPL-3.0). The permissive candidates compared on the real
HARD10 chair and market (triposg_permissive_lod.py) all failed: VTK and
meshoptimizer collapses created non-manifold edges and split the dominant part.

Measured on the raw meshes: every part is closed and manifold (0 boundary,
0 non-manifold edges); the only defects are marching-cubes zero-area faces
(58 in the chair's dominant part, 54 in the market's). So the bad edges are
created by the reduction, not present in the raw geometry.

This candidate uses OpenMesh (BSD-3-Clause). Each connected part is handled on
its own, in three separately measured steps:
1. repair: only zero-area faces. A needle (two coincident corners) loses its
   zero-length edge by an edge collapse; a cap (one corner on the opposite
   edge) gets that edge flipped, which leaves the surface exactly where it was.
   Both happen only where OpenMesh's link-condition / flip checks allow them.
   Last resort, for faces neither can fix (tiny specks): move one corner
   1e-6 of the model diagonal along its normal; connectivity is unchanged.
2. decimate: OpenMesh quadric decimater, normal-flip guard and a Hausdorff
   bound. Collapses must pass the same link-condition check, so a closed
   manifold part stays closed, manifold, in one piece, with its Euler number.
3. repair again: decimation can leave a zero-area face.
Nothing is welded across parts and no part is deleted.

The gate is the F01 mobile acceptance: <= 60,000 triangles, <= 30,000 vertices,
<= 8 MB, 0 boundary / non-manifold edges, 0 zero-area faces, no pinched
vertex, every part kept with its Euler number, max sampled two-way surface
deviation < 0.5 % (vertex and surface samples), p99 < 0.1 %, area change < 1 %,
no crossing triangle pairs, Khronos 0 errors / 0 warnings. candidate.glb is
written only when everything passes.

--profile high (user decision 2026-11-30, F01.10 typewriter): a separate high-detail delivery for
many-part, high-genus models whose real tunnels cannot be kept crossing-free within the mobile
limits. Only the triangle/vertex limits differ; every quality gate is the same, and the mobile
limits are untouched.

Usage: python triposg_openmesh_lod.py RAW.glb OUT_DIR [--profile mobile|high] [--budget N]
"""
import argparse
import io
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import openmesh as om
import trimesh

from openmvs_mobile_lod import distances, topo
from triposg_permissive_lod import closed_surface, intersections_without_shared_vertices, parts

HERE = Path(__file__).resolve().parent
ZERO_AREA = 1e-12


def log(message):
    print(f"[lod {time.strftime('%H:%M:%S')}] {message}", file=sys.stderr, flush=True)


def to_openmesh(part):
    return om.TriMesh(np.asarray(part.vertices, dtype=np.float64), np.asarray(part.faces, dtype=np.int32))


def to_trimesh(mesh):
    mesh.garbage_collection()
    return trimesh.Trimesh(np.array(mesh.points()), np.array(mesh.face_vertex_indices()), process=False)


def areas(points, faces):
    return 0.5 * np.linalg.norm(np.cross(points[faces[:, 1]] - points[faces[:, 0]],
                                         points[faces[:, 2]] - points[faces[:, 0]]), axis=1)


def zero_area_faces(mesh):
    mesh.garbage_collection()
    faces = np.array(mesh.face_vertex_indices())
    return np.nonzero(areas(np.array(mesh.points()), faces) <= ZERO_AREA)[0] if len(faces) else np.zeros(0, int)


def halfedge_length(mesh, he):
    a = mesh.point(mesh.from_vertex_handle(he))
    b = mesh.point(mesh.to_vertex_handle(he))
    return float(np.linalg.norm(b - a))


def repair_zero_area(mesh, scale, step=1e-6, collapse=True, flip=True):
    """Remove zero-area faces without changing connectivity class; returns counts."""
    counts = {"before": int(len(zero_area_faces(mesh))), "collapsed": 0, "flipped": 0, "nudged": 0}
    for _ in range(12):
        bad = zero_area_faces(mesh)
        if not len(bad):
            break
        progress = False
        for index in bad:
            fh = mesh.face_handle(int(index))
            if mesh.is_deleted(fh):
                continue
            hes = list(mesh.fh(fh))
            lengths = [halfedge_length(mesh, he) for he in hes]
            shortest = hes[int(np.argmin(lengths))]
            if min(lengths) <= 1e-9 * scale and collapse:
                for he in (shortest, mesh.opposite_halfedge_handle(shortest)):
                    if mesh.is_collapse_ok(he):
                        mesh.collapse(he)
                        counts["collapsed"] += 1
                        progress = True
                        break
                else:
                    continue
                continue
            edge = mesh.edge_handle(hes[int(np.argmax(lengths))])
            if flip and mesh.is_flip_ok(edge):
                mesh.flip(edge)
                counts["flipped"] += 1
                progress = True
        if not progress:
            break
    remaining = zero_area_faces(mesh)
    if len(remaining):
        # Tiny specks where neither operation is legal: lift one corner off the
        # degenerate line by 1e-6 of the diagonal; faces and vertices unchanged.
        mesh.request_face_normals()
        mesh.request_vertex_normals()
        for _ in range(4):
            remaining = zero_area_faces(mesh)
            if not len(remaining):
                break
            mesh.update_normals()
            for index in remaining:
                fh = mesh.face_handle(int(index))
                vhs = list(mesh.fv(fh))
                pts = [np.array(mesh.point(vh)) for vh in vhs]
                opposite = [np.linalg.norm(pts[1] - pts[2]), np.linalg.norm(pts[2] - pts[0]), np.linalg.norm(pts[0] - pts[1])]
                vh = vhs[int(np.argmax(opposite))]
                normal = np.array(mesh.normal(vh))
                if not np.isfinite(normal).all() or np.linalg.norm(normal) == 0:
                    normal = np.array([0.0, 0.0, 1.0])
                mesh.set_point(vh, pts[int(np.argmax(opposite))] + normal * step * scale)
                counts["nudged"] += 1
    counts["after"] = int(len(zero_area_faces(mesh)))
    return counts


def decimate(mesh, target, tolerance, max_normal_deviation):
    if mesh.n_faces() <= target:
        return {"skipped": True}
    mesh.request_face_normals()
    mesh.update_face_normals()
    decimater = om.TriMeshDecimater(mesh)
    quadric = om.TriMeshModQuadricHandle()
    decimater.add(quadric)
    decimater.module(quadric).unset_max_err()
    flipping = om.TriMeshModNormalFlippingHandle()
    decimater.add(flipping)
    decimater.module(flipping).set_max_normal_deviation(max_normal_deviation)
    hausdorff = om.TriMeshModHausdorffHandle()
    decimater.add(hausdorff)
    decimater.module(hausdorff).set_tolerance(tolerance)
    decimater.initialize()
    started = time.monotonic()
    before = mesh.n_faces()
    decimater.decimate_to_faces(0, int(target))
    mesh.garbage_collection()
    return {"faces_before": int(before), "faces_after": int(mesh.n_faces()), "target": int(target),
            "seconds": round(time.monotonic() - started, 2)}


def surface_distance(points, mesh):
    import vtk
    from openmvs_mobile_lod import poly

    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(poly(mesh))
    locator.BuildLocator()
    nearest, cell, sub, squared = [0.0, 0.0, 0.0], vtk.reference(0), vtk.reference(0), vtk.reference(0.0)
    out = np.empty(len(points))
    for i, point in enumerate(points):
        locator.FindClosestPoint(point, nearest, cell, sub, squared)
        out[i] = float(squared) ** 0.5
    return out


def edge_counts(mesh):
    counts = np.bincount(mesh.edges_unique_inverse)
    return int((counts == 1).sum()), int((counts > 2).sum())


def candidate_pairs(lower, upper, faces, selected=None):
    """Triangle pairs whose bounding boxes overlap and that share no vertex (numpy grid hash)."""
    size = np.maximum(upper - lower, 0)
    cell = max(float(np.median(size.max(axis=1))) * 2.0, 1e-12)
    low = np.floor(lower / cell).astype(np.int64)
    high = np.floor(upper / cell).astype(np.int64)
    span = high - low + 1
    count = span.prod(axis=1)
    big = count > 64
    small = np.nonzero(~big)[0]
    reps = count[small]
    owner = np.repeat(small, reps)
    local = np.arange(reps.sum()) - np.repeat(np.cumsum(reps) - reps, reps)
    sx, sy = span[owner, 0], span[owner, 1]
    cx = low[owner, 0] + local % sx
    cy = low[owner, 1] + (local // sx) % sy
    cz = low[owner, 2] + local // (sx * sy)
    key = (cx * 73856093) ^ (cy * 19349663) ^ (cz * 83492791)
    order = np.argsort(key, kind="stable")
    key, owner = key[order], owner[order]
    starts = np.r_[0, np.nonzero(np.diff(key))[0] + 1]
    sizes = np.diff(np.r_[starts, len(key)])
    pairs = []
    for k in np.unique(sizes[sizes > 1]):
        group = starts[sizes == k]
        i, j = np.triu_indices(int(k), 1)
        members = owner[group[:, None] + np.arange(k)[None, :]]
        pairs.append(np.stack([members[:, i].ravel(), members[:, j].ravel()], axis=1))
    for b in np.nonzero(big)[0]:   # rare huge triangles: test against everything by box
        hit = np.nonzero(np.all((lower <= upper[b]) & (upper >= lower[b]), axis=1))[0]
        pairs.append(np.stack([np.full(len(hit), b), hit], axis=1))
    if not pairs:
        return np.zeros((0, 2), np.int64)
    pairs = np.concatenate(pairs)
    pairs = np.sort(pairs, axis=1)
    pairs = pairs[pairs[:, 0] != pairs[:, 1]]
    pairs = np.unique(pairs, axis=0)
    a, b = pairs[:, 0], pairs[:, 1]
    keep = np.all((lower[a] <= upper[b]) & (upper[a] >= lower[b]), axis=1)
    keep &= ~(faces[a][:, :, None] == faces[b][:, None, :]).any(axis=(1, 2))
    if selected is not None:
        keep &= selected[a] | selected[b]
    return pairs[keep]


def crossing_pairs(mesh, boxes=None):
    """Crossing triangle pairs that share no vertex index (VTK test, as triposg_permissive_lod).

    Candidates come from a numpy grid hash of the triangle boxes. With `boxes`
    (list of (low, high)) only pairs touching a triangle in those boxes are
    tested: geometry outside did not change since the previous full check.
    """
    import vtk

    triangles, faces = mesh.triangles, np.asarray(mesh.faces)
    lower, upper = triangles.min(axis=1), triangles.max(axis=1)
    selected = None
    if boxes is not None:
        selected = np.zeros(len(faces), bool)
        for low, high in boxes:
            selected |= np.all((lower <= high) & (upper >= low), axis=1)
    pairs = []
    for a, b in candidate_pairs(lower, upper, faces, selected):
        if vtk.vtkTriangle.TrianglesIntersect(*triangles[a], *triangles[b]):
            pairs.append((int(a), int(b)))
    return pairs


def _orient3d(a, b, c, d):
    ab = [b[i] - a[i] for i in range(3)]
    ac = [c[i] - a[i] for i in range(3)]
    ad = [d[i] - a[i] for i in range(3)]
    det = (ab[0] * (ac[1] * ad[2] - ac[2] * ad[1]) - ab[1] * (ac[0] * ad[2] - ac[2] * ad[0])
           + ab[2] * (ac[0] * ad[1] - ac[1] * ad[0]))
    return (det > 0) - (det < 0)


def _orient2d(a, b, c):
    det = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (det > 0) - (det < 0)


def _segments_2d(p, q, r, s):
    o1, o2, o3, o4 = _orient2d(p, q, r), _orient2d(p, q, s), _orient2d(r, s, p), _orient2d(r, s, q)
    if o1 != o2 and o3 != o4:
        return True

    def on(a, b, c):
        return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])
    return ((o1 == 0 and on(p, q, r)) or (o2 == 0 and on(p, q, s))
            or (o3 == 0 and on(r, s, p)) or (o4 == 0 and on(r, s, q)))


def _inside_2d(p, a, b, c):
    o = (_orient2d(a, b, p), _orient2d(b, c, p), _orient2d(c, a, p))
    return all(x >= 0 for x in o) or all(x <= 0 for x in o)


def _segment_hits_triangle(p0, p1, a, b, c):
    d0, d1 = _orient3d(a, b, c, p0), _orient3d(a, b, c, p1)
    if d0 == d1 != 0:
        return False
    if d0 == 0 and d1 == 0:
        normal = [(b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]),
                  (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]),
                  (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])]
        drop = max(range(3), key=lambda i: abs(normal[i]))
        keep = [i for i in range(3) if i != drop]
        q0, q1, ta, tb, tc = ([v[i] for i in keep] for v in (p0, p1, a, b, c))
        return (_inside_2d(q0, ta, tb, tc) or _inside_2d(q1, ta, tb, tc)
                or _segments_2d(q0, q1, ta, tb) or _segments_2d(q0, q1, tb, tc) or _segments_2d(q0, q1, tc, ta))
    s1, s2, s3 = _orient3d(p0, p1, a, b), _orient3d(p0, p1, b, c), _orient3d(p0, p1, c, a)
    return (s1 >= 0 and s2 >= 0 and s3 >= 0) or (s1 <= 0 and s2 <= 0 and s3 <= 0)


def exact_intersect(t1, t2):
    """Exact (rational) test of two triangles given as 3x3 float arrays; touching counts."""
    from fractions import Fraction

    u = [[Fraction(float(x)) for x in row] for row in t1]
    v = [[Fraction(float(x)) for x in row] for row in t2]
    for tri, other in ((u, v), (v, u)):
        for i in range(3):
            if _segment_hits_triangle(tri[i], tri[(i + 1) % 3], *other):
                return True
    return False


def confirmed_crossings(mesh, boxes=None):
    """VTK finds candidate pairs; each is kept only if the exact rational test agrees.

    Measured on the HARD10 chair: VTK reported crossings inside the convex hull of
    sub-voxel specks (extent ~1e-5 of the model), which is impossible; its
    tolerance-based test is unreliable at that scale.
    """
    # GLB stores float32 positions: test what is delivered, not the float64 working copy
    # (HARD10 warrior: 0 crossings in float64, 3 after float32 rounding).
    mesh = trimesh.Trimesh(np.asarray(mesh.vertices, dtype=np.float32).astype(np.float64), mesh.faces, process=False)
    candidates = crossing_pairs(mesh, boxes)
    return [(a, b) for a, b in candidates if exact_intersect(mesh.triangles[a], mesh.triangles[b])], len(candidates)


def safe_vertex_normals(mesh):
    """Area-weighted normals; a vertex whose face normals cancel takes its largest face's normal."""
    normals = np.array(mesh.vertex_normals, dtype=np.float64)
    bad = ~np.isfinite(normals).all(axis=1) | (np.abs(np.linalg.norm(normals, axis=1) - 1) > 1e-6)
    if bad.any():
        face_normals, areas_ = np.asarray(mesh.face_normals), mesh.area_faces
        for vertex in np.nonzero(bad)[0]:
            faces = mesh.vertex_faces[vertex]
            faces = faces[faces >= 0]
            normals[vertex] = face_normals[faces[np.argmax(areas_[faces])]]
    return normals, int(bad.sum())


def searched_speck_repair(part, scale):
    """Lift each zero-area corner by the smallest tried step/direction that leaves the
    speck exactly crossing-free; connectivity, parts and Euler number are unchanged."""
    vertices = np.array(part.vertices, dtype=np.float64)
    faces = np.asarray(part.faces)
    base = trimesh.Trimesh(vertices, faces, process=False)
    tried = 0
    for face in np.nonzero(base.area_faces <= ZERO_AREA)[0]:
        corners = faces[face]
        pts = vertices[corners]
        opposite = [np.linalg.norm(pts[1] - pts[2]), np.linalg.norm(pts[2] - pts[0]), np.linalg.norm(pts[0] - pts[1])]
        vertex = corners[int(np.argmax(opposite))]
        current = trimesh.Trimesh(vertices, faces, process=False)
        if current.area_faces[face] > ZERO_AREA:
            continue
        directions = [current.vertex_normals[vertex]]
        directions += [current.face_normals[f] for f in current.vertex_faces[vertex] if f >= 0 and f != face]
        directions += list(np.eye(3))
        best = None
        for step in (1e-7, 1e-6, 1e-5):
            for d in directions:
                for sign in (1.0, -1.0):
                    tried += 1
                    trial = vertices.copy()
                    trial[vertex] = trial[vertex] + sign * np.asarray(d) * step * scale
                    mesh = trimesh.Trimesh(trial, faces, process=False)
                    if mesh.area_faces[faces_touching(faces, vertex)].min() <= ZERO_AREA:
                        continue
                    if not confirmed_crossings(mesh)[0]:
                        best = trial
                        break
                if best is not None:
                    break
            if best is not None:
                break
        if best is None:
            return None, tried
        vertices = best
    fixed = trimesh.Trimesh(vertices, faces, process=False)
    ok = (np.all(fixed.area_faces > ZERO_AREA) and closed_surface(fixed)
          and fixed.euler_number == part.euler_number and not confirmed_crossings(fixed)[0])
    return (fixed if ok else None), tried


def faces_touching(faces, vertex):
    return np.nonzero((faces == vertex).any(axis=1))[0]


def hull_replacement(part):
    """A raw speck that crosses itself becomes its convex hull, if that keeps it a sphere-like closed part."""
    if part.euler_number != 2:
        return None
    try:
        hull = trimesh.convex.convex_hull(np.asarray(part.vertices))
    except Exception:
        return None
    hull = trimesh.Trimesh(hull.vertices, hull.faces, process=False)
    if (not closed_surface(hull) or hull.euler_number != 2 or np.any(hull.area_faces <= ZERO_AREA)
            or confirmed_crossings(hull)[0]):
        return None
    return hull


def closest_on_triangles(points, a, b, c):
    """Closest points on triangles (a, b, c) for points; all (..., 3). Ericson 5.1.5."""
    ab, ac, ap = b - a, c - a, points - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp, cp = points - b, points - c
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = va + vb + vc
        v = np.where(denom != 0, vb / denom, 0.0)
        w = np.where(denom != 0, vc / denom, 0.0)
        t_ab = np.clip(d1 / np.where(d1 - d3 != 0, d1 - d3, 1), 0, 1)
        t_ac = np.clip(d2 / np.where(d2 - d6 != 0, d2 - d6, 1), 0, 1)
        t_bc = np.clip((d4 - d3) / np.where((d4 - d3) + (d5 - d6) != 0, (d4 - d3) + (d5 - d6), 1), 0, 1)
    u = 1 - v - w
    done = np.zeros(u.shape, bool)
    for mask, (bu, bv, bw) in (((d1 <= 0) & (d2 <= 0), (1, 0, 0)), ((d3 >= 0) & (d4 <= d3), (0, 1, 0)),
                               ((d6 >= 0) & (d5 <= d6), (0, 0, 1)),
                               ((vc <= 0) & (d1 >= 0) & (d3 <= 0), (1 - t_ab, t_ab, 0)),
                               ((vb <= 0) & (d2 >= 0) & (d6 <= 0), (1 - t_ac, 0, t_ac)),
                               ((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), (0, 1 - t_bc, t_bc))):
        mask = mask & ~done
        u, v, w = np.where(mask, bu, u), np.where(mask, bv, v), np.where(mask, bw, w)
        done |= mask
    return u[..., None] * a + v[..., None] * b + w[..., None] * c


class RawSurface:
    """Closest point on the raw part among triangles facing the same way (thin gaps)."""

    def __init__(self, part):
        from scipy.spatial import cKDTree

        self.a, self.b, self.c = (np.asarray(part.vertices)[part.faces[:, k]] for k in range(3))
        normals = np.cross(self.b - self.a, self.c - self.a)
        self.normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-300)
        self.tree = cKDTree((self.a + self.b + self.c) / 3)

    def project(self, point, normal, k=24):
        _, idx = self.tree.query(point, k=k)
        q = closest_on_triangles(point[None, :], self.a[idx], self.b[idx], self.c[idx])
        d2 = ((q - point) ** 2).sum(-1)
        d2 = np.where((self.normals[idx] @ normal) > 0, d2, d2 + 1e6)
        return q[int(np.argmin(d2))]


def refine_crossings(mesh, raw, scale, tolerance, rounds=8):
    """Split the longest edge of each crossing triangle and put the new vertex on the raw surface.

    Returns (mesh, info). Stops and restores the best state as soon as a round
    does not reduce the crossings (HARD10 cafe: unguarded rounds went
    5 -> 7,176 -> 291,413 crossings). A projection further than the Hausdorff
    tolerance (or half the edge) from the midpoint is not trusted; the midpoint stays.
    """
    splits, history = 0, []
    surface, boxes = None, None
    best, stalled = None, 0
    for _ in range(rounds):
        model = to_trimesh(mesh)
        pairs, _ = confirmed_crossings(model, boxes)
        history.append(len(pairs))
        if len(model.faces) > 20000 or len(pairs) > 20:
            log(f"refine round {len(history)}: {len(model.faces)} faces, {len(pairs)} crossings")
        if best is not None:
            stalled = stalled + 1 if len(pairs) >= best[0] else 0
            if len(pairs) > 2 * best[0] + 4 or stalled >= 4:
                mesh = to_openmesh(trimesh.Trimesh(best[1], best[2], process=False))
                history.append(f"restored best ({best[0]})")
                break
        if best is None or len(pairs) < best[0]:
            best = (len(pairs), np.array(model.vertices), np.array(model.faces))
        if not pairs:
            break
        surface = surface or RawSurface(raw)
        mesh.request_face_normals()
        mesh.update_face_normals()
        edges = set()
        boxes = []
        for face in {f for pair in pairs for f in pair}:
            corners = model.triangles[face]
            pad = np.ptp(corners, axis=0).max()
            boxes.append((corners.min(axis=0) - pad, corners.max(axis=0) + pad))
            hes = list(mesh.fh(mesh.face_handle(int(face))))
            edges.add(mesh.edge_handle(hes[int(np.argmax([mesh.calc_edge_length(he) for he in hes]))]).idx())
        for edge in edges:
            eh = mesh.edge_handle(edge)
            if mesh.is_deleted(eh):
                continue
            he = mesh.halfedge_handle(eh, 0)
            a = np.array(mesh.point(mesh.from_vertex_handle(he)))
            b = np.array(mesh.point(mesh.to_vertex_handle(he)))
            normal = np.zeros(3)
            for side in (he, mesh.opposite_halfedge_handle(he)):
                fh = mesh.face_handle(side)
                if fh.is_valid():
                    normal += np.array(mesh.normal(fh))
            middle = (a + b) / 2
            target = surface.project(middle, normal)
            if np.linalg.norm(target - middle) > min(tolerance, 0.5 * np.linalg.norm(b - a)):
                target = middle
            mesh.split_edge(eh, mesh.add_vertex(target))
            splits += 1
        repair_zero_area(mesh, scale)
    else:
        model = to_trimesh(mesh)
        pairs, _ = confirmed_crossings(model, boxes)
        history.append(len(pairs))
        if best is not None and len(pairs) > best[0]:
            mesh = to_openmesh(trimesh.Trimesh(best[1], best[2], process=False))
            history.append(f"restored best ({best[0]})")
    return mesh, {"splits": splits, "crossings_per_round": history}


def reduce_part(part, target, scale, tolerance, max_normal_deviation):
    mesh = to_openmesh(part)
    repair = repair_zero_area(mesh, scale)
    decimation = decimate(mesh, target, tolerance, max_normal_deviation)
    final = repair_zero_area(mesh, scale)
    return mesh, repair, decimation, final


class RawTopologyError(ValueError):
    """The raw part is not a closed manifold; OpenMesh would drop faces on import."""


class BudgetInfeasible(ValueError):
    """More closed parts than the triangle budget can hold at the per-part floor."""


PART_FLOOR = 48


def allocate(counts, budget):
    """Per-part triangle targets: every part keeps at least min(count, PART_FLOOR) and the rest is
    shared in proportion to size. If the floors alone exceed the budget there is no valid split
    (the F01.10 typewriter: 424 parts, floor sum 14,788): refuse instead of passing a negative
    target to OpenMesh."""
    counts = np.asarray(counts, np.int64)
    if counts.sum() <= budget:
        return counts
    minimum = np.minimum(counts, PART_FLOOR)
    if minimum.sum() > budget:
        raise BudgetInfeasible(f"{len(counts)} parts need at least {int(minimum.sum())} triangles "
                               f"({PART_FLOOR} per part, fewer for smaller parts) but the budget is {int(budget)}")
    remaining = counts - minimum
    return minimum + remaining * (budget - minimum.sum()) // max(1, remaining.sum())


# Limits per delivery profile; budget is the shared triangle target before the retry loop shrinks it.
PROFILES = {
    "mobile": {"triangles": 60000, "vertices": 30000, "bytes": 8_000_000, "budget": 58500},
    # Typewriter: its dominant part (Euler -616) is crossing-free from 105k triangles; 424 parts add ~17k.
    "high": {"triangles": 150000, "vertices": 75000, "bytes": 8_000_000, "budget": 145000},
}


def build(source, budget, tolerance_pct, max_normal_deviation):
    scale = float(np.linalg.norm(source.extents))
    tolerance = tolerance_pct / 100 * scale
    pieces = list(parts(source))
    targets = allocate([len(p.faces) for p in pieces], budget)
    models, rows = [], []
    for index, (part, target) in enumerate(zip(pieces, targets), start=1):
        raw_boundary, raw_nonmanifold = edge_counts(part)
        row = {"part": index, "raw_triangles": len(part.faces), "raw_euler": int(part.euler_number),
               "raw_boundary_edges": raw_boundary, "raw_nonmanifold_edges": raw_nonmanifold}
        if raw_boundary or raw_nonmanifold:
            # Measured on an older GPU-path output: OpenMesh rejects faces on
            # complex edges ("add_face: complex edge") and the import stalls.
            # Fail fast and say why instead of producing a model with holes.
            raise RawTopologyError(f"part {index}: raw mesh has {raw_boundary} boundary and "
                                   f"{raw_nonmanifold} non-manifold edges")
        if len(part.faces) > 20000:
            log(f"part {index}: {len(part.faces)} faces -> {int(target)}")
        mesh, row["repair"], row["decimation"], row["final_repair"] = reduce_part(
            part, target, scale, tolerance, max_normal_deviation)
        if len(part.faces) > target:
            # Crossings made by decimation: refine locally towards the raw surface.
            mesh, row["refine"] = refine_crossings(mesh, part, scale, tolerance, rounds=16)
            if confirmed_crossings(to_trimesh(mesh))[0]:
                # Not converged: decimate this part once more with half the normal
                # deviation and half the Hausdorff bound, then refine again.
                log(f"part {index}: stricter decimation")
                mesh, row["repair"], row["decimation"], row["final_repair"] = reduce_part(
                    part, target, scale, tolerance / 2, max_normal_deviation / 2)
                mesh, row["refine"] = refine_crossings(mesh, part, scale, tolerance / 2, rounds=16)
                row["stricter_decimation"] = True
            share = int(target)
            while (confirmed_crossings(to_trimesh(mesh))[0] and share < len(part.faces)
                   and min(len(part.faces), share * 2) - share <= 0.02 * budget):
                # Over-reduced small part (HARD10 portal: 5,544 -> 366 faces kept folding):
                # give it twice the share, up to its raw size, and refine again.
                share = min(len(part.faces), share * 2)
                log(f"part {index}: escalating share to {share}")
                mesh, row["repair"], row["decimation"], row["final_repair"] = reduce_part(
                    part, share, scale, tolerance, max_normal_deviation)
                mesh, row["refine"] = refine_crossings(mesh, part, scale, tolerance, rounds=16)
                row["escalated_share"] = share
        model = to_trimesh(mesh)
        crossings, row["vtk_candidate_crossings"] = confirmed_crossings(model)
        if crossings and len(part.faces) <= target:
            # Unreduced speck: a flip on a sliver-thin part can fold it. Try the
            # other local repairs and keep the first that is exactly crossing-free.
            row["speck_crossings_after_repair"] = len(crossings)
            for collapse, flip in ((True, False), (False, True), (False, False)):
                trial = to_openmesh(part)
                counts = repair_zero_area(trial, scale, collapse=collapse, flip=flip)
                candidate = to_trimesh(trial)
                if (not confirmed_crossings(candidate)[0] and counts["after"] == 0
                        and closed_surface(candidate) and candidate.euler_number == part.euler_number):
                    model, crossings = candidate, []
                    row["repair"] = counts
                    row["speck_repair"] = {"collapse": collapse, "flip": flip}
                    break
        if crossings and len(part.faces) <= target:
            searched, tried = searched_speck_repair(part, scale)
            row["speck_search_trials"] = tried
            if searched is not None:
                row["speck_repair"] = {"searched_lift": True,
                                       "max_move_pct": float(np.abs(searched.vertices - part.vertices).max() * 100 / scale)}
                model, crossings = searched, []
        if crossings and len(part.faces) <= target:
            hull = hull_replacement(part)
            if hull is not None:
                row["speck_replaced_by_hull"] = {"triangles": len(hull.faces),
                                                 "max_move_pct": float(np.max(distances(part, hull)) * 100 / scale)}
                model, crossings = hull, []
        row["crossings"] = len(crossings)
        row["triangles"] = len(model.faces)
        row["euler"] = int(model.euler_number)
        row["boundary_nonmanifold"] = edge_counts(model)
        row["closed"] = bool(closed_surface(model))
        row["pieces"] = len(model.split(only_watertight=False, repair=False))
        rows.append(row)
        models.append(model)
    return models, rows


def budget_only_failure(report):
    """Failed gates of a mobile run, and whether the mobile size limit is the only problem.
    Crossings are checked only inside the budget, so an unmeasured crossing gate is not a failure."""
    gates = report.get("gates") or {}
    failed = [name for name, ok in gates.items() if not ok]
    if report.get("intersecting_pairs_without_shared_vertices") is None and "part_budget_feasible" not in gates:
        failed = [name for name in failed if name != "no_crossings"]
    return failed, bool(failed) and set(failed) <= {"mobile_budget", "part_budget_feasible"}


def auto(args):
    """Mobile LOD first; the high-detail profile only when the mobile budget alone failed."""
    args.output.mkdir(mode=0o700, exist_ok=False)
    def run(profile):
        out = args.output / profile
        command = [sys.executable, str(Path(__file__).resolve()), str(args.source), str(out), "--profile", profile,
                   "--hausdorff-pct", str(args.hausdorff_pct), "--max-normal-deviation", str(args.max_normal_deviation)]
        subprocess.run(command, stdin=subprocess.DEVNULL, check=False)
        return json.loads((out / "report.json").read_text()), out
    report, out = run("mobile")
    failed, budget_only = budget_only_failure(report)
    if budget_only:
        mobile = {"failed_gates": failed, "triangles": report.get("triangles"), "reason": report.get("reason")}
        report, out = run("high")
        report["mobile_attempt"] = mobile
    (args.output / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    if report.get("candidate_gate_passed") is True and (out / "candidate.glb").exists():
        (args.output / "candidate.glb").write_bytes((out / "candidate.glb").read_bytes())
        return
    raise SystemExit("REJECTED: " + ", ".join(k for k, v in (report.get("gates") or {}).items() if not v))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", choices=sorted(PROFILES) + ["auto"], default="mobile",
                        help="auto: mobile first; high detail only when the mobile budget is the sole failure")
    parser.add_argument("--budget", type=int, help="shared triangle target (default: the profile's)")
    parser.add_argument("--hausdorff-pct", type=float, default=0.3,
                        help="OpenMesh Hausdorff bound per collapse, percent of the diagonal (gate max is 0.5)")
    parser.add_argument("--max-normal-deviation", type=float, default=30.0)
    args = parser.parse_args()
    if args.profile == "auto":
        return auto(args)
    limits = PROFILES[args.profile]
    if args.budget is None:
        args.budget = limits["budget"]
    started = time.monotonic()
    source = trimesh.load(args.source, force="mesh", process=False)
    if source.is_empty or source.visual.defined or not np.isfinite(source.vertices).all():
        raise SystemExit("Expected a finite, uncolored triangle mesh")
    scale = float(np.linalg.norm(source.extents))
    def assemble(hausdorff_pct):
        budget, attempts, models = args.budget, [], None
        for _ in range(4):
            try:
                models, rows = build(source, budget, hausdorff_pct, args.max_normal_deviation)
            except BudgetInfeasible as error:
                if models is None:
                    raise
                # A smaller retry budget no longer holds every part's floor: keep the last
                # build, which then fails the size gate honestly (reported, not delivered).
                attempts.append({"budget": budget, "hausdorff_pct": hausdorff_pct, "infeasible": str(error)})
                break
            triangles = sum(len(m.faces) for m in models)
            vertices = sum(len(m.vertices) for m in models)
            attempts.append({"budget": budget, "hausdorff_pct": hausdorff_pct, "triangles": triangles, "vertices": vertices})
            if triangles <= limits["triangles"] and vertices <= limits["vertices"]:
                break
            # Many closed parts add vertices (V ~ F/2 + 2 per part): shrink the
            # shared budget by the measured excess and rebuild; limits stay fixed.
            budget -= max(triangles - (limits["triangles"] - 500), 2 * (vertices - (limits["vertices"] - 200)), 200)
            if budget < 1000:
                break
        combined = trimesh.util.concatenate(models)
        combined.vertex_normals, fixed = safe_vertex_normals(combined)
        data = combined.export(file_type="glb", include_normals=True)
        result = trimesh.load(io.BytesIO(data), file_type="glb", force="mesh", process=False)
        vertex_delta = np.r_[distances(source, result), distances(result, source)] * (100 / scale)
        src_pts, _ = trimesh.sample.sample_surface(source, 50_000, seed=5)
        res_pts, _ = trimesh.sample.sample_surface(result, 50_000, seed=6)
        surface_delta = np.r_[surface_distance(src_pts, result), surface_distance(res_pts, source)] * (100 / scale)
        return models, rows, attempts, fixed, data, result, vertex_delta, surface_delta

    # Quality first: if the sampled two-way deviation misses the gate, rebuild
    # with a tighter per-collapse Hausdorff bound (HARD10 cafe: 0.505 % at 0.3 %).
    history = []
    for hausdorff_pct in (args.hausdorff_pct, args.hausdorff_pct * 0.6, args.hausdorff_pct * 0.36):
        try:
            models, rows, attempts, fixed_normals, data, result, vertex_delta, surface_delta = assemble(hausdorff_pct)
        except (RawTopologyError, BudgetInfeasible) as error:
            args.output.mkdir(mode=0o700, exist_ok=False)
            gate = "raw_closed_manifold" if isinstance(error, RawTopologyError) else "part_budget_feasible"
            report = {"method": "openmesh_link_condition_quadric_hausdorff", "profile": args.profile, "candidate_gate_passed": False,
                      "gates": {gate: False}, "reason": str(error)}
            (args.output / "report.json").write_text(json.dumps(report, indent=1) + "\n")
            print(json.dumps(report))
            raise SystemExit("REJECTED: " + str(error))
        history += attempts
        worst = max(vertex_delta.max(), surface_delta.max())
        worst_p99 = max(np.quantile(vertex_delta, .99), np.quantile(surface_delta, .99))
        if worst < 0.5 and worst_p99 < 0.1:
            break
        log(f"surface max {worst:.3f} % at Hausdorff {hausdorff_pct:.3f} %: tightening")
    attempts = history
    boundary, nonmanifold = edge_counts(result)
    in_budget = (len(result.faces) <= limits["triangles"] and len(result.vertices) <= limits["vertices"]
                 and len(data) <= limits["bytes"])
    report = {
        "method": "openmesh_link_condition_quadric_hausdorff",
        "profile": args.profile, "limits": limits,
        "openmesh": "1.2.1 (BSD-3-Clause)",
        "source_triangles": len(source.faces), "source_parts": len(rows),
        "triangles": len(result.faces), "vertices": len(result.vertices), "bytes": len(data),
        "boundary_edges": boundary, "nonmanifold_edges": nonmanifold,
        "zero_area_faces": int((result.area_faces <= ZERO_AREA).sum()),
        "closed_surface": bool(closed_surface(result)),
        "parts_kept": all(r["pieces"] == 1 for r in rows) and len(result.split(only_watertight=False)) == len(rows),
        "euler_kept": all(r["euler"] == r["raw_euler"] for r in rows),
        "vertex_samples": {"p99_pct": float(np.quantile(vertex_delta, .99)), "max_pct": float(vertex_delta.max())},
        "surface_samples": {"p99_pct": float(np.quantile(surface_delta, .99)), "max_pct": float(surface_delta.max())},
        "area_change_pct": float(abs(result.area / source.area - 1) * 100),
        "budget_attempts": attempts,
        "settings": {"profile": args.profile, "budget": args.budget, "hausdorff_pct": args.hausdorff_pct, "max_normal_deviation": args.max_normal_deviation},
    }
    report["raw_defects"] = {
        "boundary_edges": sum(r["raw_boundary_edges"] for r in rows),
        "nonmanifold_edges": sum(r["raw_nonmanifold_edges"] for r in rows),
        "zero_area_faces": sum(r["repair"]["before"] for r in rows),
    }
    report["repair_totals"] = {k: sum(r["repair"][k] + r["final_repair"][k] for r in rows) for k in ("collapsed", "flipped", "nudged")}
    report["normals_from_largest_face"] = fixed_normals
    if in_budget:
        exact, candidates = confirmed_crossings(result)
        report["vtk_candidate_crossings"] = candidates
        report["intersecting_pairs_without_shared_vertices"] = len(exact)
    else:
        report["intersecting_pairs_without_shared_vertices"] = None
    args.output.mkdir(mode=0o700, exist_ok=False)
    scratch = args.output / "scratch.glb"
    scratch.write_bytes(data)
    try:
        run = subprocess.run(["node", str(HERE / "khronos_check.mjs"), str(scratch)], capture_output=True, text=True)
        report["khronos"] = json.loads(run.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError):
        # No Node/gltf-validator here: the gate cannot be confirmed, so it fails.
        report["khronos"] = {"errors": None, "warnings": None, "unavailable": True}
    scratch.unlink()
    gates = {
        f"{args.profile}_budget": in_budget,
        "no_boundary_nonmanifold": boundary == 0 and nonmanifold == 0,
        "no_zero_area": report["zero_area_faces"] == 0,
        "closed_no_pinch": report["closed_surface"],
        "parts_and_euler_kept": report["parts_kept"] and report["euler_kept"],
        "surface": (max(report["vertex_samples"]["max_pct"], report["surface_samples"]["max_pct"]) < 0.5
                    and max(report["vertex_samples"]["p99_pct"], report["surface_samples"]["p99_pct"]) < 0.1
                    and report["area_change_pct"] < 1),
        "no_crossings": report["intersecting_pairs_without_shared_vertices"] == 0,
        "khronos_clean": report["khronos"]["errors"] == 0 and report["khronos"]["warnings"] == 0,
    }
    report["gates"] = gates
    report["candidate_gate_passed"] = all(gates.values())
    report["elapsed_seconds"] = round(time.monotonic() - started, 1)
    notable = [r for r in rows if (r.get("refine") or {}).get("splits") or r.get("escalated_share") or r.get("speck_crossings_after_repair") or r["crossings"]
               or r["repair"]["before"] or r["euler"] != r["raw_euler"]]
    report["parts"] = notable
    report["parts_unchanged_topology"] = sum(1 for r in rows if r["euler"] == r["raw_euler"] and r["pieces"] == 1)
    (args.output / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    if report["candidate_gate_passed"]:
        (args.output / "candidate.glb").write_bytes(data)
    print(json.dumps({k: v for k, v in report.items() if k != "parts"}))
    if not report["candidate_gate_passed"]:
        raise SystemExit("REJECTED: " + ", ".join(k for k, v in gates.items() if not v))


if __name__ == "__main__":
    main()
