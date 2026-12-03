"""H07 candidate: private single-host job spool with distinct owners and bounded workers."""
import argparse,contextlib,hashlib,json,os,secrets,shutil,signal,sqlite3,struct,subprocess,sys,time
from pathlib import Path
MAX_IMAGE=20*1024*1024
MAX_GLB=8*1024*1024
class CapacityError(RuntimeError): pass

class Queue:
 def __init__(self,path,max_active=8,per_owner=2,worker_slots=1,max_retained=24):
  if not 1<=per_owner<=max_active<=max_retained<=64 or not 1<=worker_slots<=max_active:raise ValueError("Bad queue limits")
  self.path=Path(path);self.limits=(max_active,per_owner,worker_slots,max_retained)
  with self.db() as c:
   c.execute("PRAGMA journal_mode=WAL")
   c.executescript("""
   CREATE TABLE IF NOT EXISTS limits (id INTEGER PRIMARY KEY CHECK(id=1), active INTEGER, owner INTEGER, workers INTEGER, retained INTEGER);
   CREATE TABLE IF NOT EXISTS jobs (
     seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, owner TEXT NOT NULL, state TEXT NOT NULL,
     created REAL NOT NULL, started REAL, ended REAL, image BLOB, glb BLOB, report TEXT);
   CREATE INDEX IF NOT EXISTS queue_order ON jobs(state,seq);
   """)
   c.execute("INSERT OR IGNORE INTO limits VALUES(1,?,?,?,?)",self.limits)
   if tuple(c.execute("SELECT active,owner,workers,retained FROM limits").fetchone())!=self.limits:raise ValueError("Queue limits mismatch")
 @contextlib.contextmanager
 def db(self):
  c=sqlite3.connect(self.path,timeout=8)
  try:yield c
  finally:c.close()
 @staticmethod
 def owner(token):
  if not isinstance(token,str) or not token or len(token)>128:raise ValueError("Invalid owner token")
  return hashlib.sha256(token.encode()).hexdigest()
 def submit(self,token,data):
  if not 0<len(data)<=MAX_IMAGE:raise ValueError("Upload outside allowed size")
  key=self.owner(token);jid=secrets.token_hex(16);a,o,_,r=self.limits
  with self.db() as c:
   c.execute("BEGIN IMMEDIATE")
   active=c.execute("SELECT count(*) FROM jobs WHERE state IN ('pending','running')").fetchone()[0]
   own=c.execute("SELECT count(*) FROM jobs WHERE owner=? AND state IN ('pending','running')",(key,)).fetchone()[0]
   total=c.execute("SELECT count(*) FROM jobs").fetchone()[0]
   if active>=a or own>=o or total>=r:raise CapacityError("Queue or owner quota is full")
   c.execute("INSERT INTO jobs(id,owner,state,created,image) VALUES(?,?,'pending',?,?)",(jid,key,time.time(),data));c.commit()
  return jid
 def claim(self):
  with self.db() as c:
   c.execute("BEGIN IMMEDIATE")
   active=c.execute("SELECT count(*) FROM jobs WHERE state='running'").fetchone()[0]
   if active>=self.limits[2]:return None
   row=c.execute("SELECT id,image FROM jobs WHERE state='pending' ORDER BY seq LIMIT 1").fetchone()
   if not row:return None
   c.execute("UPDATE jobs SET state='running',started=? WHERE id=?",(time.time(),row[0]));c.commit()
   return row
 def list_owned(self,token):
  with self.db() as c:
   rows=c.execute("SELECT id,state,created FROM jobs WHERE owner=? ORDER BY seq DESC LIMIT ?",(self.owner(token),self.limits[3])).fetchall()
  return [{"id":jid,"state":state,"created":created} for jid,state,created in rows]
 def status(self,token,jid):
  with self.db() as c:
   row=c.execute("SELECT state FROM jobs WHERE id=? AND owner=?",(jid,self.owner(token))).fetchone()
   return row[0] if row else None
 def result(self,token,jid):
  with self.db() as c:
   row=c.execute("SELECT state,glb,report FROM jobs WHERE id=? AND owner=?",(jid,self.owner(token))).fetchone()
   if row:return row[0],row[1],json.loads(row[2]) if row[2] else None
 def finish(self,jid,glb,report):
  if glb is not None and len(glb)>MAX_GLB:raise ValueError("Output exceeds storage limit")
  with self.db() as c:
   r=c.execute("UPDATE jobs SET state=?,ended=?,image=NULL,glb=?,report=? WHERE id=? AND state='running'",("done" if glb is not None else "failed",time.time(),glb,json.dumps(report),jid));c.commit();return r.rowcount==1
 def abort_abandoned(self):
  # Called only by work() under the exclusive inference fence.
  with self.db() as c:
   r=c.execute("UPDATE jobs SET state='failed',ended=?,image=NULL,glb=NULL,report=? WHERE state='running'",(time.time(),'{"error":"interrupted worker"}'))
   c.commit()
   return r.rowcount
 def reap(self,seconds):
  with self.db() as c:
   r=c.execute("UPDATE jobs SET state='failed',ended=?,image=NULL,report=? WHERE state='running' AND started<?",(time.time(),'{"error":"interrupted worker"}',time.time()-seconds));c.commit();return r.rowcount
 def prune(self,seconds):
  if seconds<3600:raise ValueError("Retention must be at least an hour")
  with self.db() as c:
   r=c.execute("DELETE FROM jobs WHERE state IN ('done','failed') AND ended<?",(time.time()-seconds,));c.commit();return r.rowcount

@contextlib.contextmanager
def work_scratch(path):
 path.mkdir(mode=0o700)
 try:yield path
 finally:shutil.rmtree(path)

def work(q,runtime,threads=2,timeout=600,gpu_python=None):
 import fcntl
 # One local worker process by default: serial production avoids concurrent model replicas.
 with q.path.with_suffix(".worker.lock").open("a") as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:return {"state":"worker_busy"}
  scratch=q.path.with_suffix(".work")
  if scratch.is_symlink():raise ValueError("Queue work directory cannot be a symlink")
  if scratch.exists():shutil.rmtree(scratch)
  q.abort_abandoned()
  job=q.claim()
  if job is None:return {"state":"idle"}
  jid,data=job
  try:
   with work_scratch(scratch) as t:
    image=t/"input";image.write_bytes(data);output=t/"output"
    cmd=[sys.executable,str(runtime/"manager.py"),"--runtime",str(runtime),"--image",str(image),"--output",str(output),"--threads",str(threads)]
    if gpu_python:cmd.extend(["--gpu-python",gpu_python])
    guard=[sys.executable,str(Path(__file__).resolve().with_name("queue_guard.py")),str(timeout),*cmd]
    with subprocess.Popen(guard,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                          start_new_session=True,pass_fds=(lock.fileno(),)) as p:
     try:code=p.wait(timeout=timeout+3)
     except BaseException:
      try:os.killpg(p.pid,signal.SIGKILL)
      except ProcessLookupError:pass
      p.wait();raise
    if code:raise RuntimeError("Production failed")
    meta=json.loads((output/"manager.json").read_text())
    glb=output/"generated.glb"
    if not 28<=glb.stat().st_size<=MAX_GLB or meta.get("actual_production") is not True:raise ValueError("Output not verified")
    raw=glb.read_bytes()
    if struct.unpack_from("<4sII",raw)!=(b"glTF",2,len(raw)):raise ValueError("Invalid GLB")
    report={"id":jid,"device":meta["selected"],"real":True,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
    trace=json.loads((output/"report.json").read_text())
    if trace.get("cpu_weights_loader") in ("stock","mmap"):
     report["cpu_weights_loader"]=trace["cpu_weights_loader"]
    if not q.finish(jid,raw,report):raise RuntimeError("Job was no longer active")
    return {"state":"done",**report}
  except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as err:
   q.finish(jid,None,{"error":type(err).__name__});return {"state":"failed","id":jid,"error":type(err).__name__}
  except KeyboardInterrupt:
   q.finish(jid,None,{"error":"worker stopped"});raise

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--directory",type=Path,required=True)
 cmd=p.add_subparsers(dest="mode",required=True)
 x=cmd.add_parser("token");x.add_argument("--owner-file",type=Path,required=True)
 x=cmd.add_parser("submit");x.add_argument("--owner-file",type=Path,required=True);x.add_argument("--image",type=Path,required=True)
 x=cmd.add_parser("result");x.add_argument("--owner-file",type=Path,required=True);x.add_argument("--id",required=True);x.add_argument("--output",type=Path)
 x=cmd.add_parser("work");x.add_argument("--runtime",type=Path,required=True);x.add_argument("--threads",type=int,choices=(1,2,3,4),default=2);x.add_argument("--gpu-python");x.add_argument("--drain",action="store_true")
 x=cmd.add_parser("prune");x.add_argument("--hours",type=int,required=True)
 a=p.parse_args();os.umask(0o077)
 if a.mode=="token":
  with a.owner_file.open("x") as f:f.write(secrets.token_urlsafe(32)+"\n")
  return
 directory=a.directory.resolve();directory.mkdir(parents=True,exist_ok=True)
 if directory.stat().st_mode&0o077:p.error("Queue directory must not be publicly readable; use chmod 700")
 q=Queue(directory/"jobs.sqlite3")
 try:
  if a.mode=="submit":
   if not 0<a.image.stat().st_size<=MAX_IMAGE:raise ValueError("Invalid image size")
   print(json.dumps({"id":q.submit(a.owner_file.read_text().strip(),a.image.read_bytes())}))
  elif a.mode=="result":
   row=q.result(a.owner_file.read_text().strip(),a.id)
   if not row:raise ValueError("Job not found for this owner")
   s,g,r=row
   if a.output:
    if s!="done":raise ValueError("Job is not complete")
    with a.output.open("xb") as f:f.write(g)
   print(json.dumps({"state":s,"report":r}))
  elif a.mode=="work":
   rt=a.runtime.resolve()
   if not (rt/"manager.py").is_file():raise ValueError("Forge runtime not found")
   while True:
    x=work(q,rt,a.threads,gpu_python=a.gpu_python);print(json.dumps(x),flush=True)
    if not a.drain or x["state"] in ("idle","worker_busy"):break
  else: print(json.dumps({"pruned":q.prune(a.hours*3600)}))
 except (OSError,ValueError,CapacityError) as e:raise SystemExit(str(e)) from None
if __name__=="__main__":main()
