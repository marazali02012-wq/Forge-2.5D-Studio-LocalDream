"""Start a loopback-only TLS reproduction of the proposed Forge paths.

Provide the branch checkout, a new private work directory containing cert.pem and
key.pem for the test hostname, an installed CPU runtime, and the pinned root HTML.
Only the AUTH/transport are local fixtures: the declared WorkerHandler runs TripoSR.
Do not use this server, its local tokens, or its TLS key outside acceptance tests.
"""
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from secrets import token_hex
from threading import Thread
from ssl import SSLContext,PROTOCOL_TLS_SERVER
import json,os,sys,time

os.umask(0o077)

src,folder,runtime,base=(Path(x) for x in sys.argv[1:5])
sys.path.insert(0,str(src/'studio/direct-cpu'))
from release.build_static_pilot import package
from editor_ui.invite import HOST,MAIN_SESSION,MAIN_GENERATE,MAIN_ORIGIN
from serve_static import Server
from render_upstash_pilot import make_app
from upstash_relay import WorkerHandler
if folder.stat().st_mode & 0o077:
    raise SystemExit('Use a private directory (0700).')
style=folder/'dist'
manifest=package(base.read_bytes(),style)
worker_host='forge-local-7862.preview.box.upstash.com'
worker_key=token_hex(32)
worker=Server(('127.0.0.1',0),runtime,worker_key.encode(),'https://'+worker_host,{worker_host},4)
worker.RequestHandlerClass=WorkerHandler
class LocalEdge(HTTPConnection):
    def request(self, method, url, body=None, headers=None, *, encode_chunked=False):
        return super().request(method,url,body,{**(headers or {}),"Host":worker_host},encode_chunked=encode_chunked)
def local_conn(timeout): return LocalEdge("127.0.0.1",worker.server_port,timeout=timeout)
Thread(target=worker.serve_forever,daemon=True).start()

def make_session():
    token=token_hex(32)
    relay=make_app(('127.0.0.1',0),HOST,{
        'FORGE_ACTIVATE_PILOT':'1','FORGE_PILOT_MODE':'cold','FORGE_STUDIO_MAIN_REWRITE':'1',
        'FORGE_STUDIO_INVITE':token,'FORGE_STUDIO_INVITE_EXPIRES':str(int(time.time())+580),
        'FORGE_RELAY_CLIENT_TOKEN':token_hex(32),'FORGE_WORKER_TOKEN':worker_key,
        'FORGE_UPSTASH_HOST':worker_host,'FORGE_UPSTASH_BASIC_PAIR':'local:test',
    })
    relay.open_probe=local_conn
    relay.open_upstream=lambda:local_conn(240)
    Thread(target=relay.serve_forever,daemon=True).start()
    return token,relay
tokens,relays=zip(*(make_session() for _ in range(3)))
class Front(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_GET(self):
        p={'/':'index.html','/3d-test/':'3d-test/index.html'}.get(self.path)
        if not p: return self.send_error(404)
        data=(style/p).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type','text/html')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_POST(self):
        demo=self.headers.get('X-Local-Test-Run')
        if self.path not in (MAIN_SESSION,MAIN_GENERATE) or demo not in ('0','1','tamper'):
            return self.send_error(404)
        body=self.rfile.read(int(self.headers['Content-Length']))
        if demo=='tamper' and self.path==MAIN_SESSION:
            demo='2'
        with (folder/'inputs.jsonl').open('a') as f:
            if self.path==MAIN_GENERATE: f.write(json.dumps({'job':demo,'bytes':len(body),'sha256':sha256(body).hexdigest()})+'\n')
        c=HTTPConnection('127.0.0.1',relays[int(demo) if demo!='tamper' else 2].server_port,timeout=265)
        try:
            headers={k:v for k,v in self.headers.items() if k in ('Origin','Sec-Fetch-Site','Cookie','Content-Type')}
            c.request('POST',self.path,body,{**headers,'Host':HOST})
            r=c.getresponse(); data=r.read()
            self.send_response(r.status)
            for k,v in r.getheaders():
                if k not in ('Date','Server'):
                    self.send_header(k,('0'*64 if k=='X-Forge-GLB-SHA256' and demo=='tamper' else v))
            self.end_headers(); self.wfile.write(data)
        finally: c.close()

front=ThreadingHTTPServer(('127.0.0.1',0),Front)
tls=SSLContext(PROTOCOL_TLS_SERVER)
tls.load_cert_chain(folder/'cert.pem',folder/'key.pem')
front.socket=tls.wrap_socket(front.socket,server_side=True)
with (folder/'session.json').open('x') as f:
    json.dump({'port':front.server_port,'tokens':tokens,'baseline':manifest['root_sha256'],'origin':MAIN_ORIGIN},f)
front.serve_forever()
