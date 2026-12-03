"""Serve the optional Forge interface only on this computer's IPv4 loopback."""
from argparse import ArgumentParser
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import hmac,json,os,secrets,signal,socket,struct,subprocess,sys,threading
MAX_UPLOAD=20*1024*1024
MAX_GLB=8*1024*1024
MIME={"image/jpeg","image/png","image/webp"}
BASE=Path(__file__).resolve().parent

def allowed_host(value,port):return value==f"127.0.0.1:{port}"
def check_upload(origin,expected,token,expected_token,media,length,transfers):
 if origin!=expected or not token or not hmac.compare_digest(token.encode(),expected_token.encode()):
  return 403,"Bu üretim isteği yerel Forge sayfasından gelmedi."
 if transfers or not length or not length.isascii() or not length.isdecimal() or len(length)>10:
  return 400,"Geçerli dosya boyutu gerekli."
 if not 0<int(length)<=MAX_UPLOAD:return 413,"PNG, JPEG veya WebP en fazla 20 MiB olabilir."
 if media not in MIME:return 415,"Yalnız PNG, JPEG veya WebP kabul edilir."
 return None

class LocalServer(ThreadingHTTPServer):
 daemon_threads=True
 request_queue_size=8
 def __init__(self,port,runtime,threads,gpu_python,job_timeout):
  super().__init__(("127.0.0.1",port),Handler)
  self.runtime=runtime;self.threads=threads;self.gpu_python=gpu_python;self.job_timeout=job_timeout
  self.origin=f"http://127.0.0.1:{self.server_port}"
  self.token=secrets.token_urlsafe(32)
  self.job=threading.BoundedSemaphore(1)
  self.connections=threading.BoundedSemaphore(8)
 def process_request(self,request,client_address):
  if not self.connections.acquire(blocking=False):self.shutdown_request(request);return
  try:super().process_request(request,client_address)
  except BaseException:self.connections.release();raise
 def process_request_thread(self,request,client_address):
  try:super().process_request_thread(request,client_address)
  finally:self.connections.release()

class Handler(BaseHTTPRequestHandler):
 def setup(self):
  self.request.settimeout(20);super().setup()
 def log_message(self,format,*args):pass
 def reply(self,status,media,data,headers=None):
  self.send_response(status);self.send_header("Content-Type",media);self.send_header("Content-Length",str(len(data)))
  self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
  self.send_header("Referrer-Policy","no-referrer");self.send_header("Cross-Origin-Resource-Policy","same-origin")
  self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
  for k,v in (headers or {}).items():self.send_header(k,v)
  self.end_headers();self.wfile.write(data)
 def error_json(self,status,message):self.reply(status,"application/json; charset=utf-8",json.dumps({"error":message},ensure_ascii=False).encode())
 def verified_host(self):
  return self.headers.get_all("Host")==[f"127.0.0.1:{self.server.server_port}"]
 def do_GET(self):
  if not self.verified_host():return self.error_json(403,"Yerel Forge adresi gerekli.")
  if self.path=="/":
   data=(BASE/"local_ui.html").read_text().replace("__FORGE_LOCAL_TOKEN__",self.server.token)
   return self.reply(200,"text/html; charset=utf-8",data.encode())
  if self.path=="/app.js":return self.reply(200,"text/javascript; charset=utf-8",(BASE/"local_ui.js").read_bytes())
  if self.path=="/app.css":return self.reply(200,"text/css; charset=utf-8",(BASE/"local_ui.css").read_bytes())
  return self.error_json(404,"Sayfa bulunamadı.")
 def do_POST(self):
  if not self.verified_host():return self.error_json(403,"Yerel Forge adresi gerekli.")
  if self.path!="/generate":return self.error_json(404,"Sayfa bulunamadı.")
  if any(len(self.headers.get_all(h) or [])!=1 for h in ("Origin","Content-Length","Content-Type","X-Forge-Token")):
   return self.error_json(403,"Tek ağ isteği ve yerel bağlantı anahtarı gerekli.")
  issue=check_upload(self.headers["Origin"],self.server.origin,self.headers["X-Forge-Token"],self.server.token,self.headers["Content-Type"],self.headers["Content-Length"],self.headers.get("Transfer-Encoding"))
  if issue:return self.error_json(*issue)
  if not self.server.job.acquire(blocking=False):return self.error_json(429,"Bir üretim sürüyor. Bitince tekrar dene.")
  try:
   with TemporaryDirectory(prefix="forge-local-") as tmp:
    t=Path(tmp);src=t/"input";out=t/"result";left=int(self.headers["Content-Length"])
    try:
     with src.open("wb") as f:
      while left:
       b=self.rfile.read(min(left,65536))
       if not b:return self.error_json(400,"Dosya aktarımı yarıda kaldı.")
       f.write(b);left-=len(b)
    except (TimeoutError,socket.timeout):return self.error_json(408,"Dosya yükleme süresi doldu.")
    rt=self.server.runtime
    args=[sys.executable,str(rt/"manager.py"),"--runtime",str(rt),"--image",str(src),"--output",str(out),"--threads",str(self.server.threads)]
    if self.server.gpu_python:args+=["--gpu-python",self.server.gpu_python]
    with subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True) as proc:
     try:code=proc.wait(timeout=self.server.job_timeout)
     except subprocess.TimeoutExpired:
      try:os.killpg(proc.pid,signal.SIGKILL)
      except ProcessLookupError:pass
      proc.wait();return self.error_json(504,"Üretim süresi doldu.")
    if code:return self.error_json(422,"Model üretilemedi. Görseli ve yerel kurulumu kontrol et.")
    glb=out/"generated.glb"; meta=json.loads((out/"manager.json").read_text())
    if not (28<=glb.stat().st_size<=MAX_GLB) or meta.get("actual_production") is not True:return self.error_json(422,"Geçerli GLB üretilmedi.")
    data=glb.read_bytes()
    if struct.unpack_from("<4sII",data)!=(b"glTF",2,len(data)):return self.error_json(422,"Geçerli GLB üretilmedi.")
    backend=meta.get("selected","")
    if backend!="cpu" and not (backend.startswith("cuda:") and backend[5:].isdecimal()):return self.error_json(422,"Üretim aygıtı doğrulanmadı.")
    self.reply(200,"model/gltf-binary",data,{"Content-Disposition":'attachment; filename="Forge-model.glb"',"X-Forge-Backend":backend,"X-Forge-SHA256":sha256(data).hexdigest()})
  except (BrokenPipeError,ConnectionResetError):pass
  except (OSError,ValueError):self.error_json(500,"Yerel üretim kurulumunu kontrol et.")
  finally:self.server.job.release()

def main():
 p=ArgumentParser(description=__doc__);p.add_argument("--runtime",type=Path,required=True);p.add_argument("--port",type=int,default=8765);p.add_argument("--threads",type=int,choices=(1,2,3,4),default=4);p.add_argument("--gpu-python");p.add_argument("--job-timeout",type=int,default=600)
 a=p.parse_args();rt=a.runtime.resolve()
 if not (rt/"manager.py").is_file() or not (rt/"runtime.json").is_file():p.error("Önce bağımsız Forge çalışma ortamını kur.")
 if not 0<=a.port<=65535 or not 10<=a.job_timeout<=1800:p.error("Bağlantı noktası veya zaman aşımı sınır dışında.")
 with LocalServer(a.port,rt,a.threads,a.gpu_python,a.job_timeout) as srv:
  print(srv.origin,flush=True)
  try:srv.serve_forever()
  except KeyboardInterrupt:pass
if __name__=="__main__":main()
