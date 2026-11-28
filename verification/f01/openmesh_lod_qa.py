"""Regression tests for the permissive OpenMesh mobile LOD (triposg_openmesh_lod.py).

Needs openmesh 1.2.1, trimesh, scipy, vtk; the full-gate case also needs Node
and gltf-validator. Usage: python openmesh_lod_qa.py -v
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import triposg_openmesh_lod as lod  # noqa: E402


def tri(*rows):
    return np.array(rows, dtype=float)


class ExactIntersection(unittest.TestCase):
    def test_cases(self):
        cases = {
            "crossing": (tri([0, 0, 0], [2, 0, 0], [0, 2, 0]), tri([.5, .5, -1], [.5, .5, 1], [1.5, .2, 0]), True),
            "apart": (tri([0, 0, 0], [1, 0, 0], [0, 1, 0]), tri([0, 0, 1], [1, 0, 1], [0, 1, 1]), False),
            "vertex touches face": (tri([0, 0, 0], [2, 0, 0], [0, 2, 0]), tri([.5, .5, 0], [.5, .5, 1], [1, 1, 1]), True),
            "coplanar overlap": (tri([0, 0, 0], [2, 0, 0], [0, 2, 0]), tri([.5, .5, 0], [3, .5, 0], [.5, 3, 0]), True),
            "coplanar apart": (tri([0, 0, 0], [1, 0, 0], [0, 1, 0]), tri([2, 2, 0], [3, 2, 0], [2, 3, 0]), False),
            "near miss 1e-12": (tri([0, 0, 0], [1, 0, 0], [0, 1, 0]), tri([.2, .2, 1e-12], [.8, .1, 1], [.1, .8, 1]), False),
        }
        for name, (a, b, expected) in cases.items():
            with self.subTest(name):
                self.assertIs(lod.exact_intersect(a, b), expected)

    def test_closed_convex_part_never_crosses(self):
        # A convex hull cannot cross itself; VTK's tolerance test alone reported
        # crossings on such sub-voxel specks in the HARD10 chair.
        rng = np.random.default_rng(3)
        speck = trimesh.convex.convex_hull(rng.normal(size=(12, 3)) * np.array([1e-5, 1e-3, 2e-4]))
        self.assertEqual(lod.confirmed_crossings(speck)[0], [])


class ZeroAreaRepair(unittest.TestCase):
    def test_marching_cubes_cap_is_flipped_away_without_topology_change(self):
        # Closed sphere, then the configuration marching cubes leaves behind: a
        # vertex m exactly on edge (u, v) and a zero-area cap triangle (u, v, m).
        sphere = trimesh.creation.icosphere(subdivisions=2)
        faces = [list(f) for f in sphere.faces]
        u, v = faces[0][0], faces[0][1]
        w = faces[0][2]
        f2 = next(i for i, f in enumerate(faces) if i and u in f and v in f)
        m = len(sphere.vertices)
        vertices = np.vstack([sphere.vertices, (sphere.vertices[u] + sphere.vertices[v]) / 2])
        faces[0] = [u, m, w]
        faces.append([m, v, w])
        faces.append([u, v, m])            # the zero-area cap
        mesh = trimesh.Trimesh(vertices, np.array(faces), process=False)
        self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
        self.assertEqual(int((mesh.area_faces <= lod.ZERO_AREA).sum()), 1)
        self.assertIn(f2, range(len(faces)))
        om_mesh = lod.to_openmesh(mesh)
        counts = lod.repair_zero_area(om_mesh, float(np.linalg.norm(mesh.extents)))
        fixed = lod.to_trimesh(om_mesh)
        self.assertEqual((counts["before"], counts["after"]), (1, 0))
        self.assertEqual(counts["nudged"], 0)                  # a pure flip, surface unchanged
        self.assertEqual(fixed.euler_number, mesh.euler_number)
        self.assertTrue(fixed.is_watertight and fixed.is_winding_consistent)
        self.assertAlmostEqual(fixed.area, mesh.area, places=12)


class RawTopology(unittest.TestCase):
    def test_non_manifold_raw_fails_fast_with_reason(self):
        # Two closed boxes glued along one edge: that edge has four faces.
        a = trimesh.creation.box()
        b = trimesh.creation.box()
        b.apply_translation([1.0, 1.0, 0.0])   # shares the vertical corner edge x = y = 0.5
        mesh = trimesh.util.concatenate([a, b])
        mesh.merge_vertices()
        counts = np.bincount(mesh.edges_unique_inverse)
        self.assertGreater(int((counts > 2).sum()), 0)
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "raw.glb"
            mesh.export(source)
            out = Path(temp) / "lod"
            run = subprocess.run([sys.executable, str(HERE / "triposg_openmesh_lod.py"), str(source), str(out)],
                                 capture_output=True, text=True, timeout=120)
            self.assertNotEqual(run.returncode, 0)
            report = json.loads((out / "report.json").read_text())
            self.assertFalse(report["candidate_gate_passed"])
            self.assertIn("non-manifold", report["reason"])
            self.assertFalse((out / "candidate.glb").exists())


class FullGate(unittest.TestCase):
    def test_real_triposg_armor_passes_every_gate(self):
        source = HERE / "evidence/models/armor-mobile.glb"
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "lod"
            run = subprocess.run([sys.executable, str(HERE / "triposg_openmesh_lod.py"), str(source), str(out),
                                  "--budget", "54000"], capture_output=True, text=True)
            report = json.loads((out / "report.json").read_text())
            self.assertEqual(run.returncode, 0, run.stderr[-2000:])
            self.assertTrue(report["candidate_gate_passed"], report["gates"])
            self.assertTrue((out / "candidate.glb").exists())
            self.assertEqual((report["boundary_edges"], report["nonmanifold_edges"], report["zero_area_faces"]), (0, 0, 0))
            self.assertLess(report["surface_samples"]["max_pct"], 0.5)


if __name__ == "__main__":
    unittest.main()
