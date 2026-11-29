"""F01.08 colour: tests for forge_color.py (pure parts; the TripoSR colour field is measured separately).

Usage: python vertex_color_qa.py -v   (needs trimesh, Pillow, NumPy, SciPy; Node + gltf-validator for Khronos)
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "studio/cloud-ai"))
import forge_color  # noqa: E402
import forge_orient  # noqa: E402

MODEL = HERE / "evidence/models/armor-mobile.glb"


def khronos(data):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "colored.glb"
        path.write_bytes(data)
        run = subprocess.run(["node", str(HERE / "khronos_check.mjs"), str(path)], capture_output=True, text=True)
        return json.loads(run.stdout.strip().splitlines()[-1])


class ColourWriter(unittest.TestCase):
    def test_colours_round_trip_and_glb_is_valid(self):
        raw = MODEL.read_bytes()
        count = len(forge_orient.read_attribute(raw, "POSITION"))
        rng = np.random.default_rng(4)
        linear = rng.random((count, 3))
        data = forge_color.add_vertex_colors(raw, linear)
        back = forge_color.read_vertex_colors(data)
        self.assertLessEqual(float(np.abs(back - linear).max()), 1 / 65535 + 1e-9)   # 16-bit normalised
        np.testing.assert_array_equal(forge_orient.read_attribute(data, "POSITION"), forge_orient.read_attribute(raw, "POSITION"))
        row = khronos(data)
        self.assertEqual((row["errors"], row["warnings"]), (0, 0))

    def test_float_and_byte_colours_are_read_by_their_component_type(self):
        # The editor exports COLOR_0 as float VEC3 (F01.06 download); reading those bytes
        # as uint16 VEC4 gave wrong colours. glTF allows float, normalised u8 and u16.
        raw = MODEL.read_bytes()
        count = len(forge_orient.read_attribute(raw, "POSITION"))
        linear = np.random.default_rng(5).random((count, 3))
        for dtype, component, width, scale in (("<f4", 5126, 3, 1), ("<u1", 5121, 4, 255), ("<u2", 5123, 3, 65535)):
            with self.subTest(dtype=dtype, width=width):
                gltf, binary = forge_orient._split(raw)
                values = np.ones((count, width))
                values[:, :3] = linear
                payload = (values if scale == 1 else np.rint(values * scale)).astype(dtype).tobytes()
                binary += bytearray(-len(binary) % 4)
                offset = len(binary)
                binary += payload
                gltf["buffers"][0]["byteLength"] = len(binary)
                gltf["bufferViews"].append({"buffer": 0, "byteOffset": offset, "byteLength": len(payload)})
                accessor = {"bufferView": len(gltf["bufferViews"]) - 1, "componentType": component,
                            "count": count, "type": "VEC3" if width == 3 else "VEC4"}
                if scale != 1:
                    accessor["normalized"] = True
                gltf["accessors"].append(accessor)
                forge_orient._primitive(gltf)["attributes"]["COLOR_0"] = len(gltf["accessors"]) - 1
                back = forge_color.read_vertex_colors(forge_orient._pack(gltf, binary))
                self.assertLessEqual(float(np.abs(back - linear).max()), 0.5 / scale + 1e-6)

    def test_srgb_to_linear_reference_points(self):
        # IEC 61966-2-1: 0 -> 0, 1 -> 1, 0.5 -> 0.2140, 0.04045 -> 0.04045 / 12.92
        out = forge_color.srgb_to_linear(np.array([0.0, 1.0, 0.5, 0.04045]))
        np.testing.assert_allclose(out, [0.0, 1.0, 0.21404, 0.04045 / 12.92], atol=1e-4)


class FrontProjection(unittest.TestCase):
    def test_visible_front_takes_the_photo_hidden_back_does_not(self):
        import trimesh
        box = trimesh.creation.box(extents=(2.0, 1.0, 1.0))
        box = box.subdivide().subdivide()
        v, f = np.asarray(box.vertices), np.asarray(box.faces)
        rgba = np.zeros((100, 200, 4), np.uint8)
        rgba[..., 3] = 255
        rgba[:, :100, :3] = [255, 0, 0]                    # left half red
        rgba[:, 100:, :3] = [0, 0, 255]                    # right half blue
        colors, visible = forge_color.front_projection(v, f, Image.fromarray(rgba, "RGBA"), pitch=0)
        front = v[:, 2] > 0.49
        back = v[:, 2] < -0.49
        self.assertTrue(visible[front].all())
        self.assertFalse(visible[back].any())
        left = front & (v[:, 0] < -0.1)
        right = front & (v[:, 0] > 0.1)
        np.testing.assert_allclose(colors[left], [[1.0, 0.0, 0.0]] * int(left.sum()), atol=1e-6)
        np.testing.assert_allclose(colors[right], [[0.0, 0.0, 1.0]] * int(right.sum()), atol=1e-6)


class Alignment(unittest.TestCase):
    def test_scaled_shifted_copy_is_recovered(self):
        import trimesh
        mesh = trimesh.load(MODEL, force="mesh", process=False)
        points = np.asarray(mesh.vertices)
        moved = points * 1.7 + np.array([0.3, -0.2, 0.5])
        matrix, residual = forge_color.align(points, trimesh.Trimesh(moved, mesh.faces, process=False))
        mapped = trimesh.transform_points(points, matrix)
        diagonal = float(np.linalg.norm(moved.max(0) - moved.min(0)))
        self.assertLess(float(np.abs(mapped - moved).max()) / diagonal, 0.005)
        self.assertLess(residual, 0.005)


if __name__ == "__main__":
    unittest.main()
