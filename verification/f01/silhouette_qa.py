"""F01.03 geometry vs image: silhouette agreement between a GLB and the engine's input mask.

For each horizontal view (front +Z, back -Z, right +X, left -X; +Y up) the
mesh is projected orthographically, filled, cropped to its bounding box and
compared with the input alpha (cropped the same way; mirrored for the views
that see the object from behind or from the other side). The best view is
reported with its IoU, so a model that follows the image but faces the wrong
way still scores, and the view name tells F01.04 which way it faces.

Usage: python silhouette_qa.py MODEL.glb MASK.png [--json OUT]   (MASK: alpha or grey)
       python silhouette_qa.py -v                                 (self-tests)
"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image, ImageDraw

# view name -> (horizontal axis index, sign of that axis to the viewer's right, mirror mask)
VIEWS = {"front": (0, 1), "back": (0, -1), "right": (2, -1), "left": (2, 1)}


def silhouette(vertices, faces, view, size=512):
    """Filled orthographic silhouette of the mesh seen from `view` (+Y up)."""
    axis, sign = VIEWS[view]
    xy = np.stack([sign * vertices[:, axis], vertices[:, 1]], axis=1)
    lo, hi = xy.min(0), xy.max(0)
    scale = (size - 1) / max(float((hi - lo).max()), 1e-12)
    p = (xy - lo) * scale
    w, h = int(np.ceil((hi - lo)[0] * scale)) + 1, int(np.ceil((hi - lo)[1] * scale)) + 1
    image = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(image)
    for tri in faces:
        draw.polygon([(float(x), float(h - 1 - y)) for x, y in p[tri]], fill=255)
    return np.asarray(image) > 0


def crop(mask):
    rows, cols = np.nonzero(mask)
    return mask[rows.min():rows.max() + 1, cols.min():cols.max() + 1]


def iou(reference, sil):
    """IoU after scaling the silhouette to the reference's height (aspect kept), centres aligned.

    Stretching both to the same box would make any two rectangles agree; the
    height is the common scale because both images are +Y up.
    """
    ref = crop(reference)
    s = crop(sil)
    width = max(1, int(round(s.shape[1] * ref.shape[0] / s.shape[0])))
    s = np.asarray(Image.fromarray(s.astype(np.uint8) * 255).resize((width, ref.shape[0]), Image.NEAREST)) > 0
    canvas = max(ref.shape[1], s.shape[1])
    a = np.zeros((ref.shape[0], canvas), bool)
    b = np.zeros_like(a)
    a[:, (canvas - ref.shape[1]) // 2:(canvas - ref.shape[1]) // 2 + ref.shape[1]] = ref
    b[:, (canvas - s.shape[1]) // 2:(canvas - s.shape[1]) // 2 + s.shape[1]] = s
    return float((a & b).sum() / (a | b).sum())


def best_view(vertices, faces, mask):
    scores = {view: round(iou(mask, silhouette(vertices, faces, view)), 4) for view in VIEWS}
    view = max(scores, key=scores.get)
    return view, scores


def yaw_silhouette(vertices, faces, degrees, size=512):
    """Front view (+Z camera, +Y up) after turning the mesh by `degrees` about +Y."""
    t = np.radians(degrees)
    turned = vertices.copy()
    turned[:, 0] = vertices[:, 0] * np.cos(t) + vertices[:, 2] * np.sin(t)
    turned[:, 2] = -vertices[:, 0] * np.sin(t) + vertices[:, 2] * np.cos(t)
    return silhouette(turned, faces, "front", size)


def pose_silhouette(vertices, faces, yaw, pitch, size=512):
    """Turn by `yaw` about +Y, then tilt the camera down by `pitch` (a photo taken from above)."""
    t, p = np.radians(yaw), np.radians(pitch)
    x = vertices[:, 0] * np.cos(t) + vertices[:, 2] * np.sin(t)
    z = -vertices[:, 0] * np.sin(t) + vertices[:, 2] * np.cos(t)
    y = vertices[:, 1] * np.cos(p) + z * np.sin(p)        # camera above: the far side rises in the image
    return silhouette(np.stack([x, y, z], axis=1), faces, "front", size)


def best_pose(vertices, faces, mask, pitches=(0, 10, 20, 30, 40), step=10):
    """Coarse yaw x pitch search, then a 5-degree / 5-degree refinement around the best."""
    score = lambda yw, pt: iou(mask, pose_silhouette(vertices, faces, yw % 360, pt))
    grid = {(yw, pt): score(yw, pt) for yw in range(0, 360, step) for pt in pitches}
    (yw, pt) = max(grid, key=grid.get)
    fine = {(y2 % 360, p2): score(y2, p2) for y2 in (yw - 5, yw, yw + 5) for p2 in (pt - 5, pt, pt + 5) if -10 <= p2 <= 50}
    fine.update(grid)
    best = max(fine, key=fine.get)
    return best[0], best[1], round(fine[best], 4)


def best_yaw(vertices, faces, mask, step=5):
    """Best agreement over all yaw angles: geometry vs image independent of which way it faces."""
    scores = {d: iou(mask, yaw_silhouette(vertices, faces, d)) for d in range(0, 360, step)}
    d = max(scores, key=scores.get)
    return d, round(scores[d], 4)


def load(path):
    import trimesh

    mesh = trimesh.load(path, force="mesh", process=False)
    return np.asarray(mesh.vertices, float), np.asarray(mesh.faces)


def mask_of(path):
    image = Image.open(path)
    alpha = image.getchannel("A") if "A" in image.getbands() else image.convert("L")
    return np.asarray(alpha) > 127


class SelfTest(unittest.TestCase):
    def test_pitch_of_a_photo_from_above_is_recovered(self):
        # A flat plate (1 x 0.05 x 1) seen from 30 degrees above: an ellipse-like band, not a line.
        v, f = self.box(1.0, 0.05, 1.0)
        target = pose_silhouette(v, f, 0, 30)
        yaw, pitch, score = best_pose(v, f, target)
        self.assertLessEqual(abs(pitch - 30), 5)
        self.assertGreater(score, 0.95)
        self.assertLess(iou(target, pose_silhouette(v, f, 0, 0)), 0.5)

    def test_yaw_of_a_turned_l_shape_is_recovered(self):
        # A box only changes its aspect with yaw (15 and 30 degrees both look 2:1), so use an
        # asymmetric L: a post on the left and a foot along the bottom, turned by 30 degrees.
        a = self.box(0.4, 2.0, 0.4, centre=(-0.8, 0, 0))
        b = self.box(2.0, 0.4, 0.4, centre=(0, -0.8, 0))
        v = np.vstack([a[0], b[0]])
        f = np.vstack([a[1], b[1] + len(a[0])])
        t = np.radians(-30)
        turned = v.copy()
        turned[:, 0] = v[:, 0] * np.cos(t) + v[:, 2] * np.sin(t)
        turned[:, 2] = -v[:, 0] * np.sin(t) + v[:, 2] * np.cos(t)
        mask = np.zeros((200, 200), bool)
        mask[:, :40] = True
        mask[160:, :] = True
        degrees, score = best_yaw(turned, f, mask)
        self.assertLessEqual(abs(degrees - 30), 5)
        self.assertGreater(score, 0.95)
        self.assertLess(best_view(turned, f, mask)[1]["front"], score)

    def box(self, x, y, z, centre=(0, 0, 0)):
        import trimesh

        mesh = trimesh.creation.box(extents=(x, y, z))
        mesh.apply_translation(centre)
        return np.asarray(mesh.vertices), np.asarray(mesh.faces)

    def test_box_matches_its_own_rectangle(self):
        v, f = self.box(2.0, 1.0, 0.5)
        mask = np.ones((100, 200), bool)
        view, scores = best_view(v, f, mask)
        self.assertGreater(scores["front"], 0.99)             # one pixel of raster rounding at 512 px
        self.assertGreater(scores["back"], 0.99)
        self.assertIn(view, ("front", "back"))

    def test_aspect_ratio_counts(self):
        v, f = self.box(1.0, 1.0, 0.5)                       # square silhouette
        wide = np.ones((100, 200), bool)                     # 2:1 image
        self.assertAlmostEqual(iou(wide, silhouette(v, f, "front")), 0.5, delta=0.005)

    def test_t_shape_hand_derived(self):
        v, f = self.box(2.0, 1.0, 0.5)
        t = np.zeros((100, 200), bool)
        t[50:, :] = True
        t[:50, 50:150] = True                      # area 15000 inside a 20000 rectangle
        self.assertAlmostEqual(iou(t, silhouette(v, f, "front")), 0.75, delta=0.005)

    def test_side_facing_model_is_found_on_its_side(self):
        # An L-shaped object whose image-plane outline lies in the Z-Y plane (it "faces sideways").
        a = self.box(0.4, 2.0, 0.4, centre=(0, 0, -0.8))     # tall post at z = -0.8
        b = self.box(0.4, 0.4, 2.0, centre=(0, -0.8, 0))     # foot along z
        v = np.vstack([a[0], b[0]])
        f = np.vstack([a[1], b[1] + len(a[0])])
        mask = np.zeros((200, 200), bool)
        mask[:, :40] = True                                  # post on the left
        mask[160:, :] = True                                 # foot along the bottom
        view, scores = best_view(v, f, mask)
        self.assertEqual(view, "left")
        self.assertGreater(scores["left"], 0.95)
        self.assertLess(scores["front"], 0.5)


def main():
    model, mask_path = sys.argv[1:3]
    v, f = load(model)
    mask = mask_of(mask_path)
    view, scores = best_view(v, f, mask)
    yaw, yaw_iou = best_yaw(v, f, mask)
    pose_yaw, pose_pitch, pose_iou = best_pose(v, f, mask)
    row = {"model": model, "mask": mask_path, "best_view": view, "best_iou": scores[view], "views": scores,
           "best_yaw_degrees": yaw, "best_yaw_iou": yaw_iou,
           "best_pose": {"yaw": pose_yaw, "pitch": pose_pitch, "iou": pose_iou}}
    print(json.dumps(row))
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(row, indent=1))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and not sys.argv[1].startswith("-"):
        main()
    else:
        unittest.main()
