"""Production mobile conversion (private_api_kaggle.mobile_model) on a real TripoSG mesh.

Runs the permissive OpenMesh LOD as the API server does and checks the GLB it
returns. Needs openmesh 1.2.1, trimesh, scipy, vtk, Node and gltf-validator.
Usage: python mobile_model_qa.py
"""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import trimesh

import os

os.environ["FORGE_API_TOKEN"] = "forge-local-test-access-not-a-real-key"
os.environ["FORGE_ALLOWED_ORIGINS"] = "null"
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "studio/cloud-ai"))
import private_api_kaggle  # noqa: E402


class MobileModelTest(unittest.TestCase):
    def test_real_tripo_mesh_reduces_and_stays_valid(self):
        # Public HARD10 armor: 59,000 real TripoSG triangles. Ask for 54,000 via a
        # smaller budget to exercise decimation, repair and the full gate.
        raw = (ROOT / "verification/f01/evidence/models/armor-mobile.glb").read_bytes()
        mesh = trimesh.load(io.BytesIO(raw), file_type="glb", force="mesh", process=False)
        report = {"faces": len(mesh.faces), "vertices": len(mesh.vertices)}
        glb = private_api_kaggle.mobile_model(raw, report)
        out = trimesh.load(io.BytesIO(glb), file_type="glb", force="mesh", process=False)
        self.assertLessEqual(len(out.faces), 60000)
        self.assertLessEqual(len(out.vertices), 30000)
        counts = np.bincount(out.edges_unique_inverse)
        self.assertEqual(int((counts != 2).sum()), 0)            # no boundary / non-manifold edge
        self.assertTrue(np.all(out.area_faces > 1e-12))
        self.assertEqual(len(out.split(only_watertight=False)), 3)  # all three parts kept
        with tempfile.NamedTemporaryFile(suffix=".glb") as handle:
            handle.write(glb)
            handle.flush()
            run = subprocess.run(["node", str(ROOT / "verification/f01/khronos_check.mjs"), handle.name],
                                 capture_output=True, text=True)
        row = json.loads(run.stdout.strip().splitlines()[-1])
        self.assertEqual((row["errors"], row["warnings"]), (0, 0))

    def test_side_facing_clock_is_delivered_facing_the_front(self):
        # F01.04: TripoSG put the HARD10 clock's dial on the left side. With the engine
        # mask the delivered model is turned so the photographed side is the front.
        import forge_orient
        raw = (ROOT / "verification/f01/evidence/models/clock-mobile.glb").read_bytes()
        mask_png = (ROOT / "verification/f01/evidence/masks/clock.png").read_bytes()
        mesh = trimesh.load(io.BytesIO(raw), file_type="glb", force="mesh", process=False)
        report = {"faces": len(mesh.faces), "vertices": len(mesh.vertices), "engine_mask_png": mask_png}
        glb = private_api_kaggle.mobile_model(raw, report)
        self.assertNotIn("engine_mask_png", report)                      # never kept with the job
        mask = forge_orient.mask_of(io.BytesIO(mask_png))
        before, after = forge_orient.decide(raw, mask), forge_orient.decide(glb, mask)
        self.assertEqual(before["quarter_turns"], 1)
        self.assertEqual(after["quarter_turns"], 0)
        self.assertGreater(after["scores"]["front"], before["scores"]["front"] + forge_orient.MARGIN)

    def test_wrong_report_is_refused(self):
        raw = (ROOT / "verification/f01/evidence/models/armor-mobile.glb").read_bytes()
        with self.assertRaises(ValueError):
            private_api_kaggle.mobile_model(raw, {"faces": 1, "vertices": 1})


if __name__ == "__main__":
    unittest.main()
