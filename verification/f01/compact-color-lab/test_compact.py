import sys,unittest
from pathlib import Path
import numpy as np
from compact import *
D=Path(sys.argv.pop())
class CompactGuard(unittest.TestCase):
 def test_unknown_and_double_conversion(self):
    for raw in (b"",make((D/"horse/generated.glb").read_bytes(),16)[0]):
      with self.assertRaises(ValueError):make(raw,16)
 def test_other_buffer_views_and_topology_exact(self):
    for name in ("horse","bust","teapot"):
      raw=(D/name/"generated.glb").read_bytes();j,a,ia,i,lo,hi=layout(raw)
      for b in (8,16):
        with self.subTest(name=name,bits=b):
          r,t=make(raw,b);k,z=read(r)
          self.assertEqual(k["meshes"],j["meshes"])
          self.assertEqual(k["scenes"],j["scenes"])
          self.assertEqual(k["nodes"],j["nodes"])
          self.assertEqual([v for n,v in enumerate(k["accessors"]) if n!=ia],[v for n,v in enumerate(j["accessors"]) if n!=ia])
          for index,(x,y) in enumerate(zip(j["bufferViews"],k["bufferViews"])):
            q,w=x.get("byteOffset",0),y.get("byteOffset",0)
            if index==i:
              color=np.frombuffer(z[w:w+y["byteLength"]],dtype="u1" if b==8 else "<u2").reshape(-1,4)
              self.assertTrue(np.all(color[:,3]==(1<<b)-1))
              self.assertLessEqual(t["max_linear_quantization"],.5/((1<<b)-1)+1e-10)
            else:self.assertEqual(a[q:q+x["byteLength"]],z[w:w+y["byteLength"]])
if __name__=="__main__":unittest.main()
