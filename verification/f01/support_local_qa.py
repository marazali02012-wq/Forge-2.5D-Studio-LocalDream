import unittest
import sys
from pathlib import Path
import trimesh
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'studio/cloud-ai'))
from support_local import local_cut
class TestLocal(unittest.TestCase):
 def fixture(self):
  a=trimesh.creation.box(extents=[.4,1,.4]);a.apply_translation([-1,.5,0]); b=a.copy();b.apply_translation([2,0,0]);return trimesh.util.concatenate([a,b])
 def test_preserves_lower_side(self):
  m=self.fixture();v=m.vertices.copy();f=m.faces.copy();out,r=local_cut(m,-.3,.3,.04,.01)
  self.assertTrue(out.is_watertight and out.is_winding_consistent)
  self.assertAlmostEqual(out.vertices[out.vertices[:,0]<0,1].min(),.04)
  self.assertAlmostEqual(out.vertices[out.vertices[:,0]>0,1].min(),.01)
  self.assertTrue(np.array_equal(v,m.vertices) and np.array_equal(f,m.faces));self.assertEqual(r['decision'],'review_only')
 def test_reject_crossing_transition(self):
  m=trimesh.creation.box(); self.assertRaises(ValueError,local_cut,m,-.2,.2,.04,.01)
 def test_reject_bad_range(self):
  self.assertRaises(ValueError,local_cut,self.fixture(),.3,-.3,.04,.01)
 def test_reject_bad_fraction(self):
  self.assertRaises(ValueError,local_cut,self.fixture(),-.3,.3,.2,.01)
if __name__=='__main__':unittest.main()
