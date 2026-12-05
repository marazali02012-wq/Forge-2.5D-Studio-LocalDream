"""Run Forge jobs through authorized outbound TLS; no public worker port."""
import argparse
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time

from cold_https_acceptance import token_from, EvidenceError
from serve_static import LIMIT_IN, LIMIT_OUT, MIME
from upstash_relay import KEY


def run_job(runtime, image):
    with tempfile.TemporaryDirectory(prefix='forge-outbound-') as folder:
        img = Path(folder)/'image'
        out = Path(folder)/'out'
        img.write_bytes(image)
        cmd = [sys.executable,str(runtime/'manager.py'),'--runtime',str(runtime),
               '--image',str(img),'--output',str(out),'--device','cpu','--threads','2']
        with subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              start_new_session=True, env=os.environ | {'FORGE_CPU_LOW_MEMORY':'1'}) as child:
            try:
                if child.wait(timeout=195):
                    return None
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL)
                child.wait()
                return None
        meta = json.loads((out/'manager.json').read_text())
        glb = out/'generated.glb'
        if meta.get('actual_production') is not True or meta.get('selected') != 'cpu':
            return None
        if not 28 <= glb.stat().st_size <= LIMIT_OUT:
            return None
        data = glb.read_bytes()
        if struct.unpack_from('<4sII',data) != (b'glTF',2,len(data)):
            return None
        return data


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(host, key, path, data=b'', media='application/octet-stream'):
    req = Request(f'https://{host}{path}',data=data,method='POST',
                  headers={'Authorization':'Bearer '+key,'Content-Type':media})
    opener = build_opener(NoRedirect())
    try:
        r = opener.open(req,timeout=12)
    except HTTPError as error:
        r = error
    with r:
        return r.status, r.headers.get('X-Forge-Job') or '', r.headers.get('Content-Type'), r.read(LIMIT_IN+1)


def run_worker(host, key, runtime, *, service=False, wait_seconds=330):
    deadline = None if service else time.monotonic()+wait_seconds
    connected = False
    while deadline is None or time.monotonic()<deadline:
        try:
            code,job,media,image=request(host,key,'/v1/worker/claim')
        except (OSError,HTTPException):
            if connected:
                print('OUTBOUND_RECONNECTING',flush=True)
                connected=False
            time.sleep(4)
            continue
        if code==204:
            if not connected:
                print('OUTBOUND_CONNECTED',flush=True)
                connected=True
            time.sleep(2)
            continue
        if code in (429,502,503,504):
            if connected:
                print('OUTBOUND_RECONNECTING',flush=True)
                connected=False
            time.sleep(4)
            continue
        if code!=200 or not re.fullmatch(r'[a-f0-9]{32}',job) or media not in MIME or not 0<len(image)<=LIMIT_IN:
            print('NOT_ACCEPTED',code,flush=True)
            return 78 if service else 2
        print('WORK_ACCEPTED',flush=True)
        try:
            result=run_job(runtime,image)
        except (OSError,ValueError):
            result=None
        action='result' if result is not None else 'fail'
        try:
            code,_,_,_=request(host,key,'/v1/worker/'+action+'/'+job,result or b'', 'model/gltf-binary')
        except (OSError,HTTPException):
            # The relay may have received an acknowledgement; never resend a user's file.
            print('RESULT_UNCONFIRMED',flush=True)
            if not service:
                return 3
            time.sleep(4)
            continue
        print('RESULT',code,'GLB' if result is not None else 'FAIL',flush=True)
        if not service:
            return 0 if code==204 and result is not None else 3
        if code in (401,403):
            return 78
    print('NO_JOB',flush=True)
    return 4


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host',required=True)
    p.add_argument('--runtime',required=True,type=Path)
    p.add_argument('--wait-seconds',default=330,type=int,choices=range(30,601),metavar='30..600')
    p.add_argument('--service',action='store_true',help='Keep processing under an external service supervisor.')
    p.add_argument('--token-file',type=Path,help='Private worker credential supplied by the service manager.')
    a=p.parse_args()
    k=os.environ.pop('FORGE_WORKER_TOKEN','')
    rt=a.runtime.resolve()
    if a.token_file:
        try:
            k=token_from(a.token_file)
        except (OSError,EvidenceError):
            k=''
    if not re.fullmatch(KEY,k) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,61}\.onrender\.com',a.host):
        p.error('Exact Render HTTPS host and private worker credential are required.')
    if a.service and not (a.token_file and (rt/'manager.py').is_file() and (rt/'runtime.json').is_file()):
        p.error('Continuous service requires a private worker credential file and a verified runtime.')
    return run_worker(a.host,k,rt,service=a.service,wait_seconds=a.wait_seconds)


if __name__=='__main__':
    raise SystemExit(main())
