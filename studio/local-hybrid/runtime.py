"""Forge H01: explicit asset provisioning and offline CPU CLI (Linux x86_64)."""
import argparse, contextlib, hashlib, json, os, pathlib, platform, shutil, subprocess, sys, tarfile, tempfile, urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent
ENGINE="107cefdc244c39106fa830359024f6a2f1c78871"
WEIGHTS="5b521936b01fbe1890f6f9baed0254ab6351c04a"
DINO="f205d5d8e640a89a2b8ef0369670dfc37cc07fc2"
SOURCE="6c5b9266d45da952487d86843a7aa553264f9310e8e2c90759e6540f856e6e63"
ASSETS={
 "config.yaml":("74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62",f"https://huggingface.co/stabilityai/TripoSR/resolve/{WEIGHTS}/config.yaml","model/config.yaml"),
 "model.ckpt":("429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee",f"https://huggingface.co/stabilityai/TripoSR/resolve/{WEIGHTS}/model.ckpt","model/model.ckpt"),
 "u2netp.onnx":("309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8","https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx","mask/u2netp.onnx"),
 "dino-config.json":("b87c0270b97db085fd82cf114a761fd0f62ae7914fbd407c752a2260646b689c",f"https://huggingface.co/facebook/dino-vitb16/resolve/{DINO}/config.json",f"hf/hub/models--facebook--dino-vitb16/snapshots/{DINO}/config.json"),
}
def check_file(path, expected):
 with Path(path).open("rb") as f: actual=hashlib.file_digest(f,"sha256").hexdigest()
 if actual!=expected: raise ValueError(f"SHA-256 mismatch: {Path(path).name}")
 return actual
def parse(argv=None):
 p=argparse.ArgumentParser(description=__doc__); subs=p.add_subparsers(dest="command",required=True)
 i=subs.add_parser("install");i.add_argument("--runtime",type=Path,required=True)
 a=i.add_mutually_exclusive_group(required=True);a.add_argument("--assets",type=Path);a.add_argument("--download-assets",action="store_true")
 i.add_argument("--source-archive",type=Path);i.add_argument("--reuse-python",type=Path);i.add_argument("--wheelhouse",type=Path)
 r=subs.add_parser("run");r.add_argument("--runtime",type=Path,required=True);r.add_argument("--image",type=Path,required=True);r.add_argument("--output",type=Path,required=True)
 r.add_argument("--resolution",type=int,choices=(128,192),default=128);r.add_argument("--threads",type=int,choices=(1,2,3,4),default=4)
 return p.parse_args(argv)
def source_archive(a, temp):
 s=a.source_archive or ROOT/"triposr-source.tar"
 if s.is_file(): return s
 if not a.download_assets: raise FileNotFoundError("Use the supplied bundle or --source-archive")
 git=temp/"upstream"; subprocess.run(["git","init","-q",str(git)],check=True)
 subprocess.run(["git","-C",str(git),"fetch","-q","--depth","1","https://github.com/VAST-AI-Research/TripoSR.git",ENGINE],check=True)
 s=temp/"source.tar"
 subprocess.run(["git","-C",str(git),"archive","--format=tar","-o",str(s),ENGINE,"tsr","LICENSE"],check=True)
 return s
def install_wheels(interpreter,house,lock):
 cmd=[interpreter,"-m","pip","--isolated","--disable-pip-version-check"]
 subprocess.run(cmd+["install","--no-index","--no-cache-dir","--only-binary=:all:","--require-hashes",
                    "--find-links",str(house),"-r",str(lock)],check=True)
 subprocess.run(cmd+["check"],check=True)

def install(a):
 if a.wheelhouse:
  if a.reuse_python or not a.assets: raise ValueError("--wheelhouse requires local --assets and no --reuse-python")
  if platform.python_implementation()!="CPython" or sys.version_info[:2]!=(3,11) or sys.platform!="linux" or platform.machine()!="x86_64":
   raise ValueError("--wheelhouse requires CPython 3.11 on Linux x86_64")
  if not a.wheelhouse.is_dir():raise FileNotFoundError("Offline wheelhouse directory not found")
  lock=ROOT/"requirements-linux-x86_64-cp311.lock"
  if not lock.is_file():raise FileNotFoundError("Bundled offline wheel lock not found")
 rt=a.runtime.resolve()
 if rt.exists(): raise FileExistsError("Runtime directory already exists; choose a new directory")
 rt.parent.mkdir(parents=True,exist_ok=True)
 # Temp is a sibling so partially verified assets are never published.
 with tempfile.TemporaryDirectory(prefix="forge-install-",dir=rt.parent) as t:
  tmp=Path(t); stage=tmp/"runtime"; stage.mkdir()
  archive=source_archive(a,tmp);check_file(archive,SOURCE)
  (stage/"vendor").mkdir()
  with tarfile.open(archive) as f:
   for m in f.getmembers():
    parts=pathlib.PurePosixPath(m.name).parts
    if not parts or parts[0] not in ("tsr","LICENSE") or ".." in parts or not (m.isdir() or m.isfile()): raise ValueError("Unsafe upstream entry")
   f.extractall(stage/"vendor")
  for name,(digest,url,rel) in ASSETS.items():
   dest=stage/rel;dest.parent.mkdir(parents=True,exist_ok=True)
   if a.assets: shutil.copyfile(a.assets/name,dest)
   else:
    with contextlib.closing(urllib.request.urlopen(url,timeout=60)) as incoming, dest.open("wb") as out:
     shutil.copyfileobj(incoming,out,1024*1024)
   check_file(dest,digest)
  refs=stage/"hf/hub/models--facebook--dino-vitb16/refs"; refs.mkdir();(refs/"main").write_text(DINO)
  for name in ["runtime.py","worker.py","cpu_probe.py","cpu_loader.py","torchmcubes.py","requirements.txt","manager.py","hardware.py","engine_adapter.py","network_guard.py"]:
   shutil.copyfile(ROOT/name,stage/name)
  # Build venv at its final path because virtualenv scripts embed absolute paths.
  stage.rename(rt)
 try:
  if a.reuse_python:
   interpreter=str(a.reuse_python.absolute())
  else:
   subprocess.run([sys.executable,"-m","venv",str(rt/".venv")],check=True)
   interpreter=str(rt/".venv/bin/python")
   if a.wheelhouse:
    install_wheels(interpreter,a.wheelhouse.resolve(),lock)
   else:
    subprocess.run([interpreter,"-m","pip","install","--index-url","https://download.pytorch.org/whl/cpu","torch==2.5.1","torchvision==0.20.1"],check=True)
    subprocess.run([interpreter,"-m","pip","install","-r",str(rt/"requirements.txt")],check=True)
  subprocess.run([interpreter,"-I","-c","import torch,torchvision,skimage,rembg; assert torch.version.cuda is None"],check=True)
  (rt/"runtime.json").write_text(json.dumps({"python":interpreter,"engine":ENGINE,"weights":WEIGHTS,"external_python":bool(a.reuse_python)},indent=2)+"\n")
 except Exception:
  shutil.rmtree(rt);raise
 print(str(rt))
class CudaWorkerDeadline(TimeoutError):
 """The CUDA model-generation subprocess has been terminated and reaped."""

def cuda_worker_timeout(device):
 if not device.startswith("cuda:"):
  return None
 raw=os.environ.get("FORGE_CUDA_TIMEOUT_SECONDS","0")
 if not raw.isascii() or not raw.isdecimal() or len(raw)>3 or int(raw)>300:
  raise ValueError("FORGE_CUDA_TIMEOUT_SECONDS must be an integer from 0 to 300")
 return int(raw) or None

def run(a, device='cpu', interpreter=None):
 budget=cuda_worker_timeout(device)
 rt=a.runtime.resolve(); metadata=json.loads((rt/"runtime.json").read_text())
 if metadata.get("engine")!=ENGINE or metadata.get("weights")!=WEIGHTS: raise ValueError("Unexpected runtime revision")
 image=a.image.resolve()
 if not image.is_file() or not (0<image.stat().st_size<=20*1024*1024): raise ValueError("Image missing or exceeds 20 MiB")
 for digest,_,rel in ASSETS.values(): check_file(rt/rel,digest)
 output=a.output.resolve();output.mkdir(exist_ok=False)
 env=dict(os.environ,HF_HOME=str(rt/"hf"),HF_HUB_CACHE=str(rt/"hf/hub"),HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",FORGE_MODEL_PATH=str(rt/"model"),U2NET_HOME=str(rt/"mask"),FORGE_CPU_THREADS=str(a.threads),OMP_NUM_THREADS=str(a.threads),OPENBLAS_NUM_THREADS="1",NUMBA_CACHE_DIR=str(rt/"numba"))
 if device=="cpu": env["CUDA_VISIBLE_DEVICES"]=""
 try:
  subprocess.run([interpreter or metadata["python"],"-I",str(rt/"worker.py"),str(rt),str(image),str(output),str(a.resolution),device],
                 env=env,check=True,timeout=budget)
 except subprocess.TimeoutExpired:
  # subprocess.run kills and waits for this worker before propagating timeout.
  raise CudaWorkerDeadline(f"CUDA worker exceeded {budget} seconds") from None
def main():
 a=parse()
 try: (install if a.command=="install" else run)(a)
 except (OSError,ValueError,subprocess.CalledProcessError) as e: raise SystemExit(str(e)) from None
if __name__=="__main__": main()
