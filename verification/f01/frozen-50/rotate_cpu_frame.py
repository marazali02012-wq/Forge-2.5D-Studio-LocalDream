"""Opt-in exact X/Y/Z permutation for the tested stock static CPU GLB path."""
import argparse
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio/cloud-ai"))
import forge_orient as fo


def rotate(data: bytes) -> bytes:
    gltf, binary = fo._split(data)
    original_binary = bytes(binary)
    attrs = fo._primitive(gltf)["attributes"]
    if gltf.get("animations") or gltf.get("skins") or set(attrs) != {"POSITION", "NORMAL", "COLOR_0"}:
        raise ValueError("Expected a plain stock CPU GLB")
    nodes = gltf.get("nodes", [])
    if sum(node.get("mesh") == 0 for node in nodes) != 1 or any(
        any(key in node for key in ("matrix", "translation", "rotation", "scale"))
        for node in nodes
    ):
        raise ValueError("Expected one untransformed CPU mesh")
    affected = []
    for key in ("POSITION", "NORMAL"):
        i = attrs[key]
        values, offset = fo._vec3(gltf, binary, i)
        rotated = np.ascontiguousarray(values[:, [1, 2, 0]], dtype="<f4")
        end = offset + rotated.nbytes
        binary[offset:end] = rotated.tobytes()
        affected.append((offset, end))
        target = gltf["accessors"][i]
        if "min" in target or key == "POSITION":
            target["min"] = rotated.min(0).tolist()
            target["max"] = rotated.max(0).tolist()
    # Every byte outside the two attributes must stay identical.
    prev = 0
    for start, end in sorted(affected):
        if prev > start or binary[prev:start] != original_binary[prev:start]:
            raise ValueError("Unexpected overlapping mesh attributes")
        prev = end
    if binary[prev:] != original_binary[prev:]:
        raise ValueError("Unexpected geometry payload change")
    result = fo._pack(gltf, binary)
    if not np.array_equal(fo.read_indices(data), fo.read_indices(result)):
        raise ValueError("Unexpected index change")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("target", type=Path)
    a = ap.parse_args()
    result = rotate(a.source.read_bytes())
    with a.target.open("xb") as dest:
        dest.write(result)
