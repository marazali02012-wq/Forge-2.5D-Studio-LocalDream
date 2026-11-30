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

    def test_colour_travels_along_the_surface_not_across_a_gap(self):
        # A thin U: the photographed red arm and a hidden arm that is close in space to a green
        # photographed point across the gap, but connected to the red arm along the surface.
        vertices = np.array([[0, 0, 0], [0, 1, 0], [0, 2, 0], [1, 2, 0], [1, 1, 0], [1, 0, 0], [1.3, 0.5, 0]], float)
        faces = np.array([[0, 1, 4], [0, 4, 5], [1, 2, 3], [1, 3, 4]])
        photo = np.array([[1, 0, 0], [1, 0, 0], [1, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 1, 0]], float)
        visible = np.array([True, True, True, False, False, False, True])
        colours = forge_color.propagate_hidden(vertices, photo, visible, faces)
        np.testing.assert_allclose(colours[5], [1, 0, 0])            # 3D-nearest would be the green speck

    def test_silhouette_edge_vertices_are_not_trusted(self):
        # Pixels at the mask's edge mix in the background: vertices there are treated as hidden and
        # coloured from the interior instead of spreading background colour over the hidden side.
        mask = np.zeros((100, 100), bool)
        mask[10:90, 10:90] = True
        pixels = np.array([[50, 50], [11, 50], [50, 88], [30, 30]], float)
        inside = forge_color.inside_mask(pixels, mask, margin=0.03)
        self.assertEqual(inside.tolist(), [True, False, False, True])

    def test_no_photographed_vertex_means_no_colour(self):
        with self.assertRaises(ValueError):
            forge_color.propagate_hidden(np.zeros((3, 3)), np.zeros((3, 3)), np.zeros(3, bool))


class ColorizeFallback(unittest.TestCase):
    def setUp(self):
        import trimesh
        mesh = trimesh.creation.icosphere(subdivisions=3)
        self.data = mesh.export(file_type="glb")
        self.saved = forge_color.triposr_colors, forge_color.front_projection
        from PIL import Image
        rgba = np.zeros((128, 128, 4), np.uint8)
        rgba[16:112, 16:112] = [200, 100, 30, 255]
        self.image = Image.fromarray(rgba, "RGBA")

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
        data, report = forge_color.colorize(self.data, self.image, "src", "weights")
        self.assertIsNotNone(data)
        self.assertEqual(report["mode"], "photo_nearest")
        self.assertFalse(report["align_ok"])                          # the TripoSR verdict is kept
        colours = forge_color.read_vertex_colors(data)
        self.assertEqual(len(colours), report["vertices"])
        self.assertGreater(report["field_vertices"], 0)

    def test_too_little_photographed_surface_stays_uncoloured(self):
        self.fake(0.05)
        data, report = forge_color.colorize(self.data, self.image, "src", "weights")
        self.assertIsNone(data)
        self.assertIn("photographed", report["reason"])


if __name__ == "__main__":
    unittest.main()
