"""Optional diagnostic, separate from the existing working compute probe."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent
PINS = ('numpy==1.26.4', 'onnxruntime==1.20.1', 'Pillow==11.3.0',
        'scikit-image==0.25.2', 'trimesh==4.7.4')
LOCK = threading.Lock()
SUCCESS = None
ATTEMPTED = False


def run_benchmark():
    global SUCCESS, ATTEMPTED
    with LOCK:
        if SUCCESS is not None:
            return SUCCESS
        if ATTEMPTED:
            return {'status': 'BLOCKED', 'reason': 'one attempt per process; inspect previous result'}, None
        ATTEMPTED = True
        work = Path(tempfile.mkdtemp(prefix='forge-f01-bench-'))
        env = {k: os.environ[k] for k in ('PATH','HOME','LANG','LC_ALL','TMPDIR','SSL_CERT_FILE','SSL_CERT_DIR') if k in os.environ}
        env.update({'PIP_CONFIG_FILE': os.devnull, 'PIP_DISABLE_PIP_VERSION_CHECK':'1',
                    'PYTHONNOUSERSITE':'1'})
        started = time.monotonic()
        stage = 'venv'
        try:
            subprocess.run([sys.executable, '-m', 'venv', str(work/'venv')],
                           env=env, timeout=60, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            python = str(work/'venv/bin/python')
            stage = 'dependencies'
            subprocess.run([python, '-m', 'pip', 'install', '--no-cache-dir',
                            '--index-url', 'https://pypi.org/simple', *PINS],
                           env=env, timeout=240, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ready = time.monotonic()
            stage = 'real_inference'
            subprocess.run([python, str(ROOT/'modelscope_int8_benchmark.py'),
                            '--probe', str(ROOT/'probe_full_int8.py'),
                            '--out', str(work/'results'), '--weights', str(work/'weights')],
                           env=env, timeout=1080, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            stage = 'result_validation'
            archive = work/'results.zip'
            summary = json.loads((work/'results/benchmark.json').read_text())
            if len(summary.get('cases', [])) != 4 or not 0 < archive.stat().st_size <= 30*1024**2:
                raise ValueError('unexpected benchmark output')
            summary['provider'] = 'ModelScope private CPU'
            summary['dependency_setup_seconds'] = round(ready-started, 3)
            summary['total_seconds'] = round(time.monotonic()-started, 3)
            for sub in ('venv','weights','results'):
                shutil.rmtree(work/sub, ignore_errors=True)
            SUCCESS = (summary, str(archive))
            return SUCCESS
        except Exception as exc:
            shutil.rmtree(work, ignore_errors=True)
            return {'status':'BLOCKED','stage':stage,'error_type':type(exc).__name__,
                    'quality_approved':False,'actual_image_to_3d_verified':False}, None


def add_benchmark_ui(gr):
    gr.Markdown('## Gerçek 3D üretim — deneysel CPU testi\nSandalye ve flamingo, ikişer tekrar. İlk çalıştırmada model ve bağımlılıklar indirilir. Kalite kabulü değildir; kişisel görsel kullanılmaz.')
    button = gr.Button('Gerçek 3D deneyini başlat')
    result = gr.JSON(label='3D deney raporu')
    archive = gr.File(label='GLB ve rapor ZIP')
    button.click(run_benchmark, outputs=[result,archive], api_name='int8_benchmark', concurrency_limit=1)
