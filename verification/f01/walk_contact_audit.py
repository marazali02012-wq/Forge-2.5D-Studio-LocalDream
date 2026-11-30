"""Measure actual skinned sole motion in a Forge pose-rig GLB (no generated animation).

Only the known Forge single-mesh, 26-joint, densely sampled LINEAR format is
supported. Fail on unexpected layout rather than fabricate measurements.
The stance schedule is the generator's intended support phase, not proof of
natural walking. Report both intended stance motion and measured floor clearance.
Usage: python verification/f01/walk_contact_audit.py MODEL.glb OUTPUT_DIR
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'studio/cloud-ai'))
import pose_rig


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def load_walk(path):
    raw = Path(path).read_bytes()
    require(len(raw) >= 28 and struct.unpack_from('<4sII', raw) == (b'glTF', 2, len(raw)), 'invalid GLB')
    n, tag = struct.unpack_from('<I4s', raw, 12)
    end = 20 + n
    require(tag == b'JSON' and end + 8 <= len(raw), 'missing JSON')
    doc = json.loads(raw[20:end])
    size, tag = struct.unpack_from('<I4s', raw, end)
    require(tag == b'BIN\0' and end + 8 + size == len(raw), 'invalid BIN')
    blob = raw[end+8:]
    def read(index):
        a = doc['accessors'][index]
        b = doc['bufferViews'][a['bufferView']]
        dt = {5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']]
        count = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        require('sparse' not in a and 'byteStride' not in b and not a.get('normalized') and b['buffer'] == 0,
                'unexpected accessor layout')
        offset = b.get('byteOffset', 0) + a.get('byteOffset', 0)
        length = a['count'] * count * np.dtype(dt).itemsize
        require(offset >= 0 and offset + length <= len(blob)
                and a.get('byteOffset', 0) + length <= b['byteLength'], 'accessor out of bounds')
        return np.frombuffer(blob, dtype=dt, count=a['count'] * count, offset=offset).reshape(-1, count)
    require(len(doc['meshes']) == 1 and len(doc['meshes'][0]['primitives']) == 1
            and len(doc['skins']) == 1, 'expected one skinned mesh')
    nodes = doc['nodes']
    skin = doc['skins'][0]
    require(skin['joints'] == list(range(26)) and [x['name'] for x in nodes[:26]] == pose_rig.NAMES,
            'unexpected rig')
    require(all(set(nodes[j].get('children', [])) == {k for k, p in enumerate(pose_rig.PARENT) if p == j}
                and not any(k in nodes[j] for k in ('rotation', 'matrix', 'scale')) for j in range(26)),
            'unexpected rest hierarchy')
    P = np.zeros((26, 3))
    for j, parent in enumerate(pose_rig.PARENT):
        P[j] = np.asarray(nodes[j]['translation']) + (P[parent] if parent >= 0 else 0)
    inverse = read(skin['inverseBindMatrices']).reshape(26, 4, 4).transpose(0, 2, 1)
    expected = np.tile(np.eye(4), (26, 1, 1))
    expected[:, :3, 3] = -P
    require(np.allclose(inverse, expected, atol=1e-5), 'inverse binds differ from rest pose')
    attrs = doc['meshes'][0]['primitives'][0]['attributes']
    v, ids, weights = (read(attrs[k]) for k in ('POSITION', 'JOINTS_0', 'WEIGHTS_0'))
    require(len(v) == len(ids) == len(weights) and ids.max() < 26 and np.isfinite(v).all()
            and np.isfinite(weights).all() and (weights >= 0).all()
            and np.allclose(weights.sum(1), 1, atol=1e-5), 'invalid skin')
    walks = [a for a in doc['animations'] if a['name'] == 'walk']
    require(len(walks) == 1, 'expected one walk clip')
    walk = walks[0]
    times, tracks = None, {}
    for channel in walk['channels']:
        sampler = walk['samplers'][channel['sampler']]
        target = channel['target']
        key = (target['node'], target['path'])
        require(key not in tracks and sampler.get('interpolation', 'LINEAR') == 'LINEAR'
                and (key == (0, 'translation') or (0 <= key[0] < 26 and key[1] == 'rotation')),
                'unsupported animation channel')
        t = read(sampler['input']).ravel()
        data = read(sampler['output'])
        require(len(t) == len(data) and np.isfinite(data).all(), 'invalid animation data')
        if times is None:
            times = t
        require(np.array_equal(t, times), 'tracks do not share timestamps')
        tracks[key] = data
    require(times is not None and len(times) == 31 and times[0] == 0
            and np.all(np.diff(times) > 0) and np.isfinite(times).all(), 'expected 31 increasing keyframes')
    require((0, 'translation') in tracks, 'missing root translation')
    keys = np.tile([0., 0., 0., 1.], (len(times), 26, 1))
    for (j, prop), data in tracks.items():
        if prop == 'rotation':
            require(data.shape[1] == 4 and np.allclose(np.linalg.norm(data, axis=1), 1, atol=1e-5),
                    'invalid quaternion')
            keys[:, j] = data
    moves = tracks[(0, 'translation')] - P[0]
    return raw, v, P, ids, weights, times, keys, moves


def phase_metrics(points, vertex_clearance, ground, height):
    """points: frames x 3 support sole centroids; clearance from actual sole vertices."""
    require(len(points) >= 2 and height > 0 and np.isfinite(points).all(), 'invalid phase')
    xy = points[:, [0, 2]]
    drift = np.linalg.norm(xy - xy[0], axis=1)
    return {
        'samples': len(points),
        'path_length_over_height': float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum() / height),
        'max_drift_over_height': float(drift.max() / height),
        'net_drift_over_height': float(drift[-1] / height),
        'max_sole_clearance_over_height': float(np.max(vertex_clearance - ground) / height),
        'min_sole_clearance_over_height': float(np.min(vertex_clearance - ground) / height),
        'near_floor_samples_1pct': int(np.count_nonzero(np.abs(vertex_clearance - ground) <= .01 * height)),
    }


def audit(path, out):
    raw, v, P, ids, wt, times, keys, moves = load_walk(path)
    h, ground = float(np.ptp(v[:, 1])), float(v[:, 1].min())
    require(h > 0, 'degenerate model')
    feet = []
    for chain in ((16, 17), (20, 21)):
        indices = np.flatnonzero((np.isin(ids, chain) * wt).sum(1) > .5)
        require(len(indices) >= 12, 'insufficient foot skin vertices')
        indices = indices[v[indices, 1] <= np.quantile(v[indices, 1], .3)]
        require(len(indices) >= 4, 'insufficient sole vertices')
        feet.append(indices)
    phases = times / times[-1]
    uncorrected = np.array([pose_rig.skin(v, P, ids, wt, q) for q in keys])
    actual = uncorrected + moves[:, None, :]
    require(np.isfinite(actual).all(), 'nonfinite skinned model')
    # Same intended support schedule as pose_rig.animate, excluding only exact
    # switching frames where neither foot is unambiguously the intended support.
    masks = [(phases > .5) & (phases < 1), (phases > 0) & (phases < .5)]
    report = {'source_sha256': hashlib.sha256(raw).hexdigest(), 'frames': len(times),
              'duration_s': float(times[-1]), 'height_model_units': h,
              'sole_vertex_counts': [len(x) for x in feet],
              'definition': 'intended support phases; 1% height contact band is diagnostic, not acceptance',
              'support': {}, 'samples': []}
    for i, side in enumerate(('left', 'right')):
        report['support'][side] = {}
        for label, arr in (('exported', actual), ('without_root_translation', uncorrected)):
            foot = arr[:, feet[i], :]
            centroid = foot.mean(1)
            lowest = foot[:, :, 1].min(1)
            mask = masks[i]
            report['support'][side][label] = phase_metrics(centroid[mask], lowest[mask], ground, h)
            if label == 'exported':
                for k in range(len(times)):
                    report['samples'].append({'side': side, 'time_s': float(times[k]),
                        'intended_support': bool(mask[k]),
                        'centroid_x_over_height': float(centroid[k, 0] / h),
                        'centroid_z_over_height': float(centroid[k, 2] / h),
                        'sole_clearance_over_height': float((lowest[k] - ground) / h)})
    report['global_floor_error_over_height'] = float(np.max(np.abs(actual[:, :, 1].min(1) - ground)) / h)
    report['acceptance'] = 'measurement only; no natural-gait pass claimed'
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out/'walk-contact.json').write_text(json.dumps(report, indent=2, allow_nan=False))
    # A direct plot of real GLB samples, not a substitute for rendered model views.
    img = Image.new('RGB', (1000, 620), '#f7f8fa')
    d = ImageDraw.Draw(img)
    d.text((28, 18), 'EXPORTED GLB | walk sole contact | 31 keyframes', fill='#152538')
    for i, side in enumerate(('left', 'right')):
        x0, y0 = 35 + 490*i, 70
        data = [p for p in report['samples'] if p['side'] == side]
        active = [p for p in data if p['intended_support']]
        d.text((x0, y0), side + ' intended stance', fill='#152538')
        for panel, field in enumerate(('centroid_z_over_height', 'sole_clearance_over_height')):
            top = y0 + 40 + 230*panel
            vals = np.array([p[field] for p in data]) * 100
            lo, hi = min(float(vals.min()), 0.), max(float(vals.max()), 0.)
            span = max(hi-lo, .01)
            def point(k, value):
                return (x0+45+k*390/(len(data)-1), top+175-(value-lo)*175/span)
            d.rectangle((x0+45, top, x0+435, top+175), outline='#bcc7d3')
            for k in range(len(data)-1):
                color = '#006eb8' if data[k]['intended_support'] and data[k+1]['intended_support'] else '#a5b0bd'
                d.line([point(k, vals[k]), point(k+1, vals[k+1])], fill=color, width=3)
            d.text((x0, top-18), field.replace('_over_height','') + ' (% height)', fill='#152538')
            d.text((x0, top), f'{hi:.2f}', fill='#152538')
            d.text((x0, top+160), f'{lo:.2f}', fill='#152538')
        m = report['support'][side]['exported']
        d.text((x0, 560), f"Stance max drift: {100*m['max_drift_over_height']:.2f}% | near floor: {m['near_floor_samples_1pct']}/{m['samples']}", fill='#152538')
    img.save(out/'walk-contact.png')
    print(json.dumps({k: v for k, v in report.items() if k != 'samples'}, allow_nan=False))


def self_test():
    # Analytic negative controls: stationary sole, sliding sole, airborne sole.
    p = np.zeros((3, 3))
    a = phase_metrics(p, np.zeros(3), 0, 2)
    assert a['max_drift_over_height'] == 0 and a['near_floor_samples_1pct'] == 3
    p[:, 2] = [0, .1, 0]
    b = phase_metrics(p, np.zeros(3), 0, 2)
    assert np.isclose(b['path_length_over_height'], .1) and np.isclose(b['max_drift_over_height'], .05)
    assert b['net_drift_over_height'] == 0
    c = phase_metrics(p, np.full(3, .1), 0, 2)
    assert c['near_floor_samples_1pct'] == 0 and np.isclose(c['max_sole_clearance_over_height'], .05)
    print('3 analytic contact metric controls passed')


if __name__ == '__main__':
    self_test()
    if len(sys.argv) == 3:
        audit(sys.argv[1], sys.argv[2])
    elif len(sys.argv) != 2 or sys.argv[1] != '--self-test':
        raise SystemExit('usage: walk_contact_audit.py MODEL.glb OUT | --self-test')
