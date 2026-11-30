"""Private ModelScope CPU diagnostic: real pinned INT8, two public alpha fixtures.
No user images, no arbitrary input/URL, no credentials, no production routing.
Run separately from the existing Gradio compute diagnostic.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

FIXTURES = ('chair', 'flamingo')
UPSTREAM = 'https://raw.githubusercontent.com/VAST-AI-Research/TripoSR/107cefdc244c39106fa830359024f6a2f1c78871/examples/'
MAX_IMAGE = 5 * 1024**2
MAX_ZIP = 30 * 1024**2
LIMIT = 240


def get_fixture(name, target):
    if name not in FIXTURES:
        raise ValueError('unknown fixture')
    with urllib.request.urlopen(UPSTREAM + name + '.png', timeout=30) as response:
        data = response.read(MAX_IMAGE + 1)
    if not 0 < len(data) <= MAX_IMAGE or not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('invalid fixture')
    target.write_bytes(data)


def verify_result(folder, image):
    report = json.loads((folder / 'full-report.json').read_text())
    model = folder / 'model.glb'
    with model.open('rb') as f:
        magic = f.read(4)
    if (report.get('actual_image_to_3d') is not True or
        report.get('source_sha256') != hashlib.sha256(image.read_bytes()).hexdigest() or
        report.get('resolution') != 128 or report.get('threads') != 2 or
        report.get('batch') != 8192 or not report.get('triangles', 0) > 0 or
        magic != b'glTF' or model.stat().st_size != report.get('glb_bytes') or
        not 0 < model.stat().st_size <= 8 * 1024**2):
        raise ValueError('real GLB report gate failed')
    return report


def benchmark(probe, output, weights):
    probe, output, weights = map(lambda p: Path(p).resolve(), (probe, output, weights))
    if output.exists():
        raise ValueError('output already exists')
    if not probe.is_file():
        raise ValueError('missing pinned probe')
    start = time.monotonic()
    output.mkdir(parents=True)
    weights.mkdir(parents=True, exist_ok=True)
    reports = []
    for name in FIXTURES:
        image = output / (name + '.png')
        get_fixture(name, image)
        for rep in (1, 2):
            dest = output / (name + '-r' + str(rep))
            cmd = [sys.executable, str(probe), '--image', str(image), '--mask', str(image),
                   '--out', str(dest), '--weights', str(weights), '--resolution', '128',
                   '--threads', '2', '--batch', '8192']
            if reports:
                cmd += ['--offline']
            # Do not leak Studio environment secrets to the model subprocess.
            env = {k: os.environ[k] for k in ('PATH', 'HOME', 'LANG', 'LC_ALL', 'TMPDIR') if k in os.environ}
            t = time.monotonic()
            subprocess.run(cmd, check=True, timeout=LIMIT, env=env)
            report = verify_result(dest, image)
            reports.append({'fixture': name, 'repeat': rep,
                            'wall_seconds': round(time.monotonic()-t, 3),
                            'model_sha256': hashlib.sha256((dest/'model.glb').read_bytes()).hexdigest(),
                            'report': report})
    summary = {'provider': 'modelscope_cpu_candidate', 'cases': reports,
               'runtime_seconds': round(time.monotonic()-start, 3),
               'same_fixture_repeat_equal': all(reports[i]['model_sha256']==reports[i+1]['model_sha256'] for i in (0,2)),
               'quality_approved': False, 'visual_qa_complete': False, 'khronos_verified': False}
    (output/'benchmark.json').write_text(json.dumps(summary, indent=2))
    archive = output.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(output.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(output))
    if archive.stat().st_size > MAX_ZIP:
        archive.unlink()
        raise ValueError('ZIP exceeds 30 MiB')
    return summary, archive


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--probe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--weights', type=Path, required=True)
    args = parser.parse_args()
    result, archive = benchmark(args.probe, args.out, args.weights)
    print(json.dumps({'cases': len(result['cases']), 'seconds': result['runtime_seconds'],
                      'same_fixture_repeat_equal': result['same_fixture_repeat_equal'],
                      'quality_approved': False, 'zip_bytes': archive.stat().st_size}))
