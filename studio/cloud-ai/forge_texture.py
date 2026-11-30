"""UV unwrap and colour texture for a delivered model (user list item 11, F01).

The delivered model carries one colour per vertex (F01.08: photo side + TripoSR field or the
photo_nearest fallback). ~30k vertices cannot hold the photo's detail. This step:

1. unwraps the model with xatlas (MIT; charts packed into one atlas, geometry unchanged),
2. bakes a texture: every texel is mapped back to its 3D point; if the photograph shows that point
   (the texel's pixel in the front view's triangle-ID buffer belongs to the same triangle), it takes
   the photo's colour at that pixel, otherwise the interpolated vertex colour,
3. pads chart borders (no seams from bilinear filtering) and writes a glTF with TEXCOORD_0 and a
   baseColorTexture (JPEG); the vertex colours stay as _FORGE_COLOR (the editor's fallback), never as
   COLOR_0, which viewers would multiply into the texture a second time.

Nothing is invented beyond what the vertex colours already hold; the photo is only used where it
sees the surface. CLI:
python forge_texture.py COLOURED.glb ENGINE_RGBA.png OUT.glb [--pitch P] [--size 2048]
"""
import io
import json
from pathlib import Path
import struct
import time

import numpy as np
from PIL import Image, ImageDraw

import forge_color
import forge_orient


def front_view(vertices, faces, rgba, pitch):
    """Per-vertex pixel positions in the photo and the front-most triangle id per pixel (-1: none)."""
    mask = rgba[..., 3] > 127
    posed = forge_orient.posed(np.asarray(vertices, float), 0, pitch)
    pixel = forge_color._mapping(posed[:, :2], mask)
    h, w = mask.shape
    ids = Image.new("RGB", (w, h), (0, 0, 0))
    draw = ImageDraw.Draw(ids)
    for index in np.argsort(posed[faces, 2].mean(1)):     # far to near, as forge_color.front_projection
        code = int(index) + 1
        draw.polygon([tuple(p) for p in pixel[faces[index]]], fill=(code & 255, (code >> 8) & 255, code >> 16))
    buffer = np.asarray(ids).astype(np.int64)
    return pixel, (buffer[..., 0] | (buffer[..., 1] << 8) | (buffer[..., 2] << 16)) - 1


def bake(vertices, faces, linear_colours, rgba_image, pitch=0, size=2048):
    import xatlas
    from scipy import ndimage

    rgba = np.asarray(rgba_image.convert("RGBA"))
    pixel, front = front_view(vertices, faces, rgba, pitch)
    h, w = front.shape
    mask = rgba[..., 3] > 127
    photo_linear = forge_color.srgb_to_linear(rgba[..., :3] / 255.0)
    vmap, uv_faces, uvs = xatlas.parametrize(np.asarray(vertices, np.float32), np.asarray(faces, np.uint32))
    # The photo pass matches texels to the front view's triangle ids: xatlas must keep face order.
    if len(uv_faces) != len(faces) or not np.array_equal(np.sort(vmap[uv_faces], 1), np.sort(faces, 1)):
        raise ValueError("UV unwrap changed the triangle order")
    texture = np.zeros((size, size, 3))
    filled = np.zeros((size, size), bool)
    from_photo = 0
    corners_uv = uvs[uv_faces] * (size - 1)               # (F, 3, 2) in texel units; v grows upwards
    corners_uv[..., 1] = (size - 1) - corners_uv[..., 1]
    for face, (tri_uv, tri) in enumerate(zip(corners_uv, uv_faces)):
        original = vmap[tri]
        lo = np.floor(tri_uv.min(0)).astype(int)
        hi = np.ceil(tri_uv.max(0)).astype(int)
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        p = np.stack([xs.ravel() + 0.5, ys.ravel() + 0.5], 1)
        a, b, c = tri_uv
        m = np.array([[b[0] - a[0], c[0] - a[0]], [b[1] - a[1], c[1] - a[1]]])
        det = np.linalg.det(m)
        if abs(det) < 1e-12:
            continue
        l12 = np.linalg.solve(m, (p - a).T).T
        bary = np.column_stack([1 - l12.sum(1), l12])
        inside = (bary >= -1e-4).all(1)
        if not inside.any():
            continue
        bary, tx, ty = bary[inside], xs.ravel()[inside], ys.ravel()[inside]
        keep = (tx >= 0) & (tx < size) & (ty >= 0) & (ty < size)
        bary, tx, ty = bary[keep], tx[keep], ty[keep]
        colour = bary @ linear_colours[original]
        texture[ty, tx] = colour
        filled[ty, tx] = True
        bake.pending.append((face, original, bary, tx, ty))
    # Photo pass: a texel takes the photo where its pixel's front-most triangle is this triangle.
    for face, original, bary, tx, ty in bake.pending:
        px = bary @ pixel[original]
        ix = np.clip(np.floor(px[:, 0]).astype(int), 0, w - 1)
        iy = np.clip(np.floor(px[:, 1]).astype(int), 0, h - 1)
        sees = (front[iy, ix] == face) & mask[iy, ix]
        if sees.any():
            texture[ty[sees], tx[sees]] = photo_linear[iy[sees], ix[sees]]
            from_photo += int(sees.sum())
    bake.pending.clear()
    # Pad charts: every empty texel takes its nearest filled texel (no seams under filtering).
    nearest = ndimage.distance_transform_edt(~filled, return_distances=False, return_indices=True)
    texture = texture[nearest[0], nearest[1]]
    srgb = np.where(texture <= 0.0031308, texture * 12.92, 1.055 * np.power(texture, 1 / 2.4) - 0.055)
    image = Image.fromarray(np.clip(np.rint(srgb * 255), 0, 255).astype(np.uint8), "RGB")
    stats = {"texture_size": size, "texels_covered": int(filled.sum()), "texels_from_photo": from_photo,
             "uv_vertices": int(len(vmap)), "charts_faces": int(len(uv_faces))}
    return vmap, uv_faces, uvs, image, stats


bake.pending = []


def write_glb(vertices, normals, colours, uvs, faces, image, quality=88):
    """glTF 2.0 binary: POSITION, NORMAL, _FORGE_COLOR, TEXCOORD_0, indices, JPEG baseColorTexture."""
    jpeg = io.BytesIO()
    image.save(jpeg, "JPEG", quality=quality, optimize=True)
    parts, views, accessors = [], [], []

    def add(array, component, kind, target=None, minmax=False):
        data = array.tobytes()
        offset = sum(len(p) for p in parts)
        parts.append(data + b"\0" * (-len(data) % 4))
        view = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target:
            view["target"] = target
        views.append(view)
        accessor = {"bufferView": len(views) - 1, "componentType": component, "count": len(array), "type": kind}
        if component == 5123 and kind == "VEC4":
            accessor["normalized"] = True
        if minmax:
            accessor["min"] = array.min(0).tolist()
            accessor["max"] = array.max(0).tolist()
        accessors.append(accessor)
        return len(accessors) - 1

    rgba = np.ones((len(colours), 4))
    rgba[:, :3] = np.clip(colours, 0, 1)
    attributes = {
        "POSITION": add(vertices.astype("<f4"), 5126, "VEC3", 34962, True),
        "NORMAL": add(normals.astype("<f4"), 5126, "VEC3", 34962),
        # Not COLOR_0: glTF multiplies COLOR_0 into the base colour, and the baked texture already holds the
        # colour (double tint found by Sol). The editor's fallback colour travels as _FORGE_COLOR.
        "_FORGE_COLOR": add(np.rint(rgba * 65535).astype("<u2"), 5123, "VEC4", 34962),
        "TEXCOORD_0": add(np.column_stack([uvs[:, 0], 1 - uvs[:, 1]]).astype("<f4"), 5126, "VEC2", 34962),
    }
    indices = add(faces.astype("<u4").ravel(), 5125, "SCALAR", 34963)
    accessors[indices]["count"] = int(faces.size)
    image_data = jpeg.getvalue()
    offset = sum(len(p) for p in parts)
    parts.append(image_data + b"\0" * (-len(image_data) % 4))
    views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(image_data)})
    binary = b"".join(parts)
    gltf = {
        "asset": {"version": "2.0", "generator": "Forge forge_texture.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": attributes, "indices": indices, "material": 0, "mode": 4}]}],
        "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0,
                                                "roughnessFactor": 0.8}}],
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "images": [{"bufferView": len(views) - 1, "mimeType": "image/jpeg"}],
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(binary)}],
    }
    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    total = 12 + 8 + len(text) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


MAX_VERTICES = 30000                 # F01 mobile vertex limit, also for the textured GLB (user decision)


def lod_script():
    """The production OpenMesh LOD (same gates): next to this file in the Kaggle session, else in the repo."""
    here = Path(__file__).resolve().parent
    for candidate in (here / "triposg_openmesh_lod.py", here.parents[1] / "verification/f01/triposg_openmesh_lod.py"):
        if candidate.exists():
            return candidate
    raise FileNotFoundError("triposg_openmesh_lod.py")


def reduce_for_seams(vertices, faces, colours, budget):
    """Same OpenMesh LOD and gates at a lower triangle budget; colours from the nearest gated vertex.
    Returns (vertices, faces, normals, colours, report) or raises when the gate is not passed."""
    import subprocess
    import sys
    import tempfile
    import trimesh
    from scipy.spatial import cKDTree

    with tempfile.TemporaryDirectory(prefix="forge-texture-") as temp:
        source = Path(temp) / "source.glb"
        trimesh.Trimesh(vertices, faces, process=False).export(source)
        out = Path(temp) / "lod"
        subprocess.run([sys.executable, str(lod_script()), str(source), str(out), "--profile", "mobile",
                        "--budget", str(int(budget))], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=3600)
        report = json.loads((out / "report.json").read_text())
        if report.get("candidate_gate_passed") is not True:
            raise ValueError("reduced geometry failed the gate: " + ",".join(k for k, v in (report.get("gates") or {}).items() if not v))
        data = (out / "candidate.glb").read_bytes()
    reduced_v = forge_orient.read_attribute(data, "POSITION").astype(float)
    reduced_f = forge_orient.read_indices(data).reshape(-1, 3)
    normals = forge_orient.read_attribute(data, "NORMAL").astype(float)
    reduced_c = colours[cKDTree(vertices).query(reduced_v)[1]]
    surface = report["surface_samples"]
    summary = {"gate_passed": True, "budget": int(budget), "triangles": int(len(reduced_f)),
               "surface_max_pct": round(max(surface["max_pct"], report["vertex_samples"]["max_pct"]), 4),
               "surface_p99_pct": round(max(surface["p99_pct"], report["vertex_samples"]["p99_pct"]), 4)}
    return reduced_v, reduced_f, normals, reduced_c, summary


def texture_model(data, rgba_image, pitch=0, size=2048, max_vertices=MAX_VERTICES):
    started = time.monotonic()
    vertices = forge_orient.read_attribute(data, "POSITION").astype(float)
    faces = forge_orient.read_indices(data).reshape(-1, 3)
    try:
        normals = forge_orient.read_attribute(data, "NORMAL").astype(float)
    except KeyError:                                       # delivered models carry normals; others get them
        import trimesh
        normals = trimesh.Trimesh(vertices, faces, process=False).vertex_normals
    colours = forge_color.read_vertex_colors(data)
    vmap, uv_faces, uvs, image, stats = bake(vertices, faces, colours, rgba_image, pitch, size)
    tries = []
    budget = len(faces)
    while max_vertices and len(vmap) > max_vertices and len(tries) < 3:
        # UV seams duplicate vertices; reduce with the same gates until the textured mesh fits.
        budget = int(budget * max_vertices / len(vmap) * 0.97)
        v2, f2, n2, c2, reduced = reduce_for_seams(vertices, faces, colours, budget)
        vmap2, uv2, uvs2, image2, stats2 = bake(v2, f2, c2, rgba_image, pitch, size)
        tries.append({"budget": budget, "triangles": int(len(f2)), "uv_vertices": int(len(vmap2))})
        reduced["tries"] = tries
        stats = {**stats2, "reduced": reduced}
        vertices, faces, normals, colours, vmap, uv_faces, uvs, image = v2, f2, n2, c2, vmap2, uv2, uvs2, image2
    if max_vertices and len(vmap) > max_vertices:
        raise ValueError(f"textured mesh still has {len(vmap)} vertices after {len(tries)} reductions")
    glb = write_glb(vertices[vmap], normals[vmap], colours[vmap], uvs, uv_faces.astype(np.int64), image)
    stats.update(seconds=round(time.monotonic() - started, 1), bytes=len(glb), vertices=int(len(vmap)),
                 triangles=int(len(uv_faces)))
    return glb, image, stats


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("rgba")
    ap.add_argument("out")
    ap.add_argument("--pitch", type=float, default=0)
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--max-vertices", type=int, default=MAX_VERTICES, help="0: no limit")
    args = ap.parse_args()
    glb, image, stats = texture_model(Path(args.model).read_bytes(), Image.open(args.rgba), args.pitch, args.size,
                                       args.max_vertices)
    Path(args.out).write_bytes(glb)
    image.save(Path(args.out).with_suffix(".texture.jpg"), quality=88)
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
