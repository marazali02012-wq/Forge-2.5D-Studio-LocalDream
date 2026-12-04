"""Opt-in Forge CPU endpoint for the existing R70.34 static GLB button."""
import argparse
from hashlib import sha256
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

LIMIT_IN, LIMIT_OUT = 5 * 1024 * 1024, 8_000_000
COMPUTE_SECONDS = 210
MIME = {"image/png", "image/jpeg", "image/webp"}
LIVE = "https://forge-r70-editor-preview.onrender.com"

class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 8

    def __init__(self, address, runtime, token, origin, hosts, threads):
        super().__init__(address, Handler)
        self.runtime, self.token, self.origin, self.hosts, self.threads = runtime, token, origin, hosts, threads
        self.slots, self.compute = threading.BoundedSemaphore(6), threading.Lock()

    def process_request(self, request, addr):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, addr)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, addr):
        try:
            super().process_request_thread(request, addr)
        finally:
            self.slots.release()

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(18)
        super().setup()

    def log_message(self, *_):
        pass

    def one(self, key):
        values = self.headers.get_all(key) or []
        return values[0] if len(values) == 1 else None

    def host_ok(self):
        return self.one("Host") in self.server.hosts

    def reply(self, code, body, media, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", media)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Vary", "Origin")
        if self.one("Origin") == self.server.origin:
            self.send_header("Access-Control-Allow-Origin", self.server.origin)
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def info(self, code, **data):
        return self.reply(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def authorized(self):
        auth = self.one("Authorization") or ""
        return len(auth)<=135 and hmac.compare_digest(auth.encode(), b"Bearer "+self.server.token)

    def do_GET(self):
        if not self.host_ok():
            return self.info(403, error="Sunucu adresi uyuşmuyor.")
        if self.path == "/health":
            return self.info(200, service="forge-triposr-cpu", route="static-v1", busy=self.server.compute.locked())
        return self.info(404, error="Bulunamadı.")

    def do_OPTIONS(self):
        if (self.path != "/v1/generate" or not self.host_ok() or self.one("Origin")!=self.server.origin
                or self.one("Access-Control-Request-Method")!="POST"):
            return self.info(403, error="Köken veya rota kabul edilmedi.")
        return self.reply(204, b"", "text/plain", {
            "Access-Control-Allow-Methods":"POST", "Access-Control-Allow-Headers":"Authorization, Content-Type"})

    def do_POST(self):
        if not self.host_ok() or self.one("Origin") != self.server.origin:
            return self.info(403, error="Yükleme yalnız izinli Forge editöründen kabul edilir.")
        if not self.authorized():
            return self.info(401, error="Üretim anahtarı geçersiz.")
        if self.path != "/v1/generate":
            return self.info(404, error="Bu özel CPU denemesi yalnız statik GLB üretir. Animasyonlu üretim bağlı değil.")
        content = self.one("Content-Type")
        if content not in MIME:
            return self.info(415, error="PNG, JPEG veya WebP seç.")
        n = self.one("Content-Length")
        if self.headers.get_all("Transfer-Encoding") or not n or not re.fullmatch(r"[0-9]{1,8}", n):
            return self.info(400, error="Dosya boyutu doğrulanamadı.")
        amount = int(n)
        if not 0 < amount <= LIMIT_IN:
            return self.info(413, error="Fotoğraf en fazla 5 MiB olabilir.")
        if not self.server.compute.acquire(blocking=False):
            return self.info(429, error="Motor başka bir işte. Kuyruğa alınmadı; sonra tekrar dene.")
        try:
            data = self.rfile.read(amount)
            if len(data) != amount:
                return self.info(400, error="Fotoğraf yüklemesi eksik.")
            start=time.monotonic()
            with tempfile.TemporaryDirectory(prefix="forge-direct-") as work:
                folder=Path(work); photo=folder/"image"; output=folder/"out"
                photo.write_bytes(data)
                child = subprocess.Popen(
                    [sys.executable,str(self.server.runtime/"manager.py"),"--runtime",str(self.server.runtime),
                     "--image",str(photo),"--output",str(output),"--device","cpu","--threads",str(self.server.threads)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                    env={k:v for k,v in os.environ.items() if k!="FORGE_DIRECT_TOKEN"}|{"FORGE_CPU_LOW_MEMORY":"1"})
                try:
                    code=child.wait(timeout=COMPUTE_SECONDS)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL); child.wait()
                    return self.info(504, error="Üretim süre sınırında durduruldu. Yeni bir iş sıraya eklenmedi.")
                if code:
                    return self.info(422, error="Bu görselden model üretilemedi.")
                meta=json.loads((output/"manager.json").read_text())
                model=output/"generated.glb"
                if meta.get("actual_production") is not True or meta.get("selected")!="cpu" or not 28<=model.stat().st_size<=LIMIT_OUT:
                    raise ValueError("Unverified output")
                glb=model.read_bytes()
                if struct.unpack_from("<4sII",glb)!=(b"glTF",2,len(glb)):
                    raise ValueError("Invalid GLB")
            return self.reply(200,glb,"model/gltf-binary",{
                "X-Forge-GLB-SHA256":sha256(glb).hexdigest(),
                "Server-Timing":f'cpu;dur={1000*(time.monotonic()-start):.0f}',
                "Access-Control-Expose-Headers":"X-Forge-GLB-SHA256, Server-Timing"})
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            return
        except (ValueError, OSError):
            return self.info(500, error="Üretim çıktısı doğrulanamadı.")
        finally:
            self.server.compute.release()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime",required=True,type=Path)
    p.add_argument("--port",type=int,default=7860)
    p.add_argument("--bind",choices=("127.0.0.1","0.0.0.0"),default="127.0.0.1")
    p.add_argument("--editor-origin",default=LIVE)
    p.add_argument("--host",action="append",help="Exact approved Host header from the TLS proxy")
    p.add_argument("--behind-https-proxy",action="store_true")
    p.add_argument("--threads",type=int,choices=(1,2,3,4),default=4)
    a=p.parse_args()
    token=os.getenv("FORGE_DIRECT_TOKEN","")
    if not re.fullmatch(r"[a-f0-9]{64}",token):
        p.error("FORGE_DIRECT_TOKEN must contain 32 random bytes encoded as lower-case hex.")
    origin=urlsplit(a.editor_origin)
    if not origin.hostname or origin.username or origin.password or origin.path or origin.query or origin.fragment or not (
            origin.scheme=="https" or (origin.scheme=="http" and origin.hostname=="127.0.0.1" and a.bind=="127.0.0.1")):
        p.error("An exact HTTPS editor origin (or loopback QA origin) is required.")
    if a.bind=="0.0.0.0" and (not a.behind_https_proxy or not a.host or a.editor_origin!=LIVE):
        p.error("Non-loopback requires the approved HTTPS reverse proxy host and live Forge origin.")
    rt=a.runtime.resolve()
    if not (rt/"runtime.json").is_file() or not (rt/"manager.py").is_file():
        p.error("A verified CPU runtime is required.")
    with Server((a.bind,a.port),rt,token.encode(),a.editor_origin,a.host or [f"127.0.0.1:{a.port}"],a.threads) as app:
        app.serve_forever()

if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
