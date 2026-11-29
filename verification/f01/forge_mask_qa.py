"""Regression for forge_mask.py decisions without model weights.

BiRefNet and SAM2 are replaced by fixed outputs so the HARD10 rules run in
CI with numpy/scipy/Pillow only: soft alpha is never binarised, thin parts
near the subject survive, far specks go, and an occluder is attached only
when it touches both split parts, is not the subject and is not huge.
"""
import contextlib
from pathlib import Path
import sys
import types
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))
from forge_image import ImageRejected
from forge_mask import bridge_occluders, clean_alpha, combine_user_alpha, final_alpha


class FakePredictor:
    masks = None
    calls = []

    def __init__(self, model):
        pass

    def set_image(self, image):
        FakePredictor.calls.append(("image", image.shape))

    def predict(self, point_coords, point_labels, multimask_output):
        FakePredictor.calls.append(("predict", point_coords.copy(), point_labels.copy()))
        return FakePredictor.masks, np.array([0.9, 0.8, 0.7]), None


def install_fakes():
    sam2 = types.ModuleType("sam2")
    build = types.ModuleType("sam2.build_sam")
    build.build_sam2 = lambda *a, **k: object()
    predictor = types.ModuleType("sam2.sam2_image_predictor")
    predictor.SAM2ImagePredictor = FakePredictor
    sys.modules.update({"sam2": sam2, "sam2.build_sam": build, "sam2.sam2_image_predictor": predictor})
    if "torch" not in sys.modules:
        sys.modules["torch"] = types.SimpleNamespace(inference_mode=contextlib.nullcontext)


class MaskTest(unittest.TestCase):
    def test_soft_alpha_thin_parts_and_specks(self):
        alpha = np.zeros((200, 200), np.float32)
        alpha[60:140, 60:140] = 1.0               # body
        alpha[58, 60:140] = 0.3                   # soft feather edge
        alpha[30:56, 100] = 0.8                   # thin feather tip, 2 px from the body
        alpha[190:193, 5:8] = 0.9                 # far speck (9 px)
        alpha[0:20, 180:200] = 0.9                # far but large part (400 px)
        out, stats = clean_alpha(alpha)
        self.assertEqual(out[58, 100], np.float32(0.3))          # not binarised
        self.assertTrue((out[30:56, 100] == np.float32(0.8)).all())  # thin tip kept
        self.assertEqual(out[191, 6], 0)                         # speck removed
        self.assertTrue((out[0:20, 180:200] > 0).all())          # large part kept
        self.assertEqual(stats["removed_components"], 1)
        self.assertEqual(stats["removed_pixels"], 9)

    def test_occluder_bridge_rules(self):
        install_fakes()
        image = Image.new("RGB", (100, 120), "gray")
        alpha = np.zeros((120, 100), np.float32)
        alpha[10:50, 35:65] = 1.0     # torso
        alpha[62:110, 38:62] = 1.0    # legs, split by an occluder at rows 50-62
        table = np.zeros((120, 100), bool)
        table[50:62, 10:90] = True
        background = np.ones((120, 100), bool)
        subject = alpha > 0.5

        FakePredictor.masks = np.stack([background, subject, table])
        FakePredictor.calls = []
        out, info = bridge_occluders(image, alpha, "checkpoint")
        self.assertEqual(info["occluder"], "attached")
        self.assertTrue((out[55, 20:80] == 1).all())
        _, points, labels = FakePredictor.calls[-1]
        self.assertEqual(labels.tolist(), [1, 0, 0])
        self.assertTrue(50 <= points[0][1] <= 62)               # prompt in the gap
        self.assertAlmostEqual(info["occluder_area_ratio"], table.sum() / subject.sum(), places=3)

        FakePredictor.masks = np.stack([background, subject, background])
        out, info = bridge_occluders(image, alpha, "checkpoint")
        self.assertEqual(info["occluder"], "rejected")
        self.assertTrue((out == alpha).all())

        single = np.zeros_like(alpha)
        single[10:110, 35:65] = 1.0
        out, info = bridge_occluders(image, single, "checkpoint")
        self.assertEqual(info["occluder"], "not_needed")


def disc(shape, centre, radius):
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    return ((yy - centre[0]) ** 2 + (xx - centre[1]) ** 2 <= radius ** 2).astype(np.float32)


class UserAlphaTest(unittest.TestCase):
    """F01.02: the uploader's own cut-out is the truth; the model only guards against a framed photo.

    Measured cases these mirror (BiRefNet on the composited upload vs the user's alpha):
    TripoSR hamburger cut-out IoU 0.658 because BiRefNet drops the plate the user kept;
    a photo with its own background pasted on a transparent canvas IoU 0.16-0.26.
    """

    def test_no_or_opaque_alpha_keeps_the_model(self):
        model = disc((100, 100), (50, 50), 20)
        for user in (None, np.full((100, 100), 255, np.uint8), np.full((100, 100), 128, np.uint8)):
            out, info = combine_user_alpha(model, user)
            self.assertTrue((out == model).all())
            self.assertEqual(info["decision"], "none")

    def test_cutout_part_the_model_drops_is_kept(self):
        burger = disc((200, 200), (90, 100), 40)
        plate = np.zeros((200, 200), np.float32)
        plate[125:140, 40:160] = 1.0                       # flat plate under the burger
        user = (np.maximum(burger, plate) * 255).astype(np.uint8)
        out, info = combine_user_alpha(burger, user)       # model sees the burger only
        self.assertEqual(info["decision"], "user")
        self.assertTrue((out[130, 45:155] == 1.0).all())   # plate kept
        self.assertTrue((out == user / 255).all())

    def test_framed_photo_keeps_only_the_object_inside(self):
        user = np.zeros((200, 200), np.uint8)
        user[20:180, 30:170] = 255                         # a photo pasted on transparency
        model = disc((200, 200), (100, 100), 35)           # the object in that photo
        out, info = combine_user_alpha(model, user)
        self.assertEqual(info["decision"], "framed_photo")
        self.assertEqual(out[100, 100], 1.0)
        self.assertEqual(out[25, 35], 0.0)                 # the photo's background is not the object
        self.assertLess(info["iou"], 0.9)
        self.assertGreaterEqual(info["extent"], 0.95)

    def test_rectangular_object_the_model_agrees_with_stays_user(self):
        user = np.zeros((200, 200), np.uint8)
        user[40:160, 50:150] = 255                         # a book cut out straight on
        model = (user / 255).astype(np.float32)
        model[40:44, 50:150] = 0.2                         # the model is a little soft at one edge
        out, info = combine_user_alpha(model, user)
        self.assertEqual(info["decision"], "user")
        self.assertTrue((out == user / 255).all())

    def test_occluder_bridge_cannot_cross_the_users_transparency(self):
        install_fakes()
        user = np.zeros((120, 100), np.uint8)
        user[5:115, 20:80] = 255                           # framed photo region
        model = np.zeros((120, 100), np.float32)
        model[10:50, 35:65] = 1.0
        model[62:110, 38:62] = 1.0                         # subject split by an occluder
        table = np.zeros((120, 100), bool)
        table[50:62, 0:100] = True                         # the occluder runs past the user's region
        FakePredictor.masks = np.stack([np.ones_like(table), model > 0.5, table])
        out, stats = final_alpha(Image.new("RGB", (100, 120), "gray"), user, model, "checkpoint")
        self.assertEqual(stats["user_alpha"]["decision"], "framed_photo")
        self.assertEqual(stats["bridge"]["occluder"], "attached")
        self.assertTrue((out[55, 20:80] == 1).all())       # bridged inside the region
        self.assertTrue((out[55, 0:20] == 0).all() and (out[55, 80:] == 0).all())   # never outside

    def test_user_cutout_is_never_bridged(self):
        install_fakes()
        FakePredictor.calls = []
        user = np.zeros((120, 100), np.uint8)
        user[10:50, 35:65] = 255
        user[62:110, 38:62] = 255                          # the user cut two parts on purpose
        out, stats = final_alpha(Image.new("RGB", (100, 120), "gray"), user, user / 255, "checkpoint")
        self.assertEqual(stats["user_alpha"]["decision"], "user")
        self.assertNotIn("bridge", stats)
        self.assertEqual(FakePredictor.calls, [])
        self.assertTrue((out == user / 255).all())

    def test_transparent_user_pixels_never_become_object(self):
        user = np.zeros((200, 200), np.uint8)
        user[20:180, 30:170] = 255
        model = np.ones((200, 200), np.float32)            # e.g. an occluder bridge over everything
        out, _ = combine_user_alpha(model, user)
        self.assertEqual(float(out[5, 5]), 0.0)
        self.assertTrue((out <= user / 255 + 1e-6).all())



class SheetGuard(unittest.TestCase):
    """F01.10 drawing (Murillo, MET CC0): BiRefNet chose the whole mounted sheet (94.2 % of the
    image, 97.1 % of its box) and TripoSG made a flat slab with holes. Real subjects measured:
    HARD10 + F01.10 masks cover at most 63 % and fill at most 69 % of their box."""

    def test_whole_sheet_prediction_is_refused_with_a_reason(self):
        image = np.full((300, 220, 3), 200, np.uint8)
        sheet = np.zeros((300, 220), np.float32)
        sheet[6:296, 5:216] = 1.0                           # paper inside a thin mount
        with self.assertRaises(ImageRejected) as caught:
            final_alpha(image, None, sheet)
        self.assertEqual(caught.exception.code, "no_subject")
        self.assertIn("saydam PNG", caught.exception.message)

    def test_real_subjects_pass(self):
        image = np.full((300, 300, 3), 200, np.uint8)
        alpha, _ = final_alpha(image, None, disc((300, 300), (150, 150), 120))   # large round object, 50 % of image
        self.assertGreater(float(alpha.mean()), 0.4)

    def test_the_users_own_cut_out_is_never_refused(self):
        image = np.full((300, 220, 3), 200, np.uint8)
        sheet = np.zeros((300, 220), np.float32)
        sheet[6:296, 5:216] = 1.0
        user = (sheet * 255).astype(np.uint8)              # the uploader cut out a rectangular card on purpose
        alpha, info = final_alpha(image, user, sheet)
        self.assertEqual(info["user_alpha"]["decision"], "user")


if __name__ == "__main__":
    unittest.main()
