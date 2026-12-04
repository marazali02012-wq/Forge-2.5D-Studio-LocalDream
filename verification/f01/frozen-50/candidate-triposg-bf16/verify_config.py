"""Fetch only the six small pinned JSON configs and check Git blob identity."""
import hashlib, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from stream_bf16 import ROOT

def run():
    files=json.loads(Path('official-weights.json').read_text())
    def fetch(pair):
        name, meta=pair
        if not name.endswith('.json'):return
        with urlopen(f'{ROOT}/{name}',timeout=25) as r: b=r.read(200_000)
        digest=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
        if len(b)!=meta['size'] or digest!=meta['oid']:raise ValueError(name)
        path=Path('weights')/name;path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists() and path.read_bytes()!=b:raise FileExistsError(path)
        path.write_bytes(b);print(name,digest,flush=True)
    with ThreadPoolExecutor(max_workers=4) as ex:list(ex.map(fetch,files.items()))
if __name__=='__main__':run()
