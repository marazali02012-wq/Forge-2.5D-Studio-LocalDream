"""Install or launch local Forge with CPU and opt-in NVIDIA CUDA."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from runtime import ASSETS, ENGINE, WEIGHTS, check_file

PACKAGE = Path(__file__).resolve().parent
PROBE = """
import ctypes
import torch, torchvision, skimage, rembg, omegaconf
ctypes.CDLL("libseccomp.so.2")
if torch.version.cuda is not None or (torch.tensor([2], device="cpu") + 3).item() != 5:
    raise RuntimeError("Expected working CPU-only Torch")
"""


def check(runtime):
    path = runtime / "runtime.json"
    if not path.is_file():
        raise ValueError("Kurulum yok. Önce --assets veya --download-assets ile kur.")
    meta = json.loads(path.read_text())
    if meta.get("engine") != ENGINE or meta.get("weights") != WEIGHTS:
        raise ValueError("Kurulum sürümü bu pakete uymuyor.")
    python = Path(meta.get("python") or "")
    if not python.is_absolute() or not python.is_file() or not os.access(python, os.X_OK):
        raise ValueError("Kurulumun CPU Python yolu geçersiz. Yeni bir dizine tekrar kur.")
    for name in ("manager.py", "worker.py", "cpu_probe.py", "cpu_loader.py", "vendor/tsr/system.py"):
        if not (runtime/name).is_file():
            raise ValueError(f"Kurulum eksik: {name}")
    for digest, _, relative in ASSETS.values():
        check_file(runtime / relative, digest)
    env = os.environ | {"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}
    result = subprocess.run([str(python),"-I","-c",PROBE], capture_output=True, text=True, timeout=90, env=env)
    if result.returncode:
        details = result.stderr.strip().splitlines()
        raise ValueError("CPU/bağımlılık ön kontrolü geçmedi." + (" "+details[-1] if details else ""))
    return {"ready":True,"device":"cpu","local_only":True,"verified_assets":len(ASSETS)}


def gpu_option(path):
    """Return vetted join configuration and a user-visible readiness reason."""
    from gpu_acceptance import GPU_ENCODER_VERSIONS, gpu_encoder_versions
    from hardware import inspect_gpu, classify

    # Resolving a venv symlink would select the wrong interpreter.
    path = path.absolute()
    if not path.is_file() or not os.access(path, os.X_OK):
        return None, "gpu-python-unavailable"
    try:
        if gpu_encoder_versions(path) != GPU_ENCODER_VERSIONS:
            return None, "encoder-version-mismatch"
    except (OSError, ValueError, subprocess.SubprocessError):
        return None, "encoder-probe-failed"
    probe = inspect_gpu(str(path))
    if probe.get("backend") != "cuda":
        return None, "cuda-build-unavailable"
    # A CUDA build can gain visibility later; the manager checks each job.
    return str(path), "cuda-ready" if classify(probe) == "cuda" else "cuda-not-visible"


def supports_platform(system, machine, version, *, check_only, provision, gpu):
    if system != "linux" or tuple(version[:2]) < (3, 11):
        return False
    if machine in ("x86_64", "AMD64"):
        return True
    # A preinstalled Linux Arm64 CPU runtime can be verified by the same checks.
    # Do not advertise the Linux x86 installer or CUDA/local UI on this route.
    return machine in ("aarch64", "arm64") and check_only and not provision and not gpu


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime", type=Path, default=Path("forge-runtime"))
    install = p.add_mutually_exclusive_group()
    install.add_argument("--assets", type=Path, help="Dört doğrulanmış yerel varlığın klasörü")
    install.add_argument("--download-assets", action="store_true", help="İlk kurulumda internetten indir")
    p.add_argument("--reuse-python", type=Path, help="Önceden kurulmuş CPU Python ortamı")
    p.add_argument("--wheelhouse", type=Path, help="Çevrimdışı, SHA kilitli CPython 3.11 bağımlılıkları")
    p.add_argument("--gpu-python", type=Path, help="İsteğe bağlı ayrı NVIDIA CUDA Python yolu")
    p.add_argument("--queue-directory", type=Path)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--threads", type=int, choices=(1,2,3,4), default=4)
    p.add_argument("--low-memory", action="store_true")
    p.add_argument("--check-only", action="store_true")
    a = p.parse_args()
    provision = bool(a.assets or a.download_assets)
    if not supports_platform(sys.platform, platform.machine(), sys.version_info, check_only=a.check_only,
                             provision=provision, gpu=bool(a.gpu_python)):
        p.error("Kurulum ve arayüz Linux x86_64 + Python 3.11+ ister. Önceden kurulu Arm64 CPU için yalnız --check-only.")
    if not 0 <= a.port <= 65535:
        p.error("Port 0–65535 arasında olmalı.")
    if a.wheelhouse and (a.reuse_python or not a.assets):
        p.error("--wheelhouse yalnız yerel --assets ile ve --reuse-python olmadan kullanılabilir.")
    if a.reuse_python and not provision:
        p.error("--reuse-python yalnız açık kurulum seçeneğiyle kullanılabilir.")
    if a.queue_directory and not (PACKAGE/"queue_guard.py").is_file():
        p.error("ZIP eksik: queue_guard.py")
    root = a.runtime.resolve()
    try:
        if provision:
            if root.exists():
                raise ValueError("Var olan kurulumun üzerine yazılmaz. Yeni bir dizin seç.")
            args = [sys.executable,str(PACKAGE/"runtime.py"),"install","--runtime",str(root)]
            args.extend(["--assets",str(a.assets.resolve())] if a.assets else ["--download-assets"])
            if a.wheelhouse:
                args.extend(["--wheelhouse",str(a.wheelhouse.resolve())])
            if a.reuse_python:
                # Do not resolve the symlink at the venv entry point.
                args.extend(["--reuse-python",str(a.reuse_python.absolute())])
            subprocess.run(args, check=True)
        status = check(root)
        gpu_python = None
        if a.gpu_python:
            gpu_python, reason = gpu_option(a.gpu_python)
            status["gpu_status"] = reason
            if reason == "cuda-ready":
                status["device"] = "auto"
            if not a.check_only:
                print(f"NVIDIA ön kontrolü: {reason}. CUDA kullanılamazsa CPU devam eder.",
                      file=sys.stderr, flush=True)
        if a.check_only:
            print(json.dumps(status))
            return
        print("CPU ön kontrolü geçti. Forge yalnız bu bilgisayarda açılıyor.",file=sys.stderr,flush=True)
        args = [sys.executable,str(PACKAGE/"local_link.py"),"--runtime",str(root),
                "--port",str(a.port),"--threads",str(a.threads)]
        if gpu_python:
            args.extend(["--gpu-python", gpu_python])
        if a.queue_directory:
            args.extend(["--queue-directory",str(a.queue_directory.resolve())])
        if a.low_memory:
            os.environ["FORGE_CPU_LOW_MEMORY"]="1"
        os.execv(sys.executable,args)
    except subprocess.CalledProcessError:
        p.error("Kurulum başarısız; yerel servis açılmadı. Üstteki hata kaydına bak.")
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
