"""Pose-guided 26-joint rig for humanoid Forge models (user list items 15-22).

The older cross-section rig (rig_adaptive.py) looks for separated arm and leg bands and refuses
any figure that is not standing in an A/T pose. This rig takes the joints from the photograph
instead: RTMPose (rtmlib, Apache-2.0) finds the 17 COCO body keypoints, each keypoint is carried
onto the model along the same orthographic camera that produced the model (pose_lift.py), and the
joint is put in the middle of the solid the camera saw first (a visible keypoint lies on the
front-most surface; an arm held in front of the chest gives four surface hits, of which the first
two belong to the arm).

Skinning follows the surface: each bone's weights spread from the vertices nearest the bone along
mesh edges (Dijkstra), so an arm that touches the chest only in projection does not drag it.
Five clips (idle, walk, attack, hurt, death) are written as real glTF animations and every frame is
checked for stretching (99th percentile edge-length ratio < 1.5), floor contact and motion.

The rig is only made for humanoid figures: without confident shoulders, hips, knees and ankles the
model is refused with a reason (static objects never get a forced skeleton).

CLI: python pose_rig.py MODEL.glb MASK.png KEYPOINTS.json OUT_DIR [--pitch DEG]
     KEYPOINTS.json: {"keypoints": [[x, y, score] x 17]} in the source image's pixels
     (the engine mask has the same size as the source image).
"""
import json
from pathlib import Path
import struct
import sys
import tempfile

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import dijkstra
from scipy.spatial.transform import Rotation

NAMES = ['root', 'hips', 'spine', 'chest', 'neck', 'head', 'shoulder.L', 'upperarm.L', 'forearm.L', 'hand.L',
         'shoulder.R', 'upperarm.R', 'forearm.R', 'hand.R', 'thigh.L', 'shin.L', 'foot.L', 'toe.L', 'thigh.R',
         'shin.R', 'foot.R', 'toe.R', 'weapon', 'cape.1', 'cape.2', 'shield']
PARENT = [-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 1, 14, 15, 16, 1, 18, 19, 20, 13, 3, 23, 9]
DEFORM = range(1, 22)
# COCO-17 keypoint indices.
NOSE, EYES, EARS = 0, (1, 2), (3, 4)
SH_L, SH_R, EL_L, EL_R, WR_L, WR_R = 5, 6, 7, 8, 9, 10
HIP_L, HIP_R, KN_L, KN_R, AN_L, AN_R = 11, 12, 13, 14, 15, 16
REQUIRED = (SH_L, SH_R, HIP_L, HIP_R, KN_L, KN_R, AN_L, AN_R)
CLIPS = [('idle', 1.6), ('walk', .9), ('attack', .8), ('hurt', .5), ('death', 1.4)]
MAX_STRAIN = 1.5


class NotRiggable(ValueError):
    """The model is not a humanoid this rig can serve (reason in the message)."""


# ----------------------------------------------------------------------------- projection
def camera(vertices, mask, pitch=0.):
    """Pixel coordinates of every vertex and the inverse mapping (same convention as pose_lift)."""
    p = np.deg2rad(pitch)
    posed = vertices.copy()
    posed[:, 1] = vertices[:, 1] * np.cos(p) - vertices[:, 2] * np.sin(p)
    lo, hi = posed[:, :2].min(0), posed[:, :2].max(0)
    rows, cols = np.nonzero(mask)
    scale = (rows.max() - rows.min() + 1) / (hi[1] - lo[1])
    cx = (cols.min() + cols.max() + 1) / 2
    pixels = np.column_stack((cx + (posed[:, 0] - (lo[0] + hi[0]) / 2) * scale,
                              rows.min() + (hi[1] - posed[:, 1]) * scale))

    def world(x, y, depth):
        wx = (x - cx) / scale + (lo[0] + hi[0]) / 2
        wy = (hi[1] - (y - rows.min()) / scale + depth * np.sin(p)) / np.cos(p)
        return np.array([wx, wy, depth])
    return posed, pixels, world


def front_depths(posed, pixels, faces, point):
    """Sorted depths (front first, +z faces the camera) where the camera ray through `point` meets the surface."""
    tri = pixels[faces]
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    u, w = b - a, c - a
    det = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
    valid = np.abs(det) > 1e-10
    safe = np.where(valid, det, 1.)
    d = point - a
    s = (d[:, 0] * w[:, 1] - d[:, 1] * w[:, 0]) / safe
    t = (u[:, 0] * d[:, 1] - u[:, 1] * d[:, 0]) / safe
    hits = valid & (s >= -1e-8) & (t >= -1e-8) & (s + t <= 1 + 1e-8)
    z = posed[faces[hits], 2]
    z = np.sort(z[:, 0] * (1 - s[hits] - t[hits]) + z[:, 1] * s[hits] + z[:, 2] * t[hits])[::-1]
    eps = max(np.ptp(posed, axis=0).max() * 1e-6, 1e-12)
    return z[np.r_[True, np.abs(np.diff(z)) > eps]] if len(z) else z


def lift(vertices, faces, mask, keypoints, pitch=0., min_score=.35):
    """3D joint for each keypoint: middle of the first solid the camera meets, or None with a reason."""
    posed, pixels, world = camera(vertices, mask, pitch)
    height = np.ptp(pixels[:, 1])
    out = []
    for x, y, score in keypoints:
        row = {'score': float(score), 'position': None}
        out.append(row)
        if score < min_score:
            row['status'] = 'low_confidence'
            continue
        point = np.array([x, y], float)
        depths = front_depths(posed, pixels, faces, point)
        if len(depths) < 2:
            # The mask and the model's silhouette differ by a few pixels at thin parts: move to the
            # nearest point within 2% of the figure's height where the ray crosses a solid.
            radius = .02 * height
            step = max(radius / 8, 1.)
            grid = np.mgrid[-radius:radius + step:step, -radius:radius + step:step].reshape(2, -1).T
            grid = grid[np.linalg.norm(grid, axis=1) <= radius]
            for offset in grid[np.argsort(np.linalg.norm(grid, axis=1))]:
                depths = front_depths(posed, pixels, faces, point + offset)
                if len(depths) >= 2:
                    point = point + offset
                    row['snapped_px'] = float(np.linalg.norm(offset))
                    break
            else:
                row['status'] = 'off_model'
                continue
        pairs = depths[:len(depths) // 2 * 2].reshape(-1, 2)
        depth = float(pairs[0].mean())
        row.update(status='front_solid', position=world(*point, depth).tolist(),
                   thickness=float(pairs[0, 0] - pairs[0, 1]), surface_hits=int(len(depths)),
                   solids=[world(*point, float(d)).tolist() for d in pairs.mean(1)])
    return out


def settle_chain(lifted, chain):
    """Along a limb, keep the front-most solid that the bone can reach from its parent.

    The front-most solid is right for a visible joint, but a thin limb may be missing from the
    model where the photo shows it (its ray then meets the body behind). A limb segment cannot
    leave the image plane by more than its own projected length without foreshortening that the
    detector would not report, so a depth jump larger than the projected length is clamped.
    """
    for parent, child in zip(chain, chain[1:]):
        a, b = lifted[parent], lifted[child]
        if a['position'] is None or b['position'] is None:
            continue
        pa = np.array(a['position'])
        options = [np.array(x) for x in b.get('solids', [b['position']])]
        planar = np.linalg.norm((options[0] - pa)[:2])
        fitting = [q for q in options if abs(q[2] - pa[2]) <= planar]    # front-most first
        if fitting:
            best = fitting[0]
        else:
            best = options[0].copy()
            best[2] = pa[2] + np.sign(best[2] - pa[2]) * planar
            b['status'] = 'depth_clamped'
        b['position'] = best.tolist()


# ----------------------------------------------------------------------------- joints
def joints_from_pose(vertices, lifted):
    """26 joint positions (rest pose, model frame) from lifted COCO keypoints."""
    for chain in ((SH_L, EL_L, WR_L), (SH_R, EL_R, WR_R), (HIP_L, KN_L, AN_L), (HIP_R, KN_R, AN_R)):
        settle_chain(lifted, chain)
    pos = {i: np.array(r['position']) for i, r in enumerate(lifted) if r['position'] is not None}
    missing = [i for i in REQUIRED if i not in pos]
    if missing:
        raise NotRiggable(f'humanoid pose not found: keypoints {missing} missing or off the model')
    h = np.ptp(vertices[:, 1])
    ground = vertices[:, 1].min()
    hips = (pos[HIP_L] + pos[HIP_R]) / 2
    shoulders = (pos[SH_L] + pos[SH_R]) / 2
    torso = shoulders[1] - hips[1]
    upright = torso >= .12 * h and abs(shoulders[0] - hips[0]) <= np.tan(np.deg2rad(35)) * torso
    for sh, hp, kn, an in ((SH_L, HIP_L, KN_L, AN_L), (SH_R, HIP_R, KN_R, AN_R)):
        upright &= pos[sh][1] > pos[hp][1] + .08 * h > pos[kn][1] + .08 * h > pos[an][1] + .08 * h
    if not upright:
        raise NotRiggable('keypoints do not form an upright humanoid (shoulder > hip > knee > ankle, '
                          'torso within 35 degrees of vertical)')
    # Arms: a missing elbow or wrist is mirrored from the other side about the body's midline.
    centre_x = hips[0]
    for joint, other in ((EL_L, EL_R), (EL_R, EL_L), (WR_L, WR_R), (WR_R, WR_L)):
        if joint not in pos:
            if other not in pos:
                raise NotRiggable('neither arm could be placed on the model')
            mirrored = pos[other].copy()
            mirrored[0] = 2 * centre_x - mirrored[0]
            pos[joint] = mirrored
    top = vertices[:, 1].max()
    P = np.zeros((26, 3))
    P[1] = hips
    P[0] = [hips[0], ground, hips[2]]
    neck = shoulders + [0, .04 * h, 0]
    P[2] = hips + (neck - hips) * .25
    P[3] = hips + (neck - hips) * .65
    P[4] = neck
    P[5] = [neck[0], min(neck[1] + .05 * h, top - .02 * h), neck[2]]
    for base, sh, el, wr in ((6, SH_L, EL_L, WR_L), (10, SH_R, EL_R, WR_R)):
        P[base] = [P[3][0] + (pos[sh][0] - P[3][0]) * .25, pos[sh][1], P[3][2]]
        P[base + 1], P[base + 2], P[base + 3] = pos[sh], pos[el], pos[wr]
    for base, hp, kn, an in ((14, HIP_L, KN_L, AN_L), (18, HIP_R, KN_R, AN_R)):
        P[base], P[base + 1], P[base + 2] = pos[hp], pos[kn], pos[an]
        P[base + 3] = [pos[an][0], ground + .02 * h, pos[an][2] + .04 * h]
    P[22] = P[13] + [0, -.04 * h, 0]
    P[23] = P[3] + [0, 0, -.05 * h]
    P[24] = P[1] + [0, 0, -.05 * h]
    P[25] = P[9] + [0, -.04 * h, 0]
    return P


def bone_end(P, j, top):
    children = [k for k in DEFORM if PARENT[k] == j]
    if j == 5:
        return np.array([P[5][0], top, P[5][2]])
    if j in (9, 13):                                    # hands continue past the wrist
        return P[j] + (P[j] - P[j - 1]) * .35
    if children:
        return P[children[0]]
    return P[j] + (P[j] - P[PARENT[j]]) * .3


# ----------------------------------------------------------------------------- skinning
def segment_distance(v, a, b):
    d = b - a
    t = np.clip((v - a) @ d / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(v - a - t[:, None] * d, axis=1)


def weights(vertices, faces, P):
    """Up to four influences per vertex, spread along the surface from each bone."""
    v = vertices
    h = np.ptp(v[:, 1])
    top = v[:, 1].max()
    edges = np.concatenate((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]))
    length = np.linalg.norm(v[edges[:, 0]] - v[edges[:, 1]], axis=1) + 1e-12
    graph = coo_matrix((length, (edges[:, 0], edges[:, 1])), shape=(len(v), len(v))).tocsr()
    graph = graph.maximum(graph.T)
    G = np.full((len(v), 26), np.inf)
    for j in DEFORM:
        e = segment_distance(v, P[j], bone_end(P, j, top))
        seeds = np.flatnonzero(e <= e.min() + .012 * h)
        g = dijkstra(graph, directed=False, indices=seeds, min_only=True, limit=.6 * h)
        # Geodesic from the bone's nearest skin plus the bone's own reach to that skin.
        G[:, j] = g + e.min()
    best = G.min(1)
    if not np.isfinite(best).all():
        # Islands the bones never reach (loose accessories): nearest bone in space.
        far = ~np.isfinite(best)
        euclid = np.stack([segment_distance(v[far], P[j], bone_end(P, j, top)) if j else np.full(far.sum(), np.inf)
                           for j in range(22)], 1)
        G[np.flatnonzero(far)[:, None], np.arange(22)[None]] = euclid
        best = G.min(1)
    W = np.exp(-np.minimum((G - best[:, None]) / (.025 * h), 60))
    W[~np.isfinite(G)] = 0
    W /= W.sum(1, keepdims=True)
    adjacency = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(len(v), len(v))).tocsr()
    adjacency = adjacency.maximum(adjacency.T)
    adjacency = diags(1 / np.maximum(np.asarray(adjacency.sum(1)).ravel(), 1)) @ adjacency
    for _ in range(10):
        W = .6 * W + .4 * (adjacency @ W)
        W /= W.sum(1, keepdims=True)
    ids = np.argsort(-W, axis=1)[:, :4]
    wt = np.take_along_axis(W, ids, axis=1)
    wt /= wt.sum(1, keepdims=True)
    return np.where(wt > 0, ids, 0).astype('u2'), wt.astype('f4')


def skin(v, P, ids, wt, q, translation=None):
    R = Rotation.from_quat(q).as_matrix()
    A = np.zeros((26, 3, 3))
    T = np.zeros((26, 3))
    for j, pa in enumerate(PARENT):
        local = P[j] - (P[pa] if pa >= 0 else 0)
        if j == 0 and translation is not None:
            local = local + translation
        A[j] = R[j] if pa < 0 else A[pa] @ R[j]
        T[j] = local if pa < 0 else T[pa] + A[pa] @ local
    return sum(wt[:, k, None] * (np.einsum('nij,nj->ni', A[ids[:, k]], v - P[ids[:, k]]) + T[ids[:, k]])
               for k in range(4))


def pose_angles(clip, f):
    x, pulse = np.sin(f * 2 * np.pi), np.sin(f * np.pi)
    ang = np.zeros((26, 3))
    if clip == 'idle':
        ang[5, 1] = 5 * x
        ang[3, 0] = 2 * x
        ang[2, 0] = 1.5 * x
    if clip == 'walk':
        for k, sign in ((14, 1), (18, -1)):
            ang[k, 0] = sign * 18 * x
            ang[k + 1, 0] = 14 * max(0, sign * x)
            ang[k + 2, 0] = -6 * max(0, sign * x)
        ang[7, 0], ang[11, 0] = -12 * x, 12 * x
        ang[3, 1] = 4 * x
    if clip == 'attack':
        ang[3, 1] = -12 * pulse
        ang[2, 1] = -6 * pulse
        ang[11, 0] = -30 * pulse
        ang[12, 0] = -22 * pulse
    if clip == 'hurt':
        ang[3, 0] = -12 * pulse
        ang[2, 0] = -6 * pulse
        ang[5, 2] = 10 * pulse
    if clip == 'death':
        ang[0, 0] = -82 * f
        ang[3, 0] = 15 * f
        ang[7, 2] = 12 * f
        ang[11, 2] = -12 * f
    return ang


def animate(v, faces, P, ids, wt):
    """Per clip: keyframes, root translations and the deformation report."""
    h = np.ptp(v[:, 1])
    edges = np.unique(np.sort(np.concatenate((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]])), 1), axis=0)
    rest = np.linalg.norm(v[edges[:, 0]] - v[edges[:, 1]], axis=1)
    keep = rest > 1e-6 * h
    normals0 = np.cross(v[faces[:, 1]] - v[faces[:, 0]], v[faces[:, 2]] - v[faces[:, 0]])
    area0 = np.linalg.norm(normals0, axis=1)
    feet = [np.flatnonzero((np.isin(ids, chain) * wt).sum(1) > .5) for chain in ((16, 17), (20, 21))]
    feet = [f[v[f, 1] <= np.quantile(v[f, 1], .3)] if len(f) >= 12 else f for f in feet]
    out = {}
    for clip, duration in CLIPS:
        times = np.linspace(0, duration, 31)
        for gain in (1., .85, .7, .55):
            keys, moves, strain, flipped, floor, frames = [], [], [], [], [], {}
            for i, f in enumerate(times / duration):
                q = Rotation.from_euler('xyz', pose_angles(clip, f) * gain, degrees=True).as_quat()
                sv = skin(v, P, ids, wt, q)
                tr = np.array([0, v[:, 1].min() - sv[:, 1].min(), 0])
                if clip == 'walk' and all(len(x) for x in feet):
                    stance = feet[0 if np.sin(f * 2 * np.pi) < 0 else 1]
                    blend = min(abs(np.sin(f * 2 * np.pi)) * 4, 1)
                    tr[[0, 2]] = (v[stance] - sv[stance]).mean(0)[[0, 2]] * blend
                sv = sv + tr
                ratio = np.linalg.norm(sv[edges[:, 0]] - sv[edges[:, 1]], axis=1)[keep] / rest[keep]
                n = np.cross(sv[faces[:, 1]] - sv[faces[:, 0]], sv[faces[:, 2]] - sv[faces[:, 0]])
                good = area0 > 1e-12 * h * h
                cos = (n * normals0).sum(1)[good] / (np.linalg.norm(n, axis=1)[good] * area0[good] + 1e-30)
                keys.append(q)
                moves.append(tr)
                strain.append(float(np.quantile(ratio, .99)))
                flipped.append(float(np.mean(cos < 0)))
                floor.append(float(abs(sv[:, 1].min() - v[:, 1].min()) / h))
                if i in (7, 15, 30):
                    frames[i] = sv
            motion = max(float(np.max(np.linalg.norm(frames[k] - v, axis=1)) / h) for k in frames)
            report = {'amplitude': gain, 'frames': 31, 'p99_edge_ratio_max': max(strain),
                      'flipped_face_share_max': max(flipped), 'floor_error_max': max(floor),
                      'max_motion_over_height': motion}
            report['accepted'] = bool(max(strain) < MAX_STRAIN and max(flipped) < .01 and motion > .01)
            if report['accepted']:
                break
        out[clip] = {'times': times, 'keys': np.asarray(keys), 'moves': np.asarray(moves),
                     'frames': frames, 'report': report}
    return out


# ----------------------------------------------------------------------------- glTF
def read_model(path):
    import trimesh
    import forge_color
    mesh = trimesh.load(path, force='mesh', process=False)
    try:
        colours = forge_color.read_vertex_colors(Path(path).read_bytes())
        colours = np.c_[colours, np.ones(len(colours))]
    except (KeyError, ValueError):
        colours = None
    if colours is not None and len(colours) != len(mesh.vertices):
        colours = None
    return np.asarray(mesh.vertices, float), np.asarray(mesh.faces, np.int64), colours


def write_glb(path, v, faces, colours, P, ids, wt, clips):
    data = bytearray()
    views, accessors = [], []

    def add(a, kind, ctype, target=None, bounds=False):
        a = np.ascontiguousarray(a)
        data.extend(b'\0' * ((-len(data)) % 4))
        view = {'buffer': 0, 'byteOffset': len(data), 'byteLength': a.nbytes}
        data.extend(a.tobytes())
        if target:
            view['target'] = target
        views.append(view)
        acc = {'bufferView': len(views) - 1, 'componentType': ctype, 'count': len(a), 'type': kind}
        if bounds:
            acc.update(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist())
        accessors.append(acc)
        return len(accessors) - 1

    import trimesh
    normals = trimesh.Trimesh(v, faces, process=False).vertex_normals
    attributes = {'POSITION': add(v.astype('f4'), 'VEC3', 5126, 34962, True),
                  'NORMAL': add(np.asarray(normals, 'f4'), 'VEC3', 5126, 34962),
                  'JOINTS_0': add(ids, 'VEC4', 5123, 34962), 'WEIGHTS_0': add(wt, 'VEC4', 5126, 34962)}
    if colours is not None:
        attributes['COLOR_0'] = add(colours.astype('f4'), 'VEC4', 5126, 34962)
    primitive = {'attributes': attributes, 'material': 0,
                 'indices': add(faces.astype('u4').ravel(), 'SCALAR', 5125, 34963, True)}
    nodes = [{'name': n, 'translation': (P[j] - (P[PARENT[j]] if j else 0)).tolist()} for j, n in enumerate(NAMES)]
    for j, node in enumerate(nodes):
        children = [k for k in range(26) if PARENT[k] == j]
        if children:
            node['children'] = children
    nodes.append({'name': 'Forge model', 'mesh': 0, 'skin': 0})
    inverse = np.tile(np.eye(4), (26, 1, 1))
    inverse[:, :3, 3] = -P
    gltf = {'asset': {'version': '2.0', 'generator': 'Forge pose rig'}, 'scene': 0,
            'scenes': [{'nodes': [0, 26]}], 'nodes': nodes,
            'skins': [{'joints': list(range(26)), 'skeleton': 0,
                       'inverseBindMatrices': add(inverse.transpose(0, 2, 1).astype('f4'), 'MAT4', 5126)}],
            'meshes': [{'primitives': [primitive]}],
            'materials': [{'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1] if colours is not None
                                                     else [.72, .72, .72, 1],
                                                     'metallicFactor': 0, 'roughnessFactor': .8}}],
            'animations': []}
    identity = np.array([0, 0, 0, 1.])
    for name, clip in clips.items():
        times = add(clip['times'].astype('f4'), 'SCALAR', 5126, bounds=True)
        samplers, channels = [], []
        for j in range(26):
            track = clip['keys'][:, j]
            if np.max(np.abs(track - identity)) < 1e-7:
                continue
            samplers.append({'input': times, 'output': add(track.astype('f4'), 'VEC4', 5126), 'interpolation': 'LINEAR'})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': j, 'path': 'rotation'}})
        samplers.append({'input': times, 'output': add((clip['moves'] + P[0]).astype('f4'), 'VEC3', 5126),
                         'interpolation': 'LINEAR'})
        channels.append({'sampler': len(samplers) - 1, 'target': {'node': 0, 'path': 'translation'}})
        gltf['animations'].append({'name': name, 'samplers': samplers, 'channels': channels})
    gltf.update(bufferViews=views, accessors=accessors, buffers=[{'byteLength': len(data)}])
    body = json.dumps(gltf, separators=(',', ':')).encode()
    body += b' ' * ((-len(body)) % 4)
    data.extend(b'\0' * ((-len(data)) % 4))
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(body) + len(data))
                           + struct.pack('<I4s', len(body), b'JSON') + body
                           + struct.pack('<I4s', len(data), b'BIN\0') + data)


def rig(model, mask, keypoints, out_dir, pitch=0.):
    # Never leave a previous successful delivery behind when a new input fails to load.
    (Path(out_dir) / 'rigged.glb').unlink(missing_ok=True)
    v, faces, colours = read_model(model)
    return rig_arrays(v, faces, colours, mask, keypoints, out_dir, pitch)


def rig_arrays(v, faces, colours, mask, keypoints, out_dir, pitch=0.):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    delivery = out / 'rigged.glb'
    delivery.unlink(missing_ok=True)
    lifted = lift(v, faces, mask, keypoints, pitch)
    P = joints_from_pose(v, lifted)
    ids, wt = weights(v, faces, P)
    rest_error = float(np.max(np.abs(skin(v, P, ids, wt, np.tile([0., 0, 0, 1], (26, 1))) - v)))
    clips = animate(v, faces, P, ids, wt)
    report = {'joints': 26, 'vertices': len(v), 'triangles': len(faces), 'rest_error': rest_error,
              'keypoints': [{k: r[k] for k in ('status', 'score') if k in r} for r in lifted],
              'joint_positions': dict(zip(NAMES, P.round(5).tolist())),
              'clips': {name: c['report'] for name, c in clips.items()},
              'accepted': bool(np.isfinite(rest_error) and rest_error < 1e-5
                               and set(clips) == {name for name, _ in CLIPS}
                               and all(c['report']['accepted'] for c in clips.values()))}
    # Keep diagnostics for rejected clips but do not publish any animation bytes.
    (out / 'report.json').write_text(json.dumps(report, indent=1))
    np.savez_compressed(out / 'poses.npz', vertices=v, faces=faces, joints=P, ids=ids, weights=wt,
                        colours=np.zeros((0, 4)) if colours is None else colours,
                        **{f'{name}_{k}': f for name, c in clips.items() for k, f in c['frames'].items()})
    if report['accepted']:
        # Publish atomically only after the complete quality report passes.
        with tempfile.NamedTemporaryFile(dir=out, prefix='.rigged-', suffix='.glb', delete=False) as f:
            pending = Path(f.name)
        try:
            write_glb(pending, v, faces, colours, P, ids, wt, clips)
            pending.replace(delivery)
        except Exception:
            report['accepted'] = False
            report['delivery_error'] = 'GLB write failed'
            (out / 'report.json').write_text(json.dumps(report, indent=1))
            raise
        finally:
            pending.unlink(missing_ok=True)
    return report


def main(argv=None):
    import argparse
    from PIL import Image
    ap = argparse.ArgumentParser()
    ap.add_argument('model')
    ap.add_argument('mask')
    ap.add_argument('keypoints')
    ap.add_argument('out')
    ap.add_argument('--pitch', type=float, default=0.)
    a = ap.parse_args(argv)
    mask = np.asarray(Image.open(a.mask).convert('L')) > 127
    keypoints = json.loads(Path(a.keypoints).read_text())['keypoints']
    try:
        report = rig(a.model, mask, keypoints, a.out, a.pitch)
    except NotRiggable as error:
        print(json.dumps({'accepted': False, 'reason': str(error)}))
        raise SystemExit(3)
    print(json.dumps({k: report[k] for k in ('accepted', 'rest_error', 'clips')}, indent=1))
    if not report['accepted']:
        raise SystemExit(3)


if __name__ == '__main__':
    main(sys.argv[1:])
