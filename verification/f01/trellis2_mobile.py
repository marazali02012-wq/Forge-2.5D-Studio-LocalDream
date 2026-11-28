"""F01 TRELLIS.2 mobile candidate that keeps its UV mapping and PBR textures.

TRELLIS.2 (ZeroGPU Space) returns one textured primitive: POSITION, NORMAL,
TEXCOORD_0 and WebP baseColor + metallicRoughness images (EXT_texture_webp).
Measured on the HARD10 bicycle: one zero-length normal (the Khronos error) on a
vertex used only by two zero-area triangles; after welding 1,153 non-manifold
(valence 4) and 3 boundary edges, 139 parts; a very fragmented UV atlas.

Minimal repair, nothing else:
1. Drop zero-area and repeated-index triangles. The zero-length normal belongs
   to a vertex only those triangles use, so it leaves with them.
2. Weld exact positions; meshoptimizer (trellis2_simplify.mjs) removes
   triangles without moving any vertex. Largest triangle count whose new atlas
   fits 30k vertices wins. Non-manifold edges and parts are left as generated.
3. New UV atlas (xatlas, MIT) on the simplified surface, same texture size.
4. Re-bake every texture: each texel's surface point is mapped to the closest
   original triangle that faces the same way, and the original texture is
   sampled there (bilinear). Chart gutters are dilated.
5. Write the GLB with the original material settings and WebP textures.

The output is a candidate. trellis2_mobile_gate.py decides whether it is a
valid mobile model; a rejected candidate must not be delivered as one.

Usage: python trellis2_mobile.py IN.glb OUT.glb [--max-tris 60000 --max-verts 30000]
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
import xatlas

HERE = Path(__file__).resolve().parent
COMPONENTS = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read_glb(path):
    data = Path(path).read_bytes()
    if struct.unpack_from("<III", data, 0) != (0x46546C67, 2, len(data)):
        raise ValueError("not a glTF 2.0 GLB")
    at, gltf, binary = 12, None, None
    while at < len(data):
        length, kind = struct.unpack_from("<II", data, at)
        chunk = data[at + 8: at + 8 + length]
        if kind == 0x4E4F534A:
            gltf = json.loads(chunk)
        elif kind == 0x004E4942:
            binary = chunk
        at += 8 + length
    if gltf is None or binary is None:
        raise ValueError("GLB needs JSON and BIN chunks")
    return gltf, binary


def accessor(gltf, binary, index):
    acc = gltf["accessors"][index]
    view = gltf["bufferViews"][acc["bufferView"]]
    if acc.get("sparse") or view.get("byteStride") or view.get("buffer", 0):
        raise ValueError("interleaved or sparse accessors are not expected from TRELLIS.2")
    dtype, width = COMPONENTS[acc["componentType"]], WIDTH[acc["type"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    array = np.frombuffer(binary, dtype, acc["count"] * width, start)
    return array.reshape(acc["count"], width) if width > 1 else array


def image_bytes(gltf, binary, image):
    view = gltf["bufferViews"][image["bufferView"]]
    return binary[view.get("byteOffset", 0): view.get("byteOffset", 0) + view["byteLength"]]


def load_source(path):
    gltf, binary = read_glb(path)
    if len(gltf["meshes"]) != 1 or len(gltf["meshes"][0]["primitives"]) != 1:
        raise ValueError("expected one mesh with one primitive")
    prim = gltf["meshes"][0]["primitives"][0]
    if prim.get("mode", 4) != 4 or set(prim["attributes"]) != {"POSITION", "NORMAL", "TEXCOORD_0"}:
        raise ValueError("expected a triangle primitive with POSITION, NORMAL, TEXCOORD_0")
    for material in gltf.get("materials", []):
        if any(key in material for key in ("normalTexture", "occlusionTexture", "emissiveTexture")):
            raise ValueError("tangent-space or extra maps need a different bake; refusing")
        pbr = material.get("pbrMetallicRoughness", {})
        for key in ("baseColorTexture", "metallicRoughnessTexture"):
            if key in pbr and pbr[key].get("texCoord", 0) != 0:
                raise ValueError("only TEXCOORD_0 textures are supported")
    positions = accessor(gltf, binary, prim["attributes"]["POSITION"]).astype(np.float64)
    normals = accessor(gltf, binary, prim["attributes"]["NORMAL"]).astype(np.float64)
    uvs = accessor(gltf, binary, prim["attributes"]["TEXCOORD_0"]).astype(np.float64)
    faces = accessor(gltf, binary, prim["indices"]).astype(np.int64).reshape(-1, 3)
    images = []
    for image in gltf.get("images", []):
        if "bufferView" not in image:
            raise ValueError("external image URIs are not expected")
        raw = image_bytes(gltf, binary, image)
        pixels = Image.open(io.BytesIO(raw))
        images.append({"meta": image, "mode": pixels.mode, "pixels": np.asarray(pixels.convert(pixels.mode)),
                       "sha256": hashlib.sha256(raw).hexdigest()})
    return gltf, positions, normals, uvs, faces, images


def face_cross(positions, faces):
    a, b, c = (positions[faces[:, k]] for k in range(3))
    return np.cross(b - a, c - a)


def drop_degenerate(positions, faces, area_eps):
    repeated = (faces[:, 0] == faces[:, 1]) | (faces[:, 1] == faces[:, 2]) | (faces[:, 0] == faces[:, 2])
    area = 0.5 * np.linalg.norm(face_cross(positions, faces), axis=1)
    keep = ~repeated & (area > area_eps)
    return faces[keep], int((~keep).sum())


def weld(positions, normals, faces):
    keys, first, inverse = np.unique(positions, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    welded_faces = inverse[faces]
    lengths = np.linalg.norm(normals, axis=1)
    valid = np.isfinite(lengths) & (lengths > 1e-6)
    summed = np.zeros_like(keys)
    np.add.at(summed, inverse[valid], normals[valid] / lengths[valid, None])
    return keys, summed, welded_faces


def log(message, started):
    print(f"[{time.time() - started:7.1f} s] {message}", file=sys.stderr, flush=True)


def unit_rows(vectors):
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.divide(vectors, lengths, out=np.zeros_like(vectors), where=lengths > 0)


def small_part_lock(vertex_count, faces, max_faces):
    """1 for every vertex of a connected part with at most `max_faces` triangles."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    edges = np.r_[faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]
    graph = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(vertex_count, vertex_count))
    _, labels = connected_components(graph, directed=False)
    sizes = np.bincount(labels[faces[:, 0]], minlength=labels.max() + 1)
    return (sizes[labels] <= max_faces).astype(np.uint8), int((sizes[np.unique(labels[faces[:, 0]])] <= max_faces).sum())


def simplify(positions, normals, faces, targets, normal_weight, scratch, max_error=1.0, lock=None):
    prefix = str(Path(scratch) / "geom")
    positions.astype("<f4").tofile(prefix + ".pos.f32")
    unit_rows(normals).astype("<f4").tofile(prefix + ".nrm.f32")
    faces.astype("<u4").tofile(prefix + ".idx.u32")
    lock_path = Path(prefix + ".lock.u8")
    if lock is not None:
        lock.astype(np.uint8).tofile(lock_path)
    elif lock_path.exists():
        lock_path.unlink()
    run = subprocess.run(["node", str(HERE / "trellis2_simplify.mjs"), prefix, str(normal_weight), str(max_error),
                          *map(str, targets)], check=True, capture_output=True, text=True)
    results = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
    for result in results:
        result["faces"] = np.fromfile(f"{prefix}.{result['target']}.idx.u32", "<u4").astype(np.int64).reshape(-1, 3)
    return results


def compact(positions, faces):
    used, inverse = np.unique(faces, return_inverse=True)
    return positions[used], inverse.reshape(-1, 3), used


def vertex_normals(positions, faces):
    cross = face_cross(positions, faces)
    summed = np.zeros_like(positions)
    for k in range(3):
        np.add.at(summed, faces[:, k], cross)
    return unit_rows(summed)


def closest_points(points, a, b, c):
    """Closest point on triangles (a, b, c) to points; all (..., 3). Ericson 5.1.5, vectorized."""
    ab, ac, ap = b - a, c - a, points - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = points - b
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = points - c
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = va + vb + vc
        v = np.where(denom != 0, vb / denom, 0.0)
        w = np.where(denom != 0, vc / denom, 0.0)
        u = 1 - v - w
        # Edge and vertex regions override the interior solution.
        t_ab = np.clip(d1 / np.where(d1 - d3 != 0, d1 - d3, 1), 0, 1)
        t_ac = np.clip(d2 / np.where(d2 - d6 != 0, d2 - d6, 1), 0, 1)
        t_bc = np.clip((d4 - d3) / np.where((d4 - d3) + (d5 - d6) != 0, (d4 - d3) + (d5 - d6), 1), 0, 1)
    regions = [
        ((d1 <= 0) & (d2 <= 0), (1, 0, 0)),
        ((d3 >= 0) & (d4 <= d3), (0, 1, 0)),
        ((d6 >= 0) & (d5 <= d6), (0, 0, 1)),
        ((vc <= 0) & (d1 >= 0) & (d3 <= 0), (1 - t_ab, t_ab, 0)),
        ((vb <= 0) & (d2 >= 0) & (d6 <= 0), (1 - t_ac, 0, t_ac)),
        ((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), (0, 1 - t_bc, t_bc)),
    ]
    done = np.zeros(u.shape, bool)
    for mask, (bu, bv, bw) in regions:
        mask = mask & ~done
        u = np.where(mask, bu, u)
        v = np.where(mask, bv, v)
        w = np.where(mask, bw, w)
        done |= mask
    point = u[..., None] * a + v[..., None] * b + w[..., None] * c
    return point, np.stack([u, v, w], -1)


def rasterize(uvs, faces, width, height):
    """Texel-center coverage: triangle id and barycentrics per texel (-1 where empty)."""
    owner = np.full((height, width), -1, np.int32)
    bary = np.zeros((height, width, 3), np.float32)
    px, py = uvs[:, 0] * width - 0.5, uvs[:, 1] * height - 0.5
    for t, (i0, i1, i2) in enumerate(faces):
        xs, ys = px[[i0, i1, i2]], py[[i0, i1, i2]]
        x0, x1 = max(int(np.floor(xs.min())), 0), min(int(np.ceil(xs.max())), width - 1)
        y0, y1 = max(int(np.floor(ys.min())), 0), min(int(np.ceil(ys.max())), height - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        det = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(det) < 1e-12:
            continue
        l0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / det
        l1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / det
        l2 = 1 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        owner[gy[inside], gx[inside]] = t
        bary[gy[inside], gx[inside]] = np.stack([l0[inside], l1[inside], l2[inside]], -1)
    return owner, bary


def bilinear(pixels, uv):
    height, width = pixels.shape[:2]
    x = np.clip(uv[:, 0] * width - 0.5, 0, width - 1)
    y = np.clip(uv[:, 1] * height - 0.5, 0, height - 1)
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    x1, y1 = np.minimum(x0 + 1, width - 1), np.minimum(y0 + 1, height - 1)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    p = pixels.astype(np.float32)
    top = p[y0, x0] * (1 - fx) + p[y0, x1] * fx
    bottom = p[y1, x0] * (1 - fx) + p[y1, x1] * fx
    return top * (1 - fy) + bottom * fy


def dilate(pixels, filled, steps=16):
    pixels, filled = pixels.astype(np.float32), filled.copy()
    for _ in range(steps):
        total = np.zeros_like(pixels)
        count = np.zeros(filled.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == dy == 0:
                    continue
                shifted = np.roll(np.roll(pixels * filled[..., None], dy, 0), dx, 1)
                weight = np.roll(np.roll(filled, dy, 0), dx, 1).astype(np.float32)
                total += shifted
                count += weight
        grow = ~filled & (count > 0)
        pixels[grow] = total[grow] / count[grow, None]
        filled |= grow
    pixels[~filled] = pixels[filled].mean(0)
    return pixels


def bake(source, mesh, atlas_uvs, atlas_faces, atlas_normals, size, chunk=60000, k=16):
    """For every covered texel: nearest original triangle facing the same way, its UV there."""
    s_pos, s_uv, s_faces = source
    m_pos = mesh  # split (atlas) vertex positions
    width, height = size
    owner, bary = rasterize(atlas_uvs, atlas_faces, width, height)
    texels = np.nonzero(owner >= 0)
    tri = owner[texels]
    b = bary[texels].astype(np.float64)
    corners = atlas_faces[tri]
    points = (b[:, :, None] * m_pos[corners]).sum(1)
    want = unit_rows((b[:, :, None] * atlas_normals[corners]).sum(1))
    a_, b_, c_ = (s_pos[s_faces[:, j]] for j in range(3))
    face_normals = unit_rows(np.cross(b_ - a_, c_ - a_))
    tree = cKDTree((a_ + b_ + c_) / 3)
    src_uv = np.empty((len(points), 2))
    distance = np.empty(len(points))
    facing = np.empty(len(points), bool)
    for start in range(0, len(points), chunk):
        p = points[start:start + chunk]
        _, cand = tree.query(p, k=k)
        q, bc = closest_points(p[:, None, :], a_[cand], b_[cand], c_[cand])
        d2 = ((q - p[:, None, :]) ** 2).sum(-1)
        agree = (face_normals[cand] * want[start:start + chunk, None, :]).sum(-1) > 0
        cost = np.where(agree, d2, d2 + 1e6)
        pick = cost.argmin(1)
        rows = np.arange(len(p))
        f = s_faces[cand[rows, pick]]
        w = bc[rows, pick]
        src_uv[start:start + chunk] = (w[:, :, None] * s_uv[f]).sum(1)
        distance[start:start + chunk] = np.sqrt(d2[rows, pick])
        facing[start:start + chunk] = agree[rows, pick]
    return texels, src_uv, distance, facing


def write_glb(path, gltf, positions, normals, uvs, faces, images):
    views, blobs, offset = [], [], 0

    def add(data, target=None):
        nonlocal offset
        pad = (-offset) % 4
        if pad:
            blobs.append(b"\0" * pad)
            offset += pad
        view = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target:
            view["target"] = target
        blobs.append(data)
        offset += len(data)
        views.append(view)
        return len(views) - 1

    index_type = np.uint16 if len(positions) <= 65535 else np.uint32
    p32 = positions.astype("<f4")
    accessors = [
        {"bufferView": add(p32.tobytes(), 34962), "componentType": 5126, "count": len(p32), "type": "VEC3",
         "min": p32.min(0).tolist(), "max": p32.max(0).tolist()},
        {"bufferView": add(normals.astype("<f4").tobytes(), 34962), "componentType": 5126, "count": len(normals), "type": "VEC3"},
        {"bufferView": add(uvs.astype("<f4").tobytes(), 34962), "componentType": 5126, "count": len(uvs), "type": "VEC2"},
        {"bufferView": add(faces.astype(index_type).reshape(-1).tobytes(), 34963),
         "componentType": 5123 if index_type is np.uint16 else 5125, "count": faces.size, "type": "SCALAR"},
    ]
    out_images = [{**meta, "bufferView": add(data)} for meta, data in images]
    blobs.append(b"\0" * ((-offset) % 4))
    binary = b"".join(blobs)
    prim = gltf["meshes"][0]["primitives"][0]
    out = {
        "asset": {"version": "2.0", "generator": "Forge F01 trellis2_mobile (meshoptimizer 1.0, xatlas re-bake)"},
        "scene": gltf.get("scene", 0), "scenes": gltf["scenes"], "nodes": gltf["nodes"],
        "meshes": [{**gltf["meshes"][0], "primitives": [{**prim, "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3}]}],
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(binary)}],
    }
    for key in ("materials", "textures", "samplers", "extensionsUsed", "extensionsRequired"):
        if key in gltf:
            out[key] = gltf[key]
    if out_images:
        out["images"] = out_images
    text = json.dumps(out, separators=(",", ":")).encode()
    text += b" " * ((-len(text)) % 4)
    total = 12 + 8 + len(text) + 8 + len(binary)
    Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(text), 0x4E4F534A) + text
                           + struct.pack("<II", len(binary), 0x004E4942) + binary)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-tris", type=int, default=60000)
    parser.add_argument("--max-verts", type=int, default=30000)
    parser.add_argument("--normal-weight", type=float, default=0.5)
    parser.add_argument("--webp-quality", type=int, default=95)
    args = parser.parse_args()
    started = time.time()
    gltf, s_pos, s_nrm, s_uv, s_faces, images = load_source(args.source)
    scale = float(np.linalg.norm(s_pos.max(0) - s_pos.min(0)))
    area_eps = 1e-12 * scale * scale
    lengths = np.linalg.norm(s_nrm, axis=1)
    invalid_normals = int((~np.isfinite(lengths) | (lengths < 1e-6)).sum())
    faces, dropped = drop_degenerate(s_pos, s_faces, area_eps)
    used = np.zeros(len(s_pos), bool)
    used[faces.reshape(-1)] = True
    invalid_after = int((used & (~np.isfinite(lengths) | (lengths < 1e-6))).sum())
    w_pos, w_nrm, w_faces = weld(s_pos, s_nrm, faces)
    w_faces, collapsed = drop_degenerate(w_pos, w_faces, area_eps)
    report = {"source": {"triangles": int(len(s_faces)), "vertices": int(len(s_pos)), "welded_vertices": int(len(w_pos)),
                         "invalid_normals": invalid_normals, "images": [im["sha256"] for im in images]},
              "repair": {"degenerate_triangles_dropped": dropped, "collapsed_after_weld": collapsed,
                         "invalid_normals_left_in_use": invalid_after}}
    resolution = images[0]["pixels"].shape[1] if images else 2048

    def attempt(target, scratch):
        """Simplify to `target` triangles, then build the atlas once (xatlas is the slow step)."""
        cand = simplify(w_pos, w_nrm, w_faces, [target], args.normal_weight, scratch)[0]
        m_faces, _ = drop_degenerate(w_pos, cand["faces"], area_eps)
        m_pos, m_faces, _ = compact(w_pos, m_faces)
        log(f"simplified to {len(m_faces)} triangles / {len(m_pos)} welded vertices; building atlas", started)
        atlas = xatlas.Atlas()
        atlas.add_mesh(m_pos.astype(np.float32), m_faces.astype(np.uint32))
        pack = xatlas.PackOptions()
        pack.resolution = resolution
        pack.padding = 4
        pack.bilinear = True
        atlas.generate(pack_options=pack)
        if atlas.atlas_count != 1:
            raise SystemExit("xatlas needed more than one texture page")
        vmap, a_faces, a_uvs = atlas[0]
        row = {"target": target, "triangles": int(len(a_faces)), "welded_vertices": int(len(m_pos)),
               "atlas_vertices": int(len(vmap)), "atlas_size": [atlas.width, atlas.height],
               "relative_error": cand["relative_error"],
               "fits": bool(len(vmap) <= args.max_verts and len(a_faces) <= args.max_tris)}
        log(f"atlas {row['atlas_vertices']} vertices for {row['triangles']} triangles", started)
        return row, (m_pos, m_faces, vmap.astype(np.int64), a_faces.astype(np.int64), a_uvs.astype(np.float64))

    # One probe measures how many vertices the new atlas seams add; the next
    # target is sized from it (a few percent of margin), then stepped down only if needed.
    tries, chosen = [], None
    with tempfile.TemporaryDirectory() as scratch:
        target = min(args.max_tris, len(w_faces))
        for _ in range(6):
            row, mesh = attempt(target, scratch)
            tries.append(row)
            if row["fits"]:
                chosen = mesh
                break
            per_triangle = row["atlas_vertices"] / row["triangles"]
            target = min(int(target * 0.97), int(args.max_verts / per_triangle * 0.98))
        report["search"] = tries
    if chosen is None:
        raise SystemExit("No simplification fits the mobile limits")
    m_pos, m_faces, vmap, a_faces, a_uvs = chosen
    m_nrm = vertex_normals(m_pos, m_faces)
    out_pos, out_nrm = m_pos[vmap], m_nrm[vmap]
    width = height = images[0]["pixels"].shape[0] if images else 2048
    log("baking textures", started)
    texels, src_uv, distance, facing = bake((s_pos, s_uv, faces), out_pos, a_uvs, a_faces, out_nrm, (width, height))
    baked = []
    for image in images:
        pixels = image["pixels"]
        out = np.zeros((height, width, pixels.shape[2]), np.float32)
        filled = np.zeros((height, width), bool)
        out[texels] = bilinear(pixels, src_uv)
        filled[texels] = True
        out = np.clip(np.rint(dilate(out, filled)), 0, 255).astype(np.uint8)
        buffer = io.BytesIO()
        Image.fromarray(out, image["mode"]).save(buffer, format="WEBP", quality=args.webp_quality, method=6)
        baked.append(({**image["meta"]}, buffer.getvalue()))
    log(f"baked {len(distance)} texels; writing GLB", started)
    write_glb(args.output, gltf, out_pos, out_nrm, a_uvs, a_faces, baked)
    report["result"] = {
        "triangles": int(len(a_faces)), "vertices": int(len(out_pos)), "bytes": args.output.stat().st_size,
        "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "texels_baked": int(len(distance)), "texture_size": [width, height],
        "bake_distance_pct": {"p50": float(np.quantile(distance, .5) / scale * 100),
                              "p99": float(np.quantile(distance, .99) / scale * 100),
                              "max": float(distance.max() / scale * 100)},
        "bake_texels_without_same_facing_source": int((~facing).sum()),
        "seconds": round(time.time() - started, 1),
    }
    args.output.with_suffix(".mobile.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
