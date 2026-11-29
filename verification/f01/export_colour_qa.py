"""F01.06: a coloured model downloaded from the editor keeps its vertex colours.

The editor rebuilds the vertex order and normalises the model (longest side 2,
centred, then the QA moves it 0.15 on X), so vertices are matched by position
after scaling both models to a unit box; every downloaded vertex must land on
a source vertex and carry the same linear colour.
Usage: python export_colour_qa.py SOURCE.glb DOWNLOADED.glb   (needs NumPy, SciPy)
"""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
import forge_color  # noqa: E402
import forge_orient  # noqa: E402


def unit(points):
    return (points - points.min(0)) / (points.max(0) - points.min(0)).max()


def compare(source, downloaded):
    a, b = source.read_bytes(), downloaded.read_bytes()
    pa = unit(forge_orient.read_attribute(a, "POSITION").astype(float))
    pb = unit(forge_orient.read_attribute(b, "POSITION").astype(float))
    distance, index = cKDTree(pa).query(pb)
    colour = np.abs(forge_color.read_vertex_colors(a)[index] - forge_color.read_vertex_colors(b))
    return {"vertices": [len(pa), len(pb)], "max_position_error": float(distance.max()),
            "max_colour_error": float(colour.max()), "mean_colour_error": float(colour.mean()),
            "every_source_vertex_used": bool(len(np.unique(index)) == len(pa))}


def main():
    report = compare(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(report))
    ok = (report["vertices"][0] == report["vertices"][1] and report["every_source_vertex_used"]
          and report["max_position_error"] < 1e-5 and report["max_colour_error"] < 1e-4)
    if not ok:
        raise SystemExit("downloaded GLB lost or changed vertex colours")


if __name__ == "__main__":
    main()
