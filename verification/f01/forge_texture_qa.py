"""UV unwrap + baked colour texture (user list item 11): structure, photo use, validity.

A coloured sphere is unwrapped and baked with a photo showing only its front half: texels whose
point the photo sees take the photo colour (pure red here), the rest keep the vertex colour (blue);
the GLB carries TEXCOORD_0, a JPEG baseColorTexture and COLOR_0, and geometry is unchanged.
Needs xatlas 0.0.11 (MIT), trimesh, NumPy, SciPy, Pillow; Khronos check when Node is available.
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
        for name in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"):
            self.assertIn(name, primitive["attributes"])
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


if __name__ == "__main__":
    unittest.main()
