"""F01.04: turn the delivered model so the photographed side faces the editor's front view.

Measured problem: TripoSG does not always put the side seen in the photo on
+Z. The HARD10 clock's dial ends up on the left side, so the editor's front
view shows the clock edge-on (front silhouette IoU 0.486, left 0.776).

Image based, no template: the mobile GLB is projected orthographically from
the four horizontal sides (each with camera pitches 0-40 degrees, since
photos are often taken from above) and compared with the engine's input
mask (aspect kept, scaled to the mask's height). If another side agrees
with the photo by at least MARGIN more than the current front, the model is
turned by whole quarter turns about +Y. Quarter turns only swap and negate
coordinates, so they are exact in float32: the mobile gate's measurements
(deviation, crossings, topology) are unchanged, and only the Khronos check
of the final bytes has to run again. Axis alignment is kept, so the editor's
front/side views stay meaningful; symmetric objects (ties) are not moved.

CLI: python forge_orient.py MOBILE.glb MASK.png OUT.glb   -> JSON decision on stdout
"""
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

MARGIN = 0.05
PITCHES = (0, 10, 20, 30, 40)
# Which side becomes the front after k quarter turns (x, y, z) -> (z, y, -x).
SIDES = {"front": 0, "left": 1, "back": 2, "right": 3}


# ---------------------------------------------------------------- silhouettes
def silhouette(vertices, faces, size=512):
    """Filled orthographic silhouette seen from +Z (+Y up, +X to the right)."""
    xy = vertices[:, :2]
    lo, hi = xy.min(0), xy.max(0)
    scale = (size - 1) / max(float((hi - lo).max()), 1e-12)
    p = (xy - lo) * scale
    w, h = int(np.ceil((hi - lo)[0] * scale)) + 1, int(np.ceil((hi - lo)[1] * scale)) + 1
    image = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(image)
    for tri in faces:
        draw.polygon([(float(x), float(h - 1 - y)) for x, y in p[tri]], fill=255)
    return np.asarray(image) > 0


def posed(vertices, yaw, pitch):
    """Turn by `yaw` degrees about +Y (90 = one quarter turn), then tilt the camera down by `pitch`."""
    t, p = np.radians(yaw), np.radians(pitch)
    x = vertices[:, 0] * np.cos(t) + vertices[:, 2] * np.sin(t)
    z = -vertices[:, 0] * np.sin(t) + vertices[:, 2] * np.cos(t)
    y = vertices[:, 1] * np.cos(p) - z * np.sin(p)        # camera above: far points (z < 0) rise
    return np.stack([x, y, z], axis=1)


def crop(mask):
    rows, cols = np.nonzero(mask)
    return mask[rows.min():rows.max() + 1, cols.min():cols.max() + 1]


def iou(reference, sil):
    """IoU after scaling the silhouette to the reference's height (aspect kept), centres aligned."""
    ref, s = crop(reference), crop(sil)
    width = max(1, int(round(s.shape[1] * ref.shape[0] / s.shape[0])))
    s = np.asarray(Image.fromarray(s.astype(np.uint8) * 255).resize((width, ref.shape[0]), Image.NEAREST)) > 0
    canvas = max(ref.shape[1], s.shape[1])
    a = np.zeros((ref.shape[0], canvas), bool)
    b = np.zeros_like(a)
    a[:, (canvas - ref.shape[1]) // 2:(canvas - ref.shape[1]) // 2 + ref.shape[1]] = ref
    b[:, (canvas - s.shape[1]) // 2:(canvas - s.shape[1]) // 2 + s.shape[1]] = s
    return float((a & b).sum() / (a | b).sum())


# ---------------------------------------------------------------- GLB access
def _split(data):
    if struct.unpack_from("<4sII", data, 0) != (b"glTF", 2, len(data)):
        raise ValueError("not a GLB 2.0 file")
    json_length, json_type = struct.unpack_from("<I4s", data, 12)
    if json_type != b"JSON":
        raise ValueError("first chunk is not JSON")
    gltf = json.loads(data[20:20 + json_length])
    bin_offset = 20 + json_length
    bin_length, bin_type = struct.unpack_from("<I4s", data, bin_offset)
    if bin_type != b"BIN\x00":
        raise ValueError("second chunk is not BIN")
    return gltf, bytearray(data[bin_offset + 8:bin_offset + 8 + bin_length])


def _primitive(gltf):
    if len(gltf.get("meshes", [])) != 1 or len(gltf["meshes"][0]["primitives"]) != 1:
        raise ValueError("expected one mesh with one primitive")
    return gltf["meshes"][0]["primitives"][0]


def _view(gltf, accessor_index, dtype, width):
    accessor = gltf["accessors"][accessor_index]
    view = gltf["bufferViews"][accessor["bufferView"]]
    if accessor.get("sparse") or view.get("byteStride") not in (None, width * np.dtype(dtype).itemsize):
        raise ValueError("strided or sparse accessors are not supported")
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    return start, accessor["count"]


def _vec3(gltf, binary, accessor_index):
    start, count = _view(gltf, accessor_index, "<f4", 3)
    if gltf["accessors"][accessor_index]["componentType"] != 5126:
        raise ValueError("expected float32 VEC3")
    return np.frombuffer(binary, "<f4", count * 3, start).reshape(count, 3).copy(), start


def read_attribute(data, name):
    gltf, binary = _split(data)
    return _vec3(gltf, binary, _primitive(gltf)["attributes"][name])[0]


def read_indices(data):
    gltf, binary = _split(data)
    accessor_index = _primitive(gltf)["indices"]
    dtype = {5121: "<u1", 5123: "<u2", 5125: "<u4"}[gltf["accessors"][accessor_index]["componentType"]]
    start, count = _view(gltf, accessor_index, dtype, 1)
    return np.frombuffer(binary, dtype, count, start).reshape(-1, 3).astype(np.int64)


def position_bounds(data):
    gltf, _ = _split(data)
    accessor = gltf["accessors"][_primitive(gltf)["attributes"]["POSITION"]]
    return accessor["min"], accessor["max"]


def _pack(gltf, binary):
    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    binary = bytes(binary) + b"\0" * (-len(binary) % 4)
    total = 12 + 8 + len(text) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(text), b"JSON") + text
            + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)


def turn_glb(data, quarter_turns):
    """Exact quarter turns about +Y: (x, y, z) -> (z, y, -x) per turn, for positions and normals."""
    k = quarter_turns % 4
    if k == 0:
        return data
    gltf, binary = _split(data)
    attributes = _primitive(gltf)["attributes"]
    for name in ("POSITION", "NORMAL"):
        if name not in attributes:
            continue
        values, start = _vec3(gltf, binary, attributes[name])
        for _ in range(k):
            values = np.stack([values[:, 2], values[:, 1], -values[:, 0]], axis=1)
        values = np.ascontiguousarray(values, "<f4")
        binary[start:start + values.nbytes] = values.tobytes()
        accessor = gltf["accessors"][attributes[name]]
        if "min" in accessor or name == "POSITION":
            accessor["min"] = [float(v) for v in values.min(0)]
            accessor["max"] = [float(v) for v in values.max(0)]
    return _pack(gltf, binary)


# ---------------------------------------------------------------- decision
def side_scores(vertices, faces, mask, size=256, with_pitch=False):
    """Best IoU of each horizontal side over camera pitches (and, on request, that pitch)."""
    scores, pitches = {}, {}
    for side, turns in SIDES.items():
        trial = {pitch: iou(mask, silhouette(posed(vertices, 90 * turns, pitch), faces, size)) for pitch in PITCHES}
        pitches[side] = max(trial, key=trial.get)
        scores[side] = round(trial[pitches[side]], 4)
    return (scores, pitches) if with_pitch else scores


def decide(data, mask):
    vertices, faces = read_attribute(data, "POSITION").astype(np.float64), read_indices(data)
    scores, pitches = side_scores(vertices, faces, mask, with_pitch=True)
    chosen = max(scores, key=scores.get)
    turn = chosen != "front" and scores[chosen] - scores["front"] >= MARGIN
    side = chosen if turn else "front"
    return {"scores": scores, "chosen": side, "quarter_turns": SIDES[chosen] if turn else 0,
            "pitch": pitches[side], "margin": MARGIN}


def mask_of(path):
    image = Image.open(path)
    alpha = image.getchannel("A") if "A" in image.getbands() else image.convert("L")
    return np.asarray(alpha) > 127


def main():
    source, mask_path, out = map(Path, sys.argv[1:4])
    data = source.read_bytes()
    decision = decide(data, mask_of(mask_path))
    out.write_bytes(turn_glb(data, decision["quarter_turns"]))
    print(json.dumps(decision))


if __name__ == "__main__":
    main()
