"""Contact sheet for pose_rig.py output: the source photo with its keypoints, the rest pose with the
skeleton (front and side) and the skinned mesh at the peak of every clip (front and side).
Usage: python pose_rig_views.py OUT_DIR SOURCE.jpg KEYPOINTS.json SHEET.jpg
"""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'studio/cloud-ai'))
import pose_rig  # noqa: E402

FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15)
T = 300
COCO_EDGES = [(5, 7), (7, 9), (6, 8), (8, 10), (5, 6), (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]


def view(v, faces, colours, yaw, joints=None, frame=None):
    """Painter's-algorithm orthographic render looking from +z rotated by `yaw` degrees about y."""
    a = np.deg2rad(yaw)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    p = v @ R.T
    lo, hi = frame if frame is not None else (v.min(0), v.max(0))
    span = max(np.ptp(np.r_[lo[None], hi[None]], axis=0)) * 1.08
    centre = (lo + hi) / 2 @ R.T
    xy = np.column_stack((T / 2 + (p[:, 0] - centre[0]) / span * T, T / 2 - (p[:, 1] - centre[1]) / span * T))
    n = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    front = n[:, 2] > 0
    order = np.argsort(p[faces, 2].mean(1))
    light = np.clip(n @ np.array([.3, .5, .81]), 0, 1) * .7 + .3
    base = colours[faces].mean(1)[:, :3] if colours is not None and len(colours) else np.full((len(faces), 3), .75)
    img = Image.new('RGB', (T, T), (30, 34, 42))
    d = ImageDraw.Draw(img)
    for f in order:
        if not front[f]:
            continue
        c = tuple(int(x) for x in np.clip(base[f] * light[f] * 255, 0, 255))
        d.polygon([tuple(xy[i]) for i in faces[f]], fill=c)
    if joints is not None:
        q = joints @ R.T
        jxy = np.column_stack((T / 2 + (q[:, 0] - centre[0]) / span * T, T / 2 - (q[:, 1] - centre[1]) / span * T))
        for j, pa in enumerate(pose_rig.PARENT[:22]):
            if pa >= 0:
                d.line([tuple(jxy[pa]), tuple(jxy[j])], fill=(255, 210, 40), width=2)
        for j in range(22):
            colour = (80, 200, 255) if '.L' in pose_rig.NAMES[j] else (255, 90, 90) if '.R' in pose_rig.NAMES[j] else (255, 255, 255)
            d.ellipse([jxy[j][0] - 3, jxy[j][1] - 3, jxy[j][0] + 3, jxy[j][1] + 3], fill=colour)
    return img


def main(out_dir, source, keypoints, sheet):
    data = np.load(Path(out_dir) / 'poses.npz')
    v, faces, P = data['vertices'], data['faces'], data['joints']
    colours = data['colours'] if len(data['colours']) else None
    poses = [data[k] for k in data.files if k.split('_')[-1].isdigit()]
    frame = (np.min([p.min(0) for p in poses + [v]], 0), np.max([p.max(0) for p in poses + [v]], 0))
    photo = Image.open(source).convert('RGB')
    kp = np.array(json.loads(Path(keypoints).read_text())['keypoints'])
    d = ImageDraw.Draw(photo)
    w = max(photo.size) / 300
    for a, b in COCO_EDGES:
        d.line([tuple(kp[a, :2]), tuple(kp[b, :2])], fill=(255, 210, 40), width=int(3 * w))
    for x, y, s in kp:
        d.ellipse([x - 4 * w, y - 4 * w, x + 4 * w, y + 4 * w], fill=(80, 255, 120) if s >= .35 else (255, 60, 60))
    photo.thumbnail((T, T))
    tiles = [('Kaynak + RTMPose', photo), ('Dinlenme önden', view(v, faces, colours, 0, P)),
             ('Dinlenme yandan', view(v, faces, colours, 90, P))]
    names = {7: 'tepe', 15: 'orta', 30: 'son'}
    for clip, key in (('idle', 7), ('walk', 7), ('walk', 15), ('attack', 15), ('hurt', 15), ('death', 30)):
        sv = data[f'{clip}_{key}']
        tiles.append((f'{clip} {names[key]} önden', view(sv, faces, colours, 0, frame=frame)))
        tiles.append((f'{clip} {names[key]} yandan', view(sv, faces, colours, 90, frame=frame)))
    cols = 5
    rows = (len(tiles) + cols - 1) // cols
    out = Image.new('RGB', (cols * (T + 6) + 6, rows * (T + 28) + 6), (18, 20, 26))
    draw = ImageDraw.Draw(out)
    for i, (label, im) in enumerate(tiles):
        x, y = 6 + (i % cols) * (T + 6), 6 + (i // cols) * (T + 28)
        draw.text((x, y), label, fill=(230, 236, 243), font=FONT)
        out.paste(im, (x + (T - im.width) // 2, y + 22))
    out.save(sheet, quality=86, optimize=True)
    print(sheet, out.size)


if __name__ == '__main__':
    main(*sys.argv[1:5])
