"""Resource inventory only: no GPU provider, installation, quota or job submission."""
import argparse,json,os,subprocess,sys
from pathlib import Path

def read(root,name):
 try:return (root/name).read_text().strip()
 except OSError:return None

def cpu_budget(affinity,quota):
 if quota:
  fields=quota.split()
  if len(fields)==2 and fields[0]!="max":
   try:
    q,p=map(int,fields)
    if q>0 and p>0:return min(affinity,q/p)
   except ValueError:pass
 return affinity

def mem_value(root,name):
 v=read(root,name)
 return int(v) if v and v.isdecimal() else None

def classify(probe):
 if probe and probe.get("backend")=="cuda" and any(d.get("usable") is True for d in probe.get("devices",[])):
  return "cuda"
 return "cpu"

def gpu_child():
 import torch
 backend="rocm" if torch.version.hip else "cuda" if torch.version.cuda else "cpu"
 info={"backend":backend,"torch_version":torch.__version__,"devices":[]}
 if backend=="cpu":info["reason"]="PyTorch CPU build";return info
 if not torch.cuda.is_available():info["reason"]="No usable device or driver for this PyTorch runtime";return info
 for i in range(torch.cuda.device_count()):
  row={"index":i,"usable":False}
  try:
   p=torch.cuda.get_device_properties(i)
   row.update(name=p.name,total_bytes=p.total_memory)
   t=torch.ones(4,device=f"cuda:{i}");val=t.sum().item();torch.cuda.synchronize(i)
   if val!=4:raise RuntimeError("Tiny compute result was unexpected")
   row["usable"]=True
   if hasattr(torch.cuda,"mem_get_info"):
    try:row["free_bytes"]=torch.cuda.mem_get_info(i)[0]
    except Exception:pass
  except Exception as e:row["reason"]=type(e).__name__
  info["devices"].append(row)
 return info

def inspect_gpu(python,timeout=12):
 try:
  c=subprocess.run([python,"-I",str(Path(__file__).resolve()),"--gpu-child"],timeout=timeout,capture_output=True,text=True,check=True)
  result=json.loads(c.stdout)
  if not isinstance(result,dict):raise ValueError("Invalid response")
  return result
 except subprocess.TimeoutExpired:return {"backend":"unknown","devices":[],"reason":"GPU probe timed out"}
 except (OSError, ValueError, subprocess.CalledProcessError) as e:
  return {"backend":"unknown","devices":[],"reason":f"GPU probe failed: {type(e).__name__}"}

def detect(root=Path("/sys/fs/cgroup"),gpu_probe=None):
 affinity=len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else (os.cpu_count() or 1)
 ck=read(root,"cpu.max")
 cap,used=mem_value(root,"memory.max"),mem_value(root,"memory.current")
 try:
  avail=next(int(x.split()[1])*1024 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
 except (OSError,StopIteration,ValueError):avail=None
 probe=gpu_probe() if gpu_probe else inspect_gpu(sys.executable)
 sg=max(0,cap-used) if cap is not None and used is not None else None
 vals=[x for x in (avail,sg) if x is not None]
 return {"cpu":{"affinity_logical":affinity,"cgroup_cpu_max":ck,"effective_cores":cpu_budget(affinity,ck)},
    "memory":{"host_available_bytes":avail,"cgroup_limit_bytes":cap,"cgroup_used_bytes":used,"cgroup_available_bytes":sg,"effective_available_bytes":min(vals) if vals else None},
    "gpu":probe,"visible_nvidia_device_nodes":sorted(x.name for x in Path("/dev").glob("nvidia[0-9]*")),
    "hardware_candidate":classify(probe),"gpu_model_generation_tested":False}

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--gpu-child",action="store_true",help=argparse.SUPPRESS)
 p.add_argument("--gpu-python",default=sys.executable,help="An explicitly chosen PyTorch interpreter for GPU checks only")
 a=p.parse_args()
 print(json.dumps(gpu_child() if a.gpu_child else detect(gpu_probe=lambda:inspect_gpu(a.gpu_python)),indent=2,ensure_ascii=False))
