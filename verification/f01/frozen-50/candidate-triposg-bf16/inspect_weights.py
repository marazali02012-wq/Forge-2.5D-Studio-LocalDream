from urllib.request import Request, urlopen
import struct,json,collections
base='https://huggingface.co'
rev='2c1c516d22d58db486a058d98d31bb6177344e06'
with urlopen(f'{base}/api/models/VAST-AI/TripoSG/tree/{rev}?recursive=true&expand=false', timeout=25) as res: tree=json.load(res)
assert isinstance(tree,list) and all('path' in i for i in tree)
meta={p['path']:p for p in tree if p['type']=='file'}
print('Files:', sorted(meta),flush=True)
for name in sorted(n for n in meta if n.endswith('.safetensors')):
    url=f'{base}/VAST-AI/TripoSG/resolve/{rev}/{name}'
    def read_range(lo,hi):
        with urlopen(Request(url+f'?header_offset={lo}&header_length={hi-lo+1}', headers={'Range':f'bytes={lo}-{hi}'}),timeout=25) as r:
            assert r.status==206 and r.headers['Content-Range']==f"bytes {lo}-{hi}/{meta[name]['size']}",(r.status,r.headers.get('Content-Range'))
            b=r.read(hi-lo+1)
            assert len(b)==hi-lo+1
            return b
    n=struct.unpack('<Q',read_range(0,7))[0];assert 0<n<2_000_000
    h=json.loads(read_range(8,7+n))
    bins=collections.Counter()
    for k,v in h.items():
        if k!='__metadata__':bins[v['dtype']]+=v['data_offsets'][1]-v['data_offsets'][0]
    print(name,meta[name]['size'],n+8,bins,flush=True)
    meta[name]['data_types']=dict(bins)
    meta[name]['header_size']=n+8
with open('official-weights.json','w') as o:json.dump(meta,o,indent=2)
