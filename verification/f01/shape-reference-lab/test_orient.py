from pathlib import Path
import unittest

import numpy as np
from orient_static import basis_bytes, chunks

ROOT=Path(__file__).parent


class AxisConversion(unittest.TestCase):
    def test_positions_normals_rotate_and_other_binary_is_exact(self):
        for label in ("bust","horse"):
            with self.subTest(label=label):
                raw=(ROOT/"baseline"/f"{label}.glb").read_bytes()
                out=basis_bytes(raw)
                self.assertEqual(out,(ROOT/"yup"/f"{label}.glb").read_bytes())
                base,old=chunks(raw)
                updated,new=chunks(out)
                indices=base["meshes"][0]["primitives"][0]["attributes"]
                for name in ("POSITION","NORMAL"):
                    i=indices[name]
                    a=base["accessors"][i]
                    v=base["bufferViews"][a["bufferView"]]
                    offset=v.get("byteOffset",0)
                    b=np.frombuffer(old,"<u4",count=a["count"]*3,offset=offset).reshape((-1,3))
                    n=np.frombuffer(new,"<u4",count=a["count"]*3,offset=offset).reshape((-1,3))
                    self.assertTrue(np.array_equal(np.column_stack((n[:,0],n[:,2]^0x80000000,n[:,1])),b))
                    for k in ("min","max"):
                        if k in a:self.assertEqual(updated["accessors"][i][k],getattr(n.view("<f4"),k)(axis=0).tolist())
                    del b,n
                    old[offset:offset+v["byteLength"]]=new[offset:offset+v["byteLength"]]
                    for k in ("min","max"):
                        if k in a:a[k]=updated["accessors"][i][k]
                self.assertEqual(old,new)
                self.assertEqual(base,updated)
    def test_unknown_and_modified_files_refused(self):
        for b in (b"unknown",(ROOT/"baseline"/"bust.glb").read_bytes()+b"\0"):
            with self.assertRaises(ValueError):
                basis_bytes(b)

if __name__=="__main__":unittest.main()
