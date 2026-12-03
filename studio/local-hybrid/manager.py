"""One local job entry point for verified CPU runtime or a separately provided CUDA environment."""
import argparse,json,tempfile,subprocess,shutil
from pathlib import Path
from hardware import inspect_gpu
from runtime import run
from engine_adapter import asset_paths
def choose_device(preference, probe):
 if preference=="cpu":return "cpu"
 available=[] if probe.get("backend")!="cuda" else [d for d in probe.get("devices",[]) if d.get("usable") is True and type(d.get("index")) is int and d["index"]>=0]
 if available:return "cuda:"+str(max(available,key=lambda d:d.get("free_bytes",0))["index"])
 if preference=="cuda":raise ValueError("CUDA was requested but no functioning CUDA device was detected")
 return "cpu"
def fallback_eligible(preference,device,detail):
 return preference=="auto" and device.startswith("cuda:") and isinstance(detail,dict) and detail.get("device")==device and detail.get("reason") in ("cuda_unavailable","cuda_out_of_memory")

def run_attempt(a,device,interpreter):
 try:
  run(a,device,interpreter)
 except subprocess.CalledProcessError:
  f=a.output/"backend-failure.json"
  detail=json.loads(f.read_text()) if f.is_file() and f.stat().st_size<=4096 else None
  if not fallback_eligible(a.device,device,detail):raise
  # Clear only the private current job directory before the single real CPU retry.
  shutil.rmtree(a.output)
  run(a,"cpu",None)
  return "cpu",detail["reason"]
 return device,None

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--runtime",required=True,type=Path);p.add_argument("--image",required=True,type=Path);p.add_argument("--output",required=True,type=Path)
 p.add_argument("--engine",choices=("triposr","hunyuan-shape"),default="triposr");p.add_argument("--engine-assets",type=Path)
 p.add_argument("--device",choices=("auto","cpu","cuda"),default="auto");p.add_argument("--gpu-python",help="Existing local Python with CUDA-enabled PyTorch and matching dependencies")
 p.add_argument("--resolution",type=int,choices=(128,192),default=128);p.add_argument("--threads",type=int,choices=(1,2,3,4),default=4);a=p.parse_args()
 out=a.output.resolve()
 try:
  if out.exists():raise FileExistsError("Output already exists")
  metadata=json.loads((a.runtime.resolve()/"runtime.json").read_text()); candidate=a.gpu_python or metadata["python"]
  probe={"backend":"not_probed","devices":[]} if a.device=="cpu" else inspect_gpu(candidate)
  if a.engine=="hunyuan-shape":
   if not a.engine_assets or not a.gpu_python:raise ValueError("Hunyuan needs an explicit local asset folder and CUDA Python environment")
   asset_paths(a.engine_assets)
   if a.device=="cpu":raise ValueError("The optional Hunyuan shape engine does not support this CPU mode")
   device=choose_device("cuda",probe)
  else:device=choose_device(a.device,probe)
  out.parent.mkdir(parents=True,exist_ok=True)
  with tempfile.TemporaryDirectory(prefix=".forge-job-",dir=out.parent) as t:
   a.output=Path(t)/"result"
   requested_backend=device
   if a.engine=="hunyuan-shape":
    if not a.image.is_file() or not 0<a.image.stat().st_size<=20*1024*1024:raise ValueError("Image missing or outside size limit")
    a.output.mkdir()
    subprocess.run([candidate,"-I",str(Path(__file__).with_name("engine_adapter.py")),device,str(a.engine_assets.resolve()),str(a.image.resolve()),str(a.output)],check=True)
    fallback=None
   else:device,fallback=run_attempt(a,device,candidate if device.startswith("cuda:") else None)
   result=json.loads((a.output/"report.json").read_text())
   if result.get("device")!=device or result.get("real_generation") is not True:raise ValueError("Backend report does not match requested real production")
   (a.output/"manager.json").write_text(json.dumps({"engine":a.engine,"requested":a.device,"selected":device,"gpu_probe":probe,"first_selected":requested_backend,"fallback_reason":fallback,"actual_production":True},indent=2)+"\n")
   if out.exists():raise FileExistsError("Output became occupied")
   a.output.rename(out)
 except (OSError,ValueError,subprocess.CalledProcessError) as e:raise SystemExit(str(e)) from None
if __name__=="__main__":main()
