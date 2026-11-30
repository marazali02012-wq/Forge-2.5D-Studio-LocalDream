"""pose_rig.py: joints from photo keypoints, surface skinning, five clips, humanoid-only gate.

The synthetic figure is a union of capsules (torso, head, arms, legs) built for the test; the real
evidence is the child model (verification/f01/evidence/f01-15-pose-rig-child.jpg). These tests pin
the behaviour that matters: an arm held in front of the chest gets the arm's depth (the first solid,
not the chest behind it), a missing joint inside the silhouette is refused or mirrored, a quadruped or
lying figure is refused, the rest pose is exact, and every clip stays under the stretch limit.
"""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'studio/cloud-ai'))
import pose_rig  # noqa: E402


def figure():
    """Standing capsule figure, 2 units tall, front +z; the right forearm crosses in front of the chest.

    The capsules stay separate closed parts (overlapping at the joints), so no boolean engine is needed.
    """
    import trimesh
    parts = []

    def capsule(a, b, r):
        a, b = np.array(a, float), np.array(b, float)
        c = trimesh.creation.capsule(height=np.linalg.norm(b - a), radius=r, count=[12, 12])
        z = (b - a) / np.linalg.norm(b - a)
        c.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], z))
        c.apply_translation((a + b) / 2)
        parts.append(c)
    capsule([0, -.05, 0], [0, .6, 0], .2)               # torso
    capsule([0, .78, 0], [0, .9, 0], .12)               # head
    capsule([.25, .55, 0], [.45, .15, 0], .06)          # left arm hanging
    capsule([-.25, .55, 0], [-.3, .25, .1], .06)        # right upper arm
    capsule([-.3, .25, .1], [0, .3, .32], .06)          # right forearm in front of the chest
    for x in (.1, -.1):
        capsule([x, -.1, 0], [x, -.55, 0], .07)
        capsule([x, -.55, 0], [x, -1.0, 0], .06)
    mesh = trimesh.util.concatenate(parts)            # separate closed parts; no boolean engine needed
    return np.asarray(mesh.vertices), np.asarray(mesh.faces)


def to_pixels(points, vertices, mask_shape=(400, 400)):
    lo, hi = vertices[:, :2].min(0), vertices[:, :2].max(0)
    scale = (mask_shape[0] - 40) / (hi[1] - lo[1])
    mask = np.zeros(mask_shape, bool)
    mask[20:mask_shape[0] - 20, 100:300] = True                  # only its bounding rows/cols matter
    cx = (100 + 300) / 2
    px = [[cx + (p[0] - (lo[0] + hi[0]) / 2) * scale, 20 + (hi[1] - p[1]) * scale] for p in points]
    return np.array(px), mask


COCO = {0: [0, .85, .1], 5: [.25, .55, 0], 6: [-.25, .55, 0], 7: [.35, .35, 0], 8: [-.3, .25, .1],
        9: [.44, .17, 0], 10: [-.05, .3, .3], 11: [.1, -.1, 0], 12: [-.1, -.1, 0], 13: [.1, -.55, 0],
        14: [-.1, -.55, 0], 15: [.1, -.95, 0], 16: [-.1, -.95, 0]}


def keypoints(vertices, overrides=None, score=.9):
    pts = {**COCO, **(overrides or {})}
    px, mask = to_pixels([pts.get(i, [0, 0, 0]) for i in range(17)], vertices)
    kp = np.c_[px, np.full(17, score)]
    for i in range(17):
        if i not in pts:
            kp[i, 2] = 0
    return kp, mask


class PoseRig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v, cls.f = figure()

    def test_arm_in_front_of_the_chest_takes_the_arm_depth(self):
        kp, mask = keypoints(self.v)
        lifted = pose_rig.lift(self.v, self.f, mask, kp)
        wrist = lifted[10]
        self.assertEqual(wrist['status'], 'front_solid')
        self.assertGreaterEqual(wrist['surface_hits'], 4)            # forearm + chest behind it
        self.assertAlmostEqual(wrist['position'][2], .3, delta=.06)   # the forearm, not the chest (z~0)

    def test_rest_pose_is_exact_and_clips_stay_under_the_stretch_limit(self):
        kp, mask = keypoints(self.v)
        with tempfile.TemporaryDirectory() as out:
            report = pose_rig.rig_arrays(self.v, self.f, None, mask, kp, out)
            self.assertLess(report['rest_error'], 1e-5)
            self.assertEqual(sorted(report['clips']), sorted(n for n, _ in pose_rig.CLIPS))
            for clip in report['clips'].values():
                self.assertTrue(clip['accepted'])
                self.assertLess(clip['p99_edge_ratio_max'], pose_rig.MAX_STRAIN)
            self.assertTrue((Path(out) / 'rigged.glb').stat().st_size > 1000)

    def test_rejected_or_missing_clip_never_publishes_a_glb(self):
        kp, mask = keypoints(self.v)
        # Deliberately inject a failed quality result; these are negative tests,
        # not claimed real model/animation evidence.
        clips = {name: {'report': {'accepted': True}, 'frames': {}} for name, _ in pose_rig.CLIPS}
        for case in ('rejected', 'missing'):
            candidate = {name: {'report': dict(c['report']), 'frames': {}}
                         for name, c in clips.items()}
            if case == 'rejected':
                candidate['death']['report']['accepted'] = False
            else:
                del candidate['walk']
            with self.subTest(case=case), tempfile.TemporaryDirectory() as out:
                delivery = Path(out) / 'rigged.glb'
                delivery.write_bytes(b'previous successful delivery')
                with patch.object(pose_rig, 'animate', return_value=candidate), \
                     patch.object(pose_rig, 'write_glb') as writer:
                    report = pose_rig.rig_arrays(self.v, self.f, None, mask, kp, out)
                self.assertFalse(report['accepted'])
                self.assertFalse(delivery.exists())
                self.assertTrue((Path(out) / 'report.json').exists())
                writer.assert_not_called()

    def test_failed_new_input_invalidates_previous_delivery(self):
        with tempfile.TemporaryDirectory() as out:
            delivery = Path(out) / 'rigged.glb'
            delivery.write_bytes(b'previous successful delivery')
            with patch.object(pose_rig, 'read_model', side_effect=ValueError('invalid input')):
                with self.assertRaisesRegex(ValueError, 'invalid input'):
                    pose_rig.rig('bad.glb', None, None, out)
            self.assertFalse(delivery.exists())

    def test_cli_returns_failure_for_rejected_quality_report(self):
        from PIL import Image
        import json
        with tempfile.TemporaryDirectory() as out:
            mask = Path(out) / 'mask.png'
            Image.new('L', (4, 4), 255).save(mask)
            points = Path(out) / 'points.json'
            points.write_text(json.dumps({'keypoints': []}))
            with patch.object(pose_rig, 'rig', return_value={
                    'accepted': False, 'rest_error': 0.0, 'clips': {}}):
                with self.assertRaises(SystemExit) as error:
                    pose_rig.main(['bad.glb', str(mask), str(points), out])
            self.assertEqual(error.exception.code, 3)

    def test_left_leg_weights_stay_on_the_left_leg(self):
        kp, mask = keypoints(self.v)
        lifted = pose_rig.lift(self.v, self.f, mask, kp)
        P = pose_rig.joints_from_pose(self.v, lifted)
        ids, wt = pose_rig.weights(self.v, self.f, P)
        shin_left = (np.isin(ids, [15, 16, 17]) * wt).sum(1)
        right_shin = (self.v[:, 0] < -.05) & (self.v[:, 1] < -.6)
        self.assertLess(shin_left[right_shin].max(), .05)

    def test_quadruped_or_lying_keypoints_are_refused(self):
        # Shoulders and hips at the same height, legs hanging below both: a four-legged animal.
        lying = {5: [.5, .2, 0], 6: [.5, .1, 0], 11: [-.5, .2, 0], 12: [-.5, .1, 0], 13: [-.5, -.5, 0],
                 14: [-.45, -.5, 0], 15: [-.5, -.95, 0], 16: [-.45, -.95, 0]}
        kp, mask = keypoints(self.v, lying)
        lifted = pose_rig.lift(self.v, self.f, mask, kp)
        for r in lifted:                     # place every point regardless of the capsule silhouette
            if r['position'] is None:
                r['position'] = [0, 0, 0]
        for i, p in lying.items():
            lifted[i]['position'] = p
            lifted[i].pop('solids', None)
        with self.assertRaises(pose_rig.NotRiggable):
            pose_rig.joints_from_pose(self.v, lifted)

    def test_missing_legs_are_refused_not_guessed(self):
        kp, mask = keypoints(self.v)
        kp[[13, 14], 2] = .1
        lifted = pose_rig.lift(self.v, self.f, mask, kp)
        with self.assertRaisesRegex(pose_rig.NotRiggable, 'missing'):
            pose_rig.joints_from_pose(self.v, lifted)


if __name__ == '__main__':
    unittest.main()
