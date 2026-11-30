import unittest
import sys
from pathlib import Path
import trimesh
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'studio/cloud-ai'))
from support_search import search_cut
class Search(unittest.TestCase):
 def test_four_sections(self):
  meshes=[]
  for x in [-1,1]:
   for z in [-1,1]:
    m=trimesh.creation.box(extents=[.4,1,.4]);m.apply_translation([x,.5,z]);meshes.append(m)
  m=trimesh.util.concatenate(meshes)
  out,report=search_cut(m,-.3,.3,[.02,.04],[.01,.03],4)
  self.assertEqual(report['selected']['left_fraction'],.02)
  self.assertEqual(report['selected']['right_fraction'],.01)
  self.assertTrue(out.is_watertight)
  self.assertEqual(report['decision'],'review_only')
 def test_wrong_count(self):
  m=trimesh.creation.box()
  with self.assertRaises(ValueError):search_cut(m,-.1,.1,[.02],[.01],4)
 def test_budget(self):
  with self.assertRaises(ValueError):search_cut(trimesh.creation.box(),-.1,.1,[.02]*9,[.01]*9,4)
if __name__=='__main__':unittest.main()
