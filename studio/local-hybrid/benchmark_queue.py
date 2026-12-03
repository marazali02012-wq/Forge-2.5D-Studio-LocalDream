"""Actual single-host Forge CPU load check; no extrapolation to simultaneous production."""
import argparse,json,os,secrets,sqlite3,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from benchmark_memory import MemorySamples, snapshot
p=argparse.ArgumentParser();p.add_argument("--runtime",required=True,type=Path);p.add_argument("--output",required=True,type=Path);p.add_argument("--threads",type=int,choices=(1,2,3,4),default=4);p.add_argument("images",type=Path,nargs="+");a=p.parse_args()
if not 2<=len(a.images)<=8:p.error("Use 2–8 real images")
a.output.mkdir(exist_ok=False)
state=a.output/"private";state.mkdir(mode=0o700);tokens=[state/(f"owner-{n}.key") for n in range(len(a.images))]
for file in tokens:
 with file.open("x") as f:f.write(secrets.token_urlsafe(32)+"\n")
 file.chmod(0o600)
q=[sys.executable,str(Path(__file__).with_name("local_queue.py")),"--directory",str(state)]
def submit(pair):
 token,image=pair
 return json.loads(subprocess.check_output(q+["submit","--owner-file",str(token),"--image",str(image)]))["id"]
start=time.monotonic()
with ThreadPoolExecutor(max_workers=len(tokens)) as ex:ids=list(ex.map(submit,zip(tokens,a.images)))
submitted=time.monotonic()-start
rusage_path=a.output/"rusage.json"
monitor=[sys.executable,str(Path(__file__).with_name("benchmark_memory.py")),str(rusage_path)]
cmd=q+["work","--runtime",str(a.runtime),"--threads",str(a.threads),"--drain"]
samples=MemorySamples()
with (a.output/"worker.jsonl").open("w") as f,subprocess.Popen(monitor+cmd,stdout=f,stderr=subprocess.DEVNULL) as worker:
 while worker.poll() is None:
  samples.add(snapshot(worker.pid,a.runtime))
  time.sleep(.25)
 if worker.returncode:raise SystemExit(worker.returncode)
memory=samples.summary()
memory.update(json.loads(rusage_path.read_text()))
memory["sample_every_seconds"]=.25
memory["coverage_ok"]=memory["distinct_inference_processes"]>=len(a.images) and memory["complete_rss_samples"]>0
rows=[]
for n,(token,jid) in enumerate(zip(tokens,ids),1):
 o=a.output/f"{n:02}.glb"
 record=json.loads(subprocess.check_output(q+["result","--owner-file",str(token),"--id",jid,"--output",str(o)]))
 assert record["state"]=="done" and record["report"]["real"]
 rows.append({"model":a.images[n-1].stem,"file":o.name,**record["report"]})
with sqlite3.connect(state/"jobs.sqlite3") as db:stamps=db.execute("select started,ended from jobs order by seq").fetchall()
serial=all(x[1]<=y[0] for x,y in zip(stamps,stamps[1:]))
wall=stamps[-1][1]-stamps[0][0]
result={"jobs":rows,"submissions_seconds":submitted,"cpu_threads":a.threads,"production_window_seconds":wall,"observed_serial":serial,"per_job_seconds":[round(b-a,3) for a,b in stamps],"memory":memory}
print(json.dumps(result,indent=2))
if not memory["coverage_ok"]:raise SystemExit("GLBs generated, but process memory coverage is incomplete.")
