"""Colour fallback when TripoSR's colour field cannot be aligned (F01.10 / user list item 11).

Measured on 2026-11-30: TripoSR's own shape differs from TripoSG's on the typewriter, the still life
and the drawing (alignment residual 0.022-0.032 > 0.02; yaw re-initialisation does not fix it), so the
colour field is refused and those models were delivered entirely grey, photo side included. Fallback:
the photographed side keeps the photo's colours; every hidden vertex takes the colour of the nearest
photographed vertex. It is an estimate and the report says so (mode "photo_nearest"). The TripoSR
threshold itself is unchanged.
"""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
import forge_color  # noqa: E402


class PropagateHidden(unittest.TestCase):
    def test_hidden_vertices_take_the_nearest_photographed_colour(self):
        vertices = np.array([[0, 0, 0], [0, 1, 0], [5, 0, 0], [5, 1, 0], [0.2, 0.5, -1], [4.8, 0.5, -1]], float)
        photo = np.array([[1, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 0], [0, 0, 0]], float)
        visible = np.array([True, True, True, True, False, False])
        colours = forge_color.propagate_hidden(vertices, photo, visible)
        np.testing.assert_allclose(colours[:4], photo[:4])          # photographed side untouched
        np.testing.assert_allclose(colours[4], [1, 0, 0])            # behind the red side
        np.testing.assert_allclose(colours[5], [0, 1, 0])            # behind the green side

    def test_no_photographed_vertex_means_no_colour(self):
        with self.assertRaises(ValueError):
            forge_color.propagate_hidden(np.zeros((3, 3)), np.zeros((3, 3)), np.zeros(3, bool))


class ColorizeFallback(unittest.TestCase):
    def setUp(self):
        import trimesh
        mesh = trimesh.creation.icosphere(subdivisions=3)
        self.data = mesh.export(file_type="glb")
        self.saved = forge_color.triposr_colors, forge_color.front_projection

    def tearDown(self):
        forge_color.triposr_colors, forge_color.front_projection = self.saved

    def fake(self, share):
        def projection(vertices, faces, image, pitch=0):
            visible = vertices[:, 2] > np.quantile(vertices[:, 2], 1 - share)
            return np.tile([0.8, 0.4, 0.1], (len(vertices), 1)), visible
        forge_color.front_projection = projection
        forge_color.triposr_colors = lambda *a, **k: (None, {"align_residual": 0.03, "align_ok": False})

    def test_refused_field_falls_back_to_photo_colours_and_says_so(self):
        self.fake(0.4)
        data, report = forge_color.colorize(self.data, None, "src", "weights")
        self.assertIsNotNone(data)
        self.assertEqual(report["mode"], "photo_nearest")
        self.assertFalse(report["align_ok"])                          # the TripoSR verdict is kept
        colours = forge_color.read_vertex_colors(data)
        self.assertEqual(len(colours), report["vertices"])
        self.assertGreater(report["field_vertices"], 0)

    def test_too_little_photographed_surface_stays_uncoloured(self):
        self.fake(0.05)
        data, report = forge_color.colorize(self.data, None, "src", "weights")
        self.assertIsNone(data)
        self.assertIn("photographed", report["reason"])


if __name__ == "__main__":
    unittest.main()
