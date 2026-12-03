"""Inject a sleeping GPU worker and test actual timeout/cleanup with real CPU output."""
import argparse
import hashlib
from pathlib import Path
import json
import os
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import manager

p = argparse.ArgumentParser(description=__doc__)
for name in ("runtime","image","output"):
    p.add_argument(name,type=Path)
a = p.parse_args()
installed=a.runtime.resolve()
output=a.output.resolve()
expected="91847ea377d070807b2de5b067a2b18fdab3fb469d2d56c5eff4013836a42778"

with TemporaryDirectory(prefix=".forge-timeout-test-",dir=output.parent) as tmp:
    shadow=Path(tmp)
    for item in installed.iterdir():
        if item.name in ("worker.py","numba"): continue
        (shadow/item.name).symlink_to(item)
    (shadow/"stock-worker.py").symlink_to(installed/"worker.py")
    pid_file=shadow/"cuda-pid.txt"
    (shadow/"worker.py").write_text("""import os,sys,time
from pathlib import Path
root=Path(sys.argv[1])
if sys.argv[-1].startswith('cuda:'):
    (root/'cuda-pid.txt').write_text(str(os.getpid()))
    (Path(sys.argv[3])/'partial-do-not-publish').touch()
    time.sleep(60)
    raise AssertionError('Deadline did not stop the sleeping fixture')
os.execv(sys.executable,[sys.executable,'-I',str(root/'stock-worker.py'),*sys.argv[1:]])
""")
    probe={"backend":"cuda","torch_version":"injected","devices":[{"index":0,"usable":True}]}
    raw_args=["manager.py","--runtime",str(shadow),"--image",str(a.image.resolve()),
              "--output",str(output),"--gpu-python",sys.executable,"--threads","4"]
    with patch.object(sys,"argv",raw_args),patch.object(manager,"inspect_gpu",return_value=probe),         patch.dict(os.environ,{"FORGE_CUDA_TIMEOUT_SECONDS":"2","FORGE_CPU_LOW_MEMORY":"1"}):
        manager.main()
    pid=int(pid_file.read_text())
    try: os.kill(pid,0)
    except ProcessLookupError: pass
    else: raise AssertionError("Timed out subprocess was not reaped")
    assert not (output/"partial-do-not-publish").exists()
    status=json.loads((output/"manager.json").read_text())
    report=json.loads((output/"report.json").read_text())
    with (output/"generated.glb").open("rb") as stream: digest=hashlib.file_digest(stream,"sha256").hexdigest()
    assert status["first_selected"]=="cuda:0" and status["selected"]=="cpu"
    assert status["fallback_reason"]=="cuda_worker_timeout"
    assert report["real_generation"] is True and digest==expected
    print(json.dumps({"gpu_hang_injected":True,"physical_gpu_tested":False,"worker_reaped":True,
                      "partial_published":False,"fallback_reason":status["fallback_reason"],
                      "real_cpu_glb":True,"cuda_deadline_seconds":2,"cpu_seconds":report["worker_wall_seconds"],
                      "sha256":digest,"triangle_count":report["faces"],"network_guard":report["network_guard"]},indent=2))
