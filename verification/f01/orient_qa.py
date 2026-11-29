"""F01.04 orientation: the photographed side of the model faces the editor's front view.

Real HARD10 models with their engine masks. The clock (TripoSG put its dial
on the left side) must be turned; symmetric or already-correct models must
not move. Rotations are exact quarter turns, so four of them give back the
original bytes, and the turned GLB passes the Khronos validator.
Usage: python orient_qa.py -v   (needs trimesh, Pillow, NumPy; Node + gltf-validator for the last test)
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
import forge_orient  # noqa: E402

MODELS = HERE / "evidence/models"
MASKS = HERE / "evidence/masks"


def mask(name):
    return np.asarray(Image.open(MASKS / f"{name}.png").convert("L")) > 127


class QuarterTurns(unittest.TestCase):
    def test_four_quarter_turns_give_back_the_same_geometry(self):
        # Catches any precision loss in the turn (a float rotation would drift).
        raw = (MODELS / "clock-mobile.glb").read_bytes()
        data = raw
        for _ in range(4):
            data = forge_orient.turn_glb(data, 1)
        for name in ("POSITION", "NORMAL"):
            np.testing.assert_array_equal(forge_orient.read_attribute(data, name), forge_orient.read_attribute(raw, name))
        np.testing.assert_array_equal(forge_orient.read_indices(data), forge_orient.read_indices(raw))
        self.assertEqual(forge_orient.position_bounds(data), forge_orient.position_bounds(raw))

    def test_one_turn_moves_x_to_z_exactly(self):
        raw = (MODELS / "armor-mobile.glb").read_bytes()
        before = forge_orient.read_attribute(raw, "POSITION")
        after = forge_orient.read_attribute(forge_orient.turn_glb(raw, 1), "POSITION")
        # Quarter turn about +Y (seen from above, counter-clockwise): (x, y, z) -> (z, y, -x)
        np.testing.assert_array_equal(after, np.stack([before[:, 2], before[:, 1], -before[:, 0]], axis=1))


class CameraPitch(unittest.TestCase):
    def test_camera_above_sees_the_floor_in_front_of_a_wall(self):
        # Wall 2 wide x 2 high at the back (z = -1) on a floor reaching the camera (z -1..1).
        # From 30 degrees above, far points rise: wall base at y' = sin30 = 0.5, top 2cos30 + 0.5,
        # floor front edge at -0.5, so the silhouette is a 2 x 2.732 rectangle (hand-derived).
        # A camera below would hide the floor behind the wall (2 x 1.732).
        import trimesh
        wall = trimesh.creation.box(extents=(2, 2, 0.02))
        wall.apply_translation((0, 1, -1))
        floor = trimesh.creation.box(extents=(2, 0.02, 2))
        mesh = trimesh.util.concatenate([wall, floor])
        sil = forge_orient.silhouette(forge_orient.posed(np.asarray(mesh.vertices), 0, 30), np.asarray(mesh.faces))
        self.assertAlmostEqual(sil.shape[0] / sil.shape[1], 2.732 / 2, delta=0.02)


class Decision(unittest.TestCase):
    def test_side_facing_clock_is_turned_to_the_front(self):
        decision = forge_orient.decide((MODELS / "clock-mobile.glb").read_bytes(), mask("clock"))
        self.assertNotEqual(decision["quarter_turns"], 0)
        scores = decision["scores"]
        self.assertGreaterEqual(scores[decision["chosen"]] - scores["front"], forge_orient.MARGIN)

    def test_models_already_facing_front_stay(self):
        # chair: a pitch-sign bug once turned it 180 degrees; the five views show its front is right.
        for name in ("armor", "market", "portal", "chair", "bicycle", "cafe", "peacock", "dragon"):
            with self.subTest(name):
                decision = forge_orient.decide((MODELS / f"{name}-mobile.glb").read_bytes(), mask(name))
                self.assertEqual(decision["quarter_turns"], 0, decision)

    def test_decision_reports_the_camera_pitch_of_the_photographed_side(self):
        # F01.08 projects the photo with this pitch; the HARD10 chair photo is taken from well above.
        decision = forge_orient.decide((MODELS / "chair-mobile.glb").read_bytes(), mask("chair"))
        self.assertIn(decision["pitch"], forge_orient.PITCHES)
        self.assertGreaterEqual(decision["pitch"], 20)

    def test_symmetric_model_is_not_turned_on_a_tie(self):
        decision = forge_orient.decide((MODELS / "hamburger-cutout-mobile.glb").read_bytes(), mask("hamburger"))
        self.assertEqual(decision["quarter_turns"], 0, decision)

    def test_turned_clock_now_matches_from_the_front(self):
        raw = (MODELS / "clock-mobile.glb").read_bytes()
        decision = forge_orient.decide(raw, mask("clock"))
        turned = forge_orient.turn_glb(raw, decision["quarter_turns"])
        again = forge_orient.decide(turned, mask("clock"))
        self.assertEqual(again["quarter_turns"], 0)
        self.assertAlmostEqual(again["scores"]["front"], decision["scores"][decision["chosen"]], delta=0.01)


class Khronos(unittest.TestCase):
    def test_turned_glb_is_valid(self):
        raw = (MODELS / "clock-mobile.glb").read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "turned.glb"
            out.write_bytes(forge_orient.turn_glb(raw, 1))
            run = subprocess.run(["node", str(HERE / "khronos_check.mjs"), str(out)], capture_output=True, text=True)
            row = json.loads(run.stdout.strip().splitlines()[-1])
            self.assertEqual((row["errors"], row["warnings"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
