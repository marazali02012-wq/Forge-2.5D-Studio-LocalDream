"""Run two real CPU jobs around a worker crash. Uses only an isolated TLS loopback relay."""
import argparse,json,os,secrets,signal,ssl,subprocess,sys,tempfile,threading,time
from hashlib import sha256
from pathlib import Path
from http.client import HTTPSConnection

DIRECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(DIRECT))
from outbound_pilot import make_poll_server
from cold_https_acceptance import inspect

HOST="forge-local-restart.onrender.com"

def fixture_worker(argv):
    import outbound_worker as w
    port,cert,token,runtime=argv
    trust=ssl.create_default_context(cafile=cert)
    def local_request(host,key,path,data=b'',media='application/octet-stream'):
        assert host==HOST
        c=HTTPSConnection('127.0.0.1',int(port),timeout=12,context=trust)
        try:
            c.request('POST',path,data,{'Host':HOST,'Authorization':'Bearer '+key,'Content-Type':media})
            r=c.getresponse()
            return r.status,r.getheader('X-Forge-Job',''),r.getheader('Content-Type'),r.read()
        finally:c.close()
    w.request=local_request
    sys.argv=[sys.argv[0],'--service','--host',HOST,'--runtime',runtime,'--token-file',token]
    return w.main()

class Supervisor(threading.Thread):
    def __init__(self,cmd,log):
        super().__init__(daemon=True)
        self.cmd,self.log=cmd,log
        self.closed=threading.Event()
        self.child=None
    def run(self):
        with self.log.open('ab',buffering=0) as f:
            while not self.closed.is_set():
                child=subprocess.Popen(self.cmd,stdout=f,stderr=f)
                self.child=child
                if self.closed.is_set(): child.terminate()
                code=child.wait()
                if code in (2,78) or self.closed.wait(2): return
    def close(self):
        self.closed.set()
        if self.child and self.child.poll() is None:self.child.terminate()
        self.join(timeout=5)

def wait_ready(server, supervisor, after, pid=None):
    deadline=time.monotonic()+18
    while time.monotonic()<deadline:
        with server.job_lock:
            seen=server.worker_seen
        if supervisor.child and supervisor.child.poll() is None and supervisor.child.pid!=pid and seen and seen>after:
            return supervisor.child.pid
        time.sleep(.1)
    raise RuntimeError('Worker did not reconnect in the test window')

def job(server,context,token,image,destination):
    data=image.read_bytes()
    start=time.monotonic()
    c=HTTPSConnection('127.0.0.1',server.server_port,context=context,timeout=260)
    try:
        c.request('POST','/v1/generate',data,{'Host':HOST,'Origin':'https://'+HOST,
                  'Authorization':'Bearer '+token,'Content-Type':'image/png'})
        r=c.getresponse()
        if r.status!=200:raise RuntimeError(f'HTTP {r.status}')
        body,digest=inspect(r)
    finally:c.close()
    destination.write_bytes(body)
    return {'seconds':round(time.monotonic()-start,3),'http_status':200,'bytes':len(body),
            'input_sha256':sha256(data).hexdigest(),'glb_sha256':digest}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('runtime',type=Path)
    p.add_argument('input',type=Path,nargs=2)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(mode=0o700)
    os.umask(0o077)
    client,worker=secrets.token_hex(32),secrets.token_hex(32)
    with tempfile.TemporaryDirectory(prefix='forge-worker-qa-') as private:
        private=Path(private)
        cert,key,token=(private/n for n in ('cert.pem','key.pem','worker-token'))
        token.write_text(worker+'\n')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
            '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],
            check=True,capture_output=True)
        trust=ssl.create_default_context(cafile=str(cert))
        with make_poll_server(('127.0.0.1',0),HOST,client,worker) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert,key)
            server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            cmd=[sys.executable,__file__,'--fixture-worker',str(server.server_port),str(cert),str(token),str(a.runtime.resolve())]
            supervisor=Supervisor(cmd,a.out/'worker.log')
            start=time.monotonic()
            supervisor.start()
            try:
                first=wait_ready(server,supervisor,start)
                x=job(server,trust,client,a.input[0],a.out/'before.glb')
                crash=time.monotonic()
                os.kill(first,signal.SIGKILL)
                after=wait_ready(server,supervisor,crash,pid=first)
                reconnect=round(time.monotonic()-crash,3)
                y=job(server,trust,client,a.input[1],a.out/'after.glb')
                assert after!=first and x['glb_sha256']!=y['glb_sha256']
                report={'mode':'local_trusted_tls_with_fixture_supervisor','real_production':True,
                    'different_worker_pid':True,'reconnect_seconds':reconnect,'jobs':[x,y],
                    'systemd_host_boot_tested':False,'public_service_deployed':False}
                (a.out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
                print(json.dumps(report),flush=True)
            finally:
                supervisor.close()
                server.shutdown()
                thread.join(timeout=5)

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--fixture-worker':
        raise SystemExit(fixture_worker(sys.argv[2:]))
    main()
