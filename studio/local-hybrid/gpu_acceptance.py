"""Strict physical CUDA check and separately labeled software-hidden CPU check."""
import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from hardware import inspect_gpu, classify


# These are the TripoSR encoder stack versions exercised by the real H08
# CUDA run. A different stack can silently change ViT checkpoint key names.
GPU_ENCODER_VERSIONS = {
    "transformers": "4.46.3",
    "tokenizers": "0.20.3",
    "huggingface-hub": "0.26.5",
}
_ENCODER_METADATA_PROBE = """
import json, sys
from importlib.metadata import PackageNotFoundError, version
result = {}
for name in sys.argv[1:]:
    try:
        result[name] = version(name)
    except PackageNotFoundError:
        result[name] = None
print(json.dumps(result))
"""


def gpu_encoder_versions(python):
    """Inspect the explicit CUDA Python, not the launcher or its PYTHONPATH."""
    result = subprocess.run(
        [str(python), "-I", "-c", _ENCODER_METADATA_PROBE, *GPU_ENCODER_VERSIONS],
        timeout=12, capture_output=True, text=True, check=True,
    )
    versions = json.loads(result.stdout)
    if not isinstance(versions, dict) or versions.keys() != GPU_ENCODER_VERSIONS.keys():
        raise ValueError("CUDA Python paket sürümleri okunamadı.")
    return versions


def checked_backend(manager,worker,wanted):
    selected=manager.get("selected")
    if (manager.get("engine","triposr")!="triposr" or manager.get("actual_production") is not True
        or worker.get("real_generation") is not True or worker.get("device")!=selected
        or any(type(worker.get(key)) is not int or worker[key]<1 for key in ("faces","vertices"))):
        raise ValueError("Motor raporu gerçek üretimle eşleşmedi.")
    if wanted=="cuda":
        if (manager.get("requested")!="cuda" or not isinstance(selected,str)
            or not re.fullmatch(r"cuda:[0-9]+",selected) or manager.get("first_selected")!=selected
            or manager.get("fallback_reason") is not None):
            raise ValueError("Zorunlu CUDA üretimi gerçekleşmedi; CPU kabul edilmez.")
    else:
        hidden=manager.get("gpu_probe") or {}
        if (manager.get("requested")!="auto" or selected!="cpu" or manager.get("first_selected")!="cpu"
            or hidden.get("backend")!="cuda" or classify(hidden)!="cpu"):
            raise ValueError("Gizli CUDA denemesinde doğrulanmış CPU seçimi yok.")
    return selected


def glb_result(result,expected):
    m=json.loads((result/"manager.json").read_text());w=json.loads((result/"report.json").read_text())
    lane=checked_backend(m,w,expected)
    glb=result/"generated.glb"
    size=glb.stat().st_size
    with glb.open("rb") as stream:
        header=stream.read(12)
        if not 28<=size<=8*1024**2 or len(header)!=12 or struct.unpack("<4sII",header)!=(b"glTF",2,size):
            raise ValueError("GLB başlığı veya boyutu geçersiz.")
        stream.seek(0);digest=file_digest(stream,"sha256").hexdigest()
    return {"device":lane,"vertices":w["vertices"],"faces":w["faces"],"bytes":size,"sha256":digest}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime",type=Path,required=True)
    p.add_argument("--gpu-python",type=Path,required=True)
    p.add_argument("--image",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--threads",type=int,choices=(1,2,3,4),default=4)
    a=p.parse_args()
    runtime, image, output=a.runtime.resolve(), a.image.resolve(), a.output.resolve()
    gpu_python=a.gpu_python.absolute()
    try:
        if not (runtime/"manager.py").is_file() or not (runtime/"runtime.json").is_file():
            raise ValueError("Önce doğrulanmış Forge çalışma ortamını kur.")
        if not gpu_python.is_file() or not os.access(gpu_python,os.X_OK):
            raise ValueError("Seçilen CUDA Python çalıştırılamıyor.")
        if not image.is_file() or not 0<image.stat().st_size<=20*1024**2:
            raise ValueError("Geçerli PNG, JPEG veya WebP en fazla 20 MiB olmalı.")
        if output.exists():raise ValueError("Sonuç klasörü yeni olmalı.")
        probe=inspect_gpu(str(gpu_python))
        if classify(probe)!="cuda":
            print(json.dumps({"passed":False,"stage":"cuda-preflight","gpu_model_generation":False,
                              "cpu_after_software_hide":False,"physical_disconnect_tested":False,"probe":probe},ensure_ascii=False))
            return 1
        try:
            installed = gpu_encoder_versions(gpu_python)
        except (OSError, ValueError, subprocess.SubprocessError):
            installed = None
        if installed != GPU_ENCODER_VERSIONS:
            print(json.dumps({
                "passed": False, "stage": "cuda-encoder-preflight",
                "gpu_model_generation": False, "cpu_after_software_hide": False,
                "physical_disconnect_tested": False, "installed": installed,
                "required": GPU_ENCODER_VERSIONS,
                "error": "CUDA Python ortamına doğrulanmış TripoSR paket sürümlerini kur.",
            }, ensure_ascii=False))
            return 1
        output.mkdir(exist_ok=False)
        env=os.environ.copy()
        base=[sys.executable,str(runtime/"manager.py"),"--runtime",str(runtime),"--image",str(image),
              "--gpu-python",str(gpu_python),"--threads",str(a.threads)]
        for mode, name, expected in (("cuda","cuda","cuda"),("auto","cpu-hidden","cpu-hidden")):
            if mode=="auto":env["CUDA_VISIBLE_DEVICES"]=""
            stop=subprocess.run(base+["--device",mode,"--output",str(output/name)],env=env,check=False)
            if stop.returncode:
                raise ValueError(f"{name} üretimi başarısız.")
            if mode=="cuda":cuda_result=glb_result(output/name,expected)
            else:cpu_result=glb_result(output/name,expected)
        report={"passed":True,"full_acceptance":False,"scope":"cuda_and_software_visibility","gpu_model_generation":True,"cpu_after_software_hide":True,
                "physical_disconnect_tested":False,"khronos_tested":False,
                "cuda":cuda_result,"cpu_hidden":cpu_result}
        (output/"acceptance.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(report,ensure_ascii=False))
        return 0
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        print(json.dumps({"passed":False,"physical_disconnect_tested":False,"error":str(e)},ensure_ascii=False))
        return 1


if __name__=="__main__":
    raise SystemExit(main())
