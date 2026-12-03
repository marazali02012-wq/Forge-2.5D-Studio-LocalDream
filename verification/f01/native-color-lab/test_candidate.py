import copy,sys,unittest
from pathlib import Path
import numpy as np
from candidate_glb import make,read,dec

D=Path(sys.argv.pop())
class TestCandidate(unittest.TestCase):
 def test_transfer(self):
    np.testing.assert_allclose(dec(np.array([0.,.04045,.5,1.])),[0.,.0031308,.21404114,1.],atol=1e-7)
 def test_unknown_denied(self):
    with self.assertRaises(ValueError):make(b"arbitrary")
 def test_original_bin_topology_and_alpha_unchanged(self):
    for subj in ("horse","bust"):
      with self.subTest(subj=subj):
        p=(D/subj/"generated.glb").read_bytes()
        old,dat=read(p);new,more=read(make(p))
        self.assertEqual(more[:len(dat)],dat)
        self.assertEqual(old["meshes"],new["meshes"])
        idx=old["meshes"][0]["primitives"][0]["attributes"]["COLOR_0"]
        self.assertEqual([a for i,a in enumerate(old["accessors"]) if i!=idx],[a for i,a in enumerate(new["accessors"]) if i!=idx])
        self.assertEqual(old["bufferViews"],new["bufferViews"][:-1])
        self.assertEqual(old["scenes"],new["scenes"])
        count=new["accessors"][idx]["count"]
        color=np.frombuffer(more[len(dat):],dtype="<f4").reshape(count,4)
        self.assertTrue(np.array_equal(color[:,3],np.ones(count)))
        with self.assertRaises(ValueError):make(make(p))

if __name__=="__main__":unittest.main()
