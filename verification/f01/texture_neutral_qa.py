import json, struct, unittest, sys
from pathlib import Path
import numpy as np
from PIL import Image
from io import BytesIO
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio/cloud-ai"))

def pack(doc, binary):
    j=json.dumps(doc,separators=(',',':')).encode();j+=b' '*(-len(j)%4)
    binary+=b'\0'*(-len(binary)%4)
    return struct.pack('<4sII',b'glTF',2,28+len(j)+len(binary))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(binary),b'BIN\0')+binary

def fixture():
    a=np.array([[.2,.4,.6,1]]*3,dtype='<f4'); b=a.tobytes()
    jpg=BytesIO();Image.new('RGB',(8,8),(124,170,203)).save(jpg,'JPEG');image=jpg.getvalue()
    pos=np.array([[0,0,0],[1,0,0],[0,1,0]],dtype='<f4').tobytes();uv=np.array([[0,0],[1,0],[0,1]],dtype='<f4').tobytes();chunks=[b,pos,uv,image];offs=np.cumsum([0]+[len(c) for c in chunks[:-1]])
    d={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],'buffers':[{'byteLength':sum(map(len,chunks))}],'bufferViews':[{'buffer':0,'byteOffset':int(o),'byteLength':len(c)} for o,c in zip(offs,chunks)],'accessors':[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC4'},{'bufferView':1,'componentType':5126,'count':3,'type':'VEC3','min':[0,0,0],'max':[1,1,0]},{'bufferView':2,'componentType':5126,'count':3,'type':'VEC2'}],'meshes':[{'primitives':[{'attributes':{'COLOR_0':0,'POSITION':1,'TEXCOORD_0':2},'material':0}]}],'materials':[{'pbrMetallicRoughness':{'baseColorTexture':{'index':0}}}],'textures':[{'source':0}],'images':[{'bufferView':3,'mimeType':'image/jpeg'}]}
    return pack(d,b''.join(chunks))

def split(data):
    n=struct.unpack_from('<I',data,12)[0];return json.loads(data[20:20+n]),data[28+n:]

class Neutral(unittest.TestCase):
    def test_removes_double_tint_preserves_fallback_bytes(self):
        from texture_neutral import neutralize
        old=fixture();new=neutralize(old);d,b=split(new);orig,oldb=split(old)
        attrs=d['meshes'][0]['primitives'][0]['attributes'];self.assertNotIn('COLOR_0',attrs);self.assertEqual(attrs['_FORGE_COLOR'],0);self.assertEqual(b,oldb);self.assertEqual(d['materials'],orig['materials']);self.assertEqual(d['accessors'],orig['accessors'])
    def test_idempotent(self):
        from texture_neutral import neutralize
        x=neutralize(fixture());self.assertEqual(neutralize(x),x)
    def test_nontextured_unchanged(self):
        from texture_neutral import neutralize
        d,b=split(fixture());d['materials'][0]['pbrMetallicRoughness']={};x=pack(d,b);self.assertEqual(neutralize(x),x)
    def test_conflicting_attribute_rejected(self):
        from texture_neutral import neutralize
        d,b=split(fixture());d['meshes'][0]['primitives'][0]['attributes']['_FORGE_COLOR']=1
        with self.assertRaises(ValueError):neutralize(pack(d,b))
    def test_invalid_input_rejected(self):
        from texture_neutral import neutralize
        with self.assertRaises(ValueError):neutralize(b'bad')
if __name__=='__main__':unittest.main()
