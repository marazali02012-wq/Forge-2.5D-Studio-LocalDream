"""Turn a real TRELLIS.2 GLB into a model the Forge editor (R70.34) can import.

The editor imports one static triangle mesh with POSITION, NORMAL, optional
COLOR_0, at most 30,000 vertices and 60,000 triangles, no textures (it rejects
TRELLIS.2's textured 300k-triangle output). This keeps the generated surface and
its generated colours, nothing invented:

1. Colour: the base-colour texture (and factor) is sampled bilinearly at each
   vertex's UV, converted from sRGB to linear (glTF COLOR_0 is linear).
2. Weld: UV seams duplicate vertices; vertices at the same position are merged
   and their linear colours averaged. Zero-area and repeated faces are dropped.
3. Reduce: quadric decimation (fast-simplification, MIT) to the editor budget;
   each kept vertex takes the colour of the nearest welded source vertex.
4. Area-weighted vertex normals; COLOR_0 as 16-bit normalised RGBA.

Usage: python trellis2_editor_mesh.py IN.glb OUT.glb   -> JSON report on stdout
"""
import json
from pathlib import Path
import struct
import sys

import numpy as np

MAX_VERTICES, MAX_TRIANGLES = 29_500, 58_000


def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def bilinear(image, uv):
    """Sample an (H, W, C) float image at glTF UVs (origin top-left, v down), wrapping."""
    h, w = image.shape[:2]
    x = (uv[:, 0] % 1.0) * w - 0.5
    y = (uv[:, 1] % 1.0) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    x0, x1 = x0 % w, (x0 + 1) % w
    y0, y1 = y0 % h, (y0 + 1) % h
    top = image[y0, x0] * (1 - fx) + image[y0, x1] * fx
    bottom = image[y1, x0] * (1 - fx) + image[y1, x1] * fx
    return top * (1 - fy) + bottom * fy


def read_source(path):
    """Vertices, faces and per-vertex linear colours of every textured primitive in the GLB."""
    import trimesh

    scene = trimesh.load(path, force="scene", process=False)
    vertices, faces, colours, offset, sampled = [], [], [], 0, 0
    for name, mesh in scene.geometry.items():
        transform = scene.graph.get(next(n for n in scene.graph.nodes_geometry if scene.graph[n][1] == name))[0]
        points = trimesh.transform_points(np.asarray(mesh.vertices, float), transform)
        colour = np.ones((len(points), 3))
        visual = mesh.visual
        material = getattr(visual, "material", None)
        factor = np.asarray(getattr(material, "baseColorFactor", None) if material is not None
                            and getattr(material, "baseColorFactor", None) is not None else [255, 255, 255, 255], float)
        factor = factor / 255.0 if factor.max() > 1 else factor
        texture = getattr(material, "baseColorTexture", None) if material is not None else None
        uv = getattr(visual, "uv", None)
        if texture is not None and uv is not None and len(uv) == len(points):
            image = np.asarray(texture.convert("RGB"), float) / 255.0
            flipped = np.asarray(uv, float).copy()
            flipped[:, 1] = 1.0 - flipped[:, 1]          # trimesh stores OpenGL-style v
            colour = srgb_to_linear(bilinear(image, flipped))
            sampled += len(points)
        colour = colour * srgb_to_linear(np.clip(factor[:3], 0, 1))
        vertices.append(points)
        faces.append(np.asarray(mesh.faces, np.int64) + offset)
        colours.append(colour)
        offset += len(points)
    return np.concatenate(vertices), np.concatenate(faces), np.concatenate(colours), sampled


def weld(vertices, faces, colours):
    """Merge vertices at the same position (UV seams), average their linear colours, drop bad faces."""
    span = float(np.ptp(vertices, axis=0).max())
    key = np.round(vertices / (span * 1e-7)).astype(np.int64)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    count = np.bincount(inverse)
    merged = np.stack([np.bincount(inverse, colours[:, k]) for k in range(3)], 1) / count[:, None]
    points = vertices[first]
    faces = inverse[faces]
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    area = np.linalg.norm(np.cross(points[faces[:, 1]] - points[faces[:, 0]],
                                   points[faces[:, 2]] - points[faces[:, 0]]), axis=1)
    faces = faces[area > (span ** 2) * 1e-14]
    _, unique = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)   # same triangle twice
    return points, faces[np.sort(unique)], merged


def compact(points, faces):
    used = np.unique(faces)
    remap = np.full(len(points), -1)
    remap[used] = np.arange(len(used))
    return points[used], remap[faces], used


def vertex_normals(points, faces):
    """Area-weighted normals; where opposite faces cancel (thin double-sided sheets), the normal of
    the vertex's largest adjacent face is used instead."""
    normals = np.zeros_like(points)
    face_normals = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
    for k in range(3):
        np.add.at(normals, faces[:, k], face_normals)
    length = np.linalg.norm(normals, axis=1)
    scale = float(np.ptp(points, axis=0).max()) ** 2
    weak = length <= scale * 1e-12
    cancelled = int(weak.sum())
    if cancelled:
        area = np.linalg.norm(face_normals, axis=1)
        best = np.full(len(points), -1)
        order = np.argsort(area, kind="stable")
        best[faces[order].reshape(-1)] = np.repeat(order, 3)   # in area order: last write = largest face
        normals[weak] = face_normals[best[weak]]
        length = np.linalg.norm(normals, axis=1)
    return normals / np.maximum(length, 1e-30)[:, None], length, cancelled


def pack_glb(points, normals, faces, linear):
    points, normals = points.astype("<f4"), normals.astype("<f4")
    index_type, index_dtype = (5123, "<u2") if len(points) < 65536 else (5125, "<u4")
    indices = faces.astype(index_dtype).reshape(-1)
    colour = np.ones((len(points), 4))
    colour[:, :3] = np.clip(linear, 0, 1)
    colour = np.rint(colour * 65535).astype("<u2")
    blobs, views, binary = [points, normals, colour, indices], [], b""
    for blob, target in zip(blobs, (34962, 34962, 34962, 34963)):
        binary += b"\0" * (-len(binary) % 4)
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": blob.nbytes, "target": target})
        binary += blob.tobytes()
    binary += b"\0" * (-len(binary) % 4)
    gltf = {
        "asset": {"version": "2.0", "generator": "Forge trellis2_editor_mesh"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "indices": 3, "mode": 4}]}],
        "buffers": [{"byteLength": len(binary)}], "bufferViews": views,
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(points), "type": "VEC3",
             "min": points.min(0).tolist(), "max": points.max(0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(points), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5123, "normalized": True, "count": len(points), "type": "VEC4"},
            {"bufferView": 3, "componentType": index_type, "count": int(indices.size), "type": "SCALAR"},
        ],
    }
    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    total = 12 + 8 + len(text) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


def convert(source):
    import fast_simplification
    from scipy.spatial import cKDTree

    vertices, faces, colours, sampled = read_source(source)
    report = {"source": {"triangles": int(len(faces)), "vertices": int(len(vertices)),
                         "vertices_coloured_from_texture": int(sampled)}}
    points, faces, merged = weld(vertices, faces, colours)
    points, faces, used = compact(points, faces)
    merged = merged[used]
    report["welded"] = {"triangles": int(len(faces)), "vertices": int(len(points))}
    target, out_points, out_faces = MAX_TRIANGLES, points, faces
    for _ in range(8):
        if len(out_faces) <= MAX_TRIANGLES and len(out_points) <= MAX_VERTICES:
            break
        reduction = 1.0 - target / len(faces)
        out_points, out_faces = fast_simplification.simplify(points.astype(np.float32), faces.astype(np.int32),
                                                             target_reduction=reduction)
        out_points, out_faces = np.asarray(out_points, float), np.asarray(out_faces, np.int64)
        out_points, out_faces, _ = compact(out_points, out_faces)
        if len(out_points) > MAX_VERTICES:                   # many small parts: fewer triangles per vertex
            target = int(target * MAX_VERTICES / len(out_points) * 0.98)
        elif len(out_faces) > MAX_TRIANGLES:
            target = int(target * 0.97)
    if len(out_faces) > MAX_TRIANGLES or len(out_points) > MAX_VERTICES:
        raise ValueError("could not reach the editor budget")
    span2 = float(np.ptp(out_points, axis=0).max()) ** 2
    area = np.linalg.norm(np.cross(out_points[out_faces[:, 1]] - out_points[out_faces[:, 0]],
                                   out_points[out_faces[:, 2]] - out_points[out_faces[:, 0]]), axis=1)
    out_faces = out_faces[area > span2 * 1e-14]               # the decimator can leave slivers of zero area
    out_points, out_faces, _ = compact(out_points, out_faces)
    distance, nearest = cKDTree(points).query(out_points)
    linear = merged[nearest]
    normals, length, cancelled = vertex_normals(out_points, out_faces)
    if (length <= span2 * 1e-12).any():
        raise ValueError("vertex without a usable normal")
    data = pack_glb(out_points, normals, out_faces, linear)
    report["editor"] = {"triangles": int(len(out_faces)), "vertices": int(len(out_points)), "bytes": len(data),
                        "colour_source_distance_max": float(distance.max() / np.ptp(points, axis=0).max()),
                        "decimated": bool(len(out_faces) < len(faces)),
                        "normals_from_largest_face": cancelled}
    return data, report


def main():
    data, report = convert(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes(data)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
