import unittest
import sys
from pathlib import Path
import trimesh
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'studio/cloud-ai'))
from support_cut import cut_candidate
class Cut(unittest.TestCase):
 def test_closed(self):
  m=trimesh.creation.box(); c,r=cut_candidate(m,.04); self.assertTrue(c.is_watertight); self.assertTrue(c.is_winding_consistent); self.assertEqual(r['decision'],'review_only');self.assertAlmostEqual(c.bounds[0,1],-.46); self.assertAlmostEqual(m.bounds[0,1],-.5)
 def test_open(self):
  m=trimesh.creation.box();m.update_faces(range(1,len(m.faces)));self.assertRaises(ValueError,cut_candidate,m,.04)
 def test_large_cut(self):
  self.assertRaises(ValueError,cut_candidate,trimesh.creation.box(),.3)
if __name__=='__main__':unittest.main()
