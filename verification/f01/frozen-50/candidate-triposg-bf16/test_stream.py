import hashlib, io, json, struct, tempfile, unittest
from pathlib import Path
import numpy as np
from stream_bf16 import convert

def make(words,dtype='F32'):
    raw=np.array(words,dtype='<u4').tobytes();h=json.dumps({'fixture':{'shape':[len(words)],'dtype':dtype,'data_offsets':[0,len(raw)]}}).encode()
    return struct.pack('<Q',len(h))+h+raw

class StreamTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.dest=Path(self.tmp.name)/'out.safetensors'
    def tearDown(self):self.tmp.cleanup()
    def runconvert(self,data,digest=None,size=None,reserve=0):
        return convert(io.BytesIO(data),len(data) if size is None else size,digest or hashlib.sha256(data).hexdigest(),self.dest,reserve)
    def test_rounding(self):
        b=make([0x3f808000,0x3f818000,0xbf800000,0x80000000,0,1,0x40000001])
        r=self.runconvert(b);out=self.dest.read_bytes();(n,)=struct.unpack('<Q',out[:8])
        self.assertEqual(json.loads(out[8:n+8])['fixture']['dtype'],'BF16')
        self.assertEqual(list(np.frombuffer(out[8+n:],dtype='<u2')),[0x3f80,0x3f82,0xbf80,0x8000,0,0,0x4000])
        self.assertEqual(r['bf16_sha256'],hashlib.sha256(out).hexdigest())
        with self.assertRaises(FileExistsError):self.runconvert(b)
    def test_failed_sha_removes_output(self):
        with self.assertRaisesRegex(ValueError,'SHA'):self.runconvert(make([1]),'0'*64)
        self.assertEqual(list(self.dest.parent.iterdir()),[])
    def test_missing_payload_removes_output(self):
        b=make([1])
        with self.assertRaisesRegex(ValueError,'truncated'):self.runconvert(b[:-1],size=len(b))
        self.assertEqual(list(self.dest.parent.iterdir()),[])
    def test_wrong_dtype(self):
        with self.assertRaisesRegex(ValueError,'dtype'):self.runconvert(make([1],'I32'))
    def test_nonfinite(self):
        with self.assertRaisesRegex(ValueError,'nonfinite'):self.runconvert(make([0x7f800000]))
    def test_resource_guard(self):
        with self.assertRaisesRegex(OSError,'insufficient disk'):self.runconvert(make([1]),reserve=10**15)
if __name__=='__main__':unittest.main(verbosity=2)
