"""TEST ONLY: inject a CUDA OOM control record; run a real, network-isolated CPU job."""
import argparse,json,subprocess
from pathlib import Path
import manager
from runtime import run
p=argparse.ArgumentParser(description=__doc__);p.add_argument("runtime",type=Path);p.add_argument("image",type=Path);p.add_argument("output",type=Path);p.add_argument("reference_glb",type=Path);a=p.parse_args()
a.device="auto";a.threads=4;a.resolution=128
calls=[]
def control(a,device,interpreter):
 calls.append(device)
 if device=="cuda:0":
  a.output.mkdir(exist_ok=False)
  (a.output/"partial-only-do-not-publish").write_text("injected test")
  (a.output/"backend-failure.json").write_text('{"device":"cuda:0","reason":"cuda_out_of_memory"}')
  raise subprocess.CalledProcessError(1,"injected-branch")
 return run(a,device,interpreter)
manager.run=control
selected,reason=manager.run_attempt(a,"cuda:0",None)
assert calls==["cuda:0","cpu"] and selected=="cpu" and reason=="cuda_out_of_memory"
assert not (a.output/"partial-only-do-not-publish").exists()
d=json.loads((a.output/"report.json").read_text());assert d["device"]=="cpu" and d["real_generation"] is True
assert (a.output/"generated.glb").read_bytes()==a.reference_glb.read_bytes()
print(json.dumps({"fault":"injected_cuda_oom_no_physical_GPU","real_cpu_production":True,"attempts":calls,"fallback_reason":reason,"reference_glb_exact":True,"triangles":d["faces"],"network_guard":d["network_guard"]},indent=2))
