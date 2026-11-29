"""F01.08: colour for the geometry-only TripoSG model (vertex colours, COLOR_0).

TripoSG predicts shape only, so the delivered model was untextured grey.
Two real sources colour it, no template and no invented colours:

1. The photo, on the side that was photographed: the oriented model is seen
   from the front (camera pitch from forge_orient), each triangle is drawn
   far-to-near into an ID buffer, and vertices of triangles that end up in
   front take the photo's colour at their pixel (silhouette mapped onto the
   engine mask exactly as in the orientation/silhouette metric).
2. TripoSR's neural colour field (MIT) for every other vertex: TripoSR runs
   on the same engine image, its own mesh is used only to align the TripoSG
   model into TripoSR's space (bounding box, then ICP with uniform scale), and
   the colour field is queried at the aligned TripoSG vertices. If the
   alignment residual is too large the colour is not used (reported, no guess).

Colours are stored linear (glTF), 16-bit normalised RGBA (alpha 1).
CLI: python forge_color.py MODEL.glb ENGINE_RGBA.png OUT.glb --triposr-src DIR --triposr-weights DIR [--pitch P]
"""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

import forge_orient

MAX_ALIGN_RESIDUAL = 0.02          # mean ICP distance / TripoSR mesh diagonal


def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# ---------------------------------------------------------------- GLB colours
def add_vertex_colors(data, linear):
    """Append COLOR_0 (VEC4 unsigned short normalised, alpha 1) for every vertex."""
    gltf, binary = forge_orient._split(data)
    primitive = forge_orient._primitive(gltf)
    if "COLOR_0" in primitive["attributes"]:
        raise ValueError("model already has COLOR_0")
    count = gltf["accessors"][primitive["attributes"]["POSITION"]]["count"]
    linear = np.clip(np.asarray(linear, float), 0.0, 1.0)
    if linear.shape != (count, 3):
        raise ValueError("one linear RGB colour per vertex expected")
    rgba = np.ones((count, 4))
    rgba[:, :3] = linear
    payload = np.rint(rgba * 65535).astype("<u2").tobytes()
    binary = bytearray(binary) + bytearray(-len(binary) % 4)
    offset = len(binary)
    binary += payload
    gltf["buffers"][0]["byteLength"] = len(binary)
    gltf["bufferViews"].append({"buffer": 0, "byteOffset": offset, "byteLength": len(payload), "target": 34962})
    gltf["accessors"].append({"bufferView": len(gltf["bufferViews"]) - 1, "componentType": 5123,
                              "normalized": True, "count": count, "type": "VEC4"})
    primitive["attributes"]["COLOR_0"] = len(gltf["accessors"]) - 1
    return forge_orient._pack(gltf, binary)


def read_vertex_colors(data):
    """COLOR_0 as linear RGB 0..1; glTF allows float or normalised u8/u16, VEC3 or VEC4."""
    gltf, binary = forge_orient._split(data)
    index = forge_orient._primitive(gltf)["attributes"]["COLOR_0"]
    accessor = gltf["accessors"][index]
    dtype, scale = {5126: ("<f4", 1.0), 5121: ("<u1", 255.0), 5123: ("<u2", 65535.0)}[accessor["componentType"]]
    if scale != 1.0 and not accessor.get("normalized"):
        raise ValueError("integer COLOR_0 must be normalised")
    width = {"VEC3": 3, "VEC4": 4}[accessor["type"]]
    start, count = forge_orient._view(gltf, index, dtype, width)
    values = np.frombuffer(binary, dtype, count * width, start).reshape(count, width)
    return values[:, :3].astype(float) / scale


# ---------------------------------------------------------------- photo side
def _mapping(points2d, mask):
    """Silhouette -> image pixels: scaled to the mask's height, centred on the mask (as forge_orient.iou)."""
    rows, cols = np.nonzero(mask)
    top, bottom, left, right = rows.min(), rows.max(), cols.min(), cols.max()
    lo, hi = points2d.min(0), points2d.max(0)
    scale = (bottom - top + 1) / max(float(hi[1] - lo[1]), 1e-12)
    cx_mask = (left + right + 1) / 2
    px = cx_mask + (points2d[:, 0] - (lo[0] + hi[0]) / 2) * scale
    py = top + (hi[1] - points2d[:, 1]) * scale
    return np.stack([px, py], 1)


def photo_pixels(vertices, rgba_image, pitch=0):
    """Each vertex's position in the photo (front view, camera pitch), the posed vertices and the mask."""
    rgba = np.asarray(rgba_image.convert("RGBA"))
    mask = rgba[..., 3] > 127
    posed = forge_orient.posed(np.asarray(vertices, float), 0, pitch)
    return _mapping(posed[:, :2], mask), posed, mask, rgba


def inside_mask(pixels, mask, margin=0.015):
    """True where a pixel lies at least `margin` x mask height inside the mask: edge pixels mix in
    the background (F01.10 typewriter: wall colour on the hidden left side)."""
    from scipy import ndimage

    rows = np.nonzero(mask.any(1))[0]
    depth = ndimage.distance_transform_edt(mask)
    limit = max(1.0, margin * (rows.max() - rows.min() + 1))
    h, w = mask.shape
    px = np.clip(np.floor(pixels[:, 0]).astype(int), 0, w - 1)
    py = np.clip(np.floor(pixels[:, 1]).astype(int), 0, h - 1)
    return depth[py, px] >= limit


def front_projection(vertices, faces, rgba_image, pitch=0):
    """Photo colours (sRGB 0..1) for vertices visible from the photographed side; NaN elsewhere."""
    pixel, posed, mask, rgba = photo_pixels(vertices, rgba_image, pitch)
    h, w = mask.shape
    # Far-to-near ID buffer: each pixel keeps the nearest triangle (painter's order by mean depth).
    ids = Image.new("RGB", (w, h), (0, 0, 0))
    draw = ImageDraw.Draw(ids)
    order = np.argsort(posed[faces, 2].mean(1))           # camera on +Z: larger z is nearer
    for index in order:
        code = int(index) + 1
        draw.polygon([tuple(p) for p in pixel[faces[index]]], fill=(code & 255, (code >> 8) & 255, code >> 16))
    buffer = np.asarray(ids).astype(np.int64)
    seen = np.unique(buffer[..., 0] | (buffer[..., 1] << 8) | (buffer[..., 2] << 16))
    seen = seen[seen > 0] - 1
    visible = np.zeros(len(vertices), bool)
    visible[np.unique(faces[seen])] = True
    colors = np.full((len(vertices), 3), np.nan)
    px = np.clip(np.floor(pixel[:, 0]).astype(int), 0, w - 1)
    py = np.clip(np.floor(pixel[:, 1]).astype(int), 0, h - 1)
    use = visible & mask[py, px]
    colors[use] = rgba[py[use], px[use], :3] / 255.0
    return colors, use


# ---------------------------------------------------------------- alignment
def align(points, target, samples=6000, seed=0):
    """Similarity transform (4x4) taking `points` onto `target` (a trimesh): box init, then ICP with scale."""
    import trimesh

    points = np.asarray(points, float)
    if len(points) > samples:
        points = points[np.random.default_rng(seed).choice(len(points), samples, replace=False)]
    lo, hi = points.min(0), points.max(0)
    tlo, thi = target.bounds
    scale = float((thi - tlo).max() / (hi - lo).max())
    initial = np.eye(4)
    initial[:3, :3] *= scale
    initial[:3, 3] = (tlo + thi) / 2 - scale * (lo + hi) / 2
    # Target as surface samples: ICP then uses a SciPy KD-tree (no rtree dependency).
    surface, _ = trimesh.sample.sample_surface(target, 40000, seed=seed)
    matrix, moved, _ = trimesh.registration.icp(points, surface, initial=initial, threshold=1e-7,
                                                max_iterations=60, reflection=False, scale=True)
    from scipy.spatial import cKDTree

    distance = cKDTree(surface).query(moved)[0]
    return matrix, float(np.mean(distance) / np.linalg.norm(thi - tlo))


# ---------------------------------------------------------------- TripoSR colour field
# TripoSR's raw frame vs glTF/editor frame (editor orientRawTripo, checked in CI as axisCorrect):
# editor (x, y, z) = raw (y, z, x)  <=>  raw (x, y, z) = editor (z, x, y)
def raw_to_editor(p):
    return np.stack([p[:, 1], p[:, 2], p[:, 0]], 1)


def editor_to_raw(p):
    return np.stack([p[:, 2], p[:, 0], p[:, 1]], 1)


def triposr_input(rgba_image):
    """TripoSR framing used by the Forge CPU path (cpu_probe.py): crop, 0.85 fill, grey background."""
    from math import ceil

    raw = rgba_image.convert("RGBA")
    bounds = raw.getchannel("A").point(lambda a: 255 if a >= 8 else 0).getbbox()
    foreground = raw.crop(bounds)
    size = max(foreground.size)
    canvas = max(size, int(ceil(size / 0.85)))
    padded = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    padded.alpha_composite(foreground, ((canvas - foreground.width) // 2, (canvas - foreground.height) // 2))
    background = Image.new("RGBA", padded.size, (128, 128, 128, 255))
    background.alpha_composite(padded)
    return background.convert("RGB")


def triposr_colors(vertices, rgba_image, source, weights, resolution=128):
    """Colour field of TripoSR at the TripoSG vertices (sRGB 0..1) and the alignment report."""
    sys.path.insert(0, str(source))
    import types

    if "torchmcubes" not in sys.modules:   # CUDA-only upstream import; replaced below by skimage on CPU
        stub = types.ModuleType("torchmcubes")

        def unavailable(*_args, **_kwargs):
            raise RuntimeError("torchmcubes is not used on CPU")

        stub.marching_cubes = unavailable
        sys.modules["torchmcubes"] = stub
    import torch
    import trimesh
    from skimage.measure import marching_cubes
    import tsr.models.isosurface as iso
    from tsr.system import TSR

    def mc(level, threshold):
        v, f, _, _ = marching_cubes(level.detach().cpu().numpy(), level=threshold, allow_degenerate=False,
                                    gradient_direction="descent")
        return torch.from_numpy(v[:, ::-1].copy()).float(), torch.from_numpy(f.copy()).long()

    iso.marching_cubes = mc
    model = TSR.from_pretrained(str(weights), config_name="config.yaml", weight_name="model.ckpt").eval().to("cpu")
    model.renderer.set_chunk_size(8192)
    with torch.inference_mode():
        code = model([triposr_input(rgba_image)], device="cpu")
        raw_mesh = model.extract_mesh(code, False, resolution=resolution)[0]
    reference = trimesh.Trimesh(raw_to_editor(np.asarray(raw_mesh.vertices)), raw_mesh.faces, process=False)
    matrix, residual = align(vertices, reference)
    report = {"triposr_vertices": int(len(reference.vertices)), "align_residual": round(residual, 5),
              "align_ok": residual <= MAX_ALIGN_RESIDUAL}
    if not report["align_ok"]:
        return None, report
    aligned = trimesh.transform_points(np.asarray(vertices, float), matrix)
    points = torch.from_numpy(editor_to_raw(aligned)).float()
    colors = []
    with torch.inference_mode():
        for chunk in torch.split(points, 8192):
            colors.append(model.renderer.query_triplane(model.decoder, chunk, code[0])["color"].numpy())
    return np.clip(np.concatenate(colors), 0, 1), report


MIN_PHOTO_SHARE = 0.15             # fallback only when the photo covers enough of the model


def propagate_hidden(vertices, photo, visible, faces=None):
    """Photographed vertices keep the photo colour; each hidden vertex takes the colour of the
    photographed vertex nearest along the surface (multi-source Dijkstra over mesh edges), so colour
    does not jump across a gap (F01.10 typewriter: paper white reached the back of the body when the
    nearest vertex was chosen in 3D). Hidden vertices on parts the photo never sees fall back to the
    nearest photographed vertex in 3D."""
    from scipy.spatial import cKDTree

    vertices = np.asarray(vertices, float)
    if not np.any(visible):
        raise ValueError("No photographed vertex to propagate from")
    colours = np.array(photo, float, copy=True)
    hidden = ~np.asarray(visible, bool)
    source = np.full(len(vertices), -1)
    if faces is not None and len(faces):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import dijkstra

        faces = np.asarray(faces).reshape(-1, 3)
        edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
        length = np.linalg.norm(vertices[edges[:, 0]] - vertices[edges[:, 1]], axis=1) + 1e-12
        graph = coo_matrix((length, (edges[:, 0], edges[:, 1])), shape=(len(vertices),) * 2).tocsr()
        _, _, sources = dijkstra(graph, directed=False, indices=np.flatnonzero(visible),
                                 return_predecessors=True, min_only=True)
        source = np.asarray(sources)
    reached = hidden & (source >= 0)
    colours[reached] = photo[source[reached]]
    rest = hidden & (source < 0)
    if rest.any():
        nearest = cKDTree(vertices[visible]).query(vertices[rest])[1]
        colours[rest] = photo[visible][nearest]
    return colours


def colorize(data, rgba_image, source, weights, pitch=0):
    vertices = forge_orient.read_attribute(data, "POSITION").astype(float)
    faces = forge_orient.read_indices(data)
    photo, visible = front_projection(vertices, faces, rgba_image, pitch)
    field, report = triposr_colors(vertices, rgba_image, source, weights)
    report.update(vertices=int(len(vertices)), photo_vertices=int(visible.sum()),
                  field_vertices=int((~visible).sum()), pitch=pitch)
    if field is None:
        # TripoSR's shape disagrees with TripoSG's (F01.10 typewriter, still life, drawing): its colour
        # field is refused, but the photographed side is still real colour. Hidden vertices take the
        # nearest photographed colour, an estimate reported as such.
        if visible.mean() < MIN_PHOTO_SHARE:
            report["reason"] = f"too little photographed surface ({visible.mean():.2f}) for a colour fallback"
            return None, report
        report["mode"] = "photo_nearest"
        # Only vertices well inside the silhouette are trusted sources; edge vertices are re-coloured.
        trusted = visible & inside_mask(photo_pixels(vertices, rgba_image, pitch)[0],
                                        np.asarray(rgba_image.convert("RGBA"))[..., 3] > 127)
        if not trusted.any():
            trusted = visible
        report["trusted_photo_vertices"] = int(trusted.sum())
        return add_vertex_colors(data, srgb_to_linear(propagate_hidden(vertices, photo, trusted, faces))), report
    report["mode"] = "photo_triposr_field"
    srgb = np.where(visible[:, None], photo, field)
    return add_vertex_colors(data, srgb_to_linear(srgb)), report


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("rgba")
    ap.add_argument("out")
    ap.add_argument("--triposr-src", required=True)
    ap.add_argument("--triposr-weights", required=True)
    ap.add_argument("--pitch", type=float, default=0)
    args = ap.parse_args()
    data, report = colorize(Path(args.model).read_bytes(), Image.open(args.rgba), args.triposr_src,
                            args.triposr_weights, args.pitch)
    if data is not None:
        Path(args.out).write_bytes(data)
    print(json.dumps(report))
    if data is None:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
