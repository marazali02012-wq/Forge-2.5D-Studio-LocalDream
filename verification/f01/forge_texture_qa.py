"""UV unwrap + baked colour texture (user list item 11): structure, photo use, validity.

A coloured sphere is unwrapped and baked with a photo showing only its front half: texels whose
point the photo sees take the photo colour (pure red here), the rest keep the vertex colour (blue);
the GLB carries TEXCOORD_0, a JPEG baseColorTexture and COLOR_0, and geometry is unchanged.
Needs xatlas 0.0.10 (MIT), trimesh, NumPy, SciPy, Pillow; Khronos check when Node is available.
"""
from pathlib import Path
import json
import shutil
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
import forge_texture  # noqa: E402


class Bake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import trimesh
        mesh = trimesh.creation.icosphere(subdivisions=4)
        data = mesh.export(file_type="glb")
        blue = np.tile([0.0, 0.0, 1.0], (len(forge_orient.read_attribute(data, "POSITION")), 1))
        cls.source = forge_color.add_vertex_colors(data, blue)
        photo = np.zeros((256, 256, 4), np.uint8)
        yy, xx = np.mgrid[:256, :256]
        disc = (xx - 128) ** 2 + (yy - 128) ** 2 <= 100 ** 2
        photo[disc] = [255, 0, 0, 255]
        cls.glb, cls.image, cls.stats = forge_texture.texture_model(cls.source, Image.fromarray(photo, "RGBA"), 0, 256)

    def test_geometry_kept_and_uv_texture_written(self):
        gltf, _ = forge_orient._split(self.glb)
        primitive = forge_orient._primitive(gltf)
        for name in ("POSITION", "NORMAL", "_FORGE_COLOR", "TEXCOORD_0"):
            self.assertIn(name, primitive["attributes"])
        # glTF multiplies COLOR_0 into the base colour texture; the texture already holds the colour, so the
        # editor fallback travels as _FORGE_COLOR (Sol, texture_neutral.py) and viewers apply the colour once.
        self.assertNotIn("COLOR_0", primitive["attributes"])
        self.assertEqual(gltf["images"][0]["mimeType"], "image/jpeg")
        self.assertEqual(len(forge_orient.read_indices(self.glb)), len(forge_orient.read_indices(self.source)))
        index = primitive["attributes"]["TEXCOORD_0"]
        start, count = forge_orient._view(gltf, index, "<f4", 2)
        uv = np.frombuffer(forge_orient._split(self.glb)[1], "<f4", count * 2, start).reshape(count, 2)
        self.assertTrue(((uv >= 0) & (uv <= 1)).all())

    def test_photo_used_only_where_it_sees_the_surface(self):
        texture = np.asarray(self.image).astype(int)
        red = (texture[..., 0] > 200) & (texture[..., 2] < 60)
        blue = (texture[..., 2] > 200) & (texture[..., 0] < 60)
        self.assertGreater(self.stats["texels_from_photo"], 0)
        self.assertGreater(red.mean(), 0.15)       # the photographed half
        self.assertGreater(blue.mean(), 0.15)      # the hidden half keeps its vertex colour

    @unittest.skipUnless(shutil.which("node") and (HERE.parents[1] / "node_modules/gltf-validator").exists(),
                         "Khronos validator not installed")
    def test_khronos_valid(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "textured.glb"
            path.write_bytes(self.glb)
            row = json.loads(subprocess.run(["node", str(HERE / "khronos_check.mjs"), str(path)],
                                            capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
            self.assertEqual((row["errors"], row["warnings"]), (0, 0))


class VertexLimit(unittest.TestCase):
    """User decision 2026-11-30: the textured GLB must meet the 30,000-vertex mobile limit without
    loosening the geometry gates. UV seams add vertices (+12 % to +57 % measured), so the model is first
    reduced with the same OpenMesh LOD and gates, colours carried over from the gated model."""

    def test_dense_model_is_reduced_until_the_textured_glb_fits(self):
        # Real coloured TripoSG model (29,303 vertices; its UV unwrap has ~38k: seams). A large perfectly
        # regular synthetic sphere was avoided: xatlas crashes on it in both 0.0.10 and 0.0.11.
        source = (HERE / "evidence/models/hamburger-color-mobile.glb").read_bytes()
        photo = np.zeros((128, 128, 4), np.uint8)
        photo[16:112, 16:112] = [0, 255, 0, 255]
        glb, image, stats = forge_texture.texture_model(source, Image.fromarray(photo, "RGBA"), 0, 256,
                                                        max_vertices=30000)
        self.assertLessEqual(stats["vertices"], 30000)
        self.assertTrue(stats["reduced"]["gate_passed"])
        self.assertLess(stats["reduced"]["surface_max_pct"], 0.5)
        self.assertEqual(stats["vertices"], len(forge_orient.read_attribute(glb, "POSITION")))

    def test_model_that_already_fits_is_not_reduced(self):
        self.assertIsNone(Bake.stats.get("reduced"))


if __name__ == "__main__":
    unittest.main()
