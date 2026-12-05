"""Poll one authorized Forge pilot job through outbound TLS; no public worker port."""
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


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host',required=True)
    p.add_argument('--runtime',required=True,type=Path)
    p.add_argument('--wait-seconds',default=330,type=int,choices=range(30,601),metavar='30..600')
    a=p.parse_args()
    k=os.environ.pop('FORGE_WORKER_TOKEN','')
    if not re.fullmatch(KEY,k) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,61}\.onrender\.com',a.host):
        p.error('Exact Render HTTPS host and worker token are required.')
    rt=a.runtime.resolve()
    end=time.monotonic()+a.wait_seconds
    first_idle=True
    while time.monotonic()<end:
        try:
            code,job,media,image=request(a.host,k,'/v1/worker/claim')
        except (OSError,HTTPException):
            time.sleep(4)
            continue
        if code in (503,502,504,204):
            if code==204 and first_idle:
                print('OUTBOUND_CONNECTED',flush=True)
                first_idle=False
            time.sleep(2)
            continue
        if code!=200 or not re.fullmatch(r'[a-f0-9]{32}',job) or media not in MIME or not 0<len(image)<=LIMIT_IN:
            print('NOT_ACCEPTED',code,flush=True)
            return 2
        print('WORK_ACCEPTED',flush=True)
        try:
            result=run_job(rt,image)
        except (OSError,ValueError):
            result=None
        action='result' if result is not None else 'fail'
        code,_,_,_=request(a.host,k,'/v1/worker/'+action+'/'+job,result or b'', 'model/gltf-binary')
        print('RESULT',code,'GLB' if result is not None else 'FAIL',flush=True)
        return 0 if code==204 and result is not None else 3
    print('NO_JOB',flush=True)
    return 4


if __name__=='__main__':
    raise SystemExit(main())
