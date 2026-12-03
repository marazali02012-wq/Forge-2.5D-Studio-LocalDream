# Diagnostics only. Reintroducing COLOR_0 with a texture can cause double tint.
from pathlib import Path
import struct,json
for src in sorted(Path('.').glob('*-uv.glb')):
 raw=src.read_bytes(); n=struct.unpack_from('<I',raw,12)[0]; j=json.loads(raw[20:20+n]); b=raw[20+n:]
 a=j['meshes'][0]['primitives'][0]['attributes']
 assert 'COLOR_0' not in a and '_FORGE_COLOR' in a
 a['COLOR_0']=a['_FORGE_COLOR']
 s=json.dumps(j,separators=(',',':')).encode();s+=b' '*((-len(s))%4)
 src.with_name(src.stem+'-alias-probe.glb').write_bytes(struct.pack('<4sIIII',b'glTF',2,20+len(s)+len(b),len(s),0x4e4f534a)+s+b)
