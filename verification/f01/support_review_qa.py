import unittest
import sys
from pathlib import Path
import numpy as np
import trimesh
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'studio/cloud-ai'))
from support_review import review_support

class Review(unittest.TestCase):
    def test_closed_cube_never_modified(self):
        m=trimesh.creation.box(); v=m.vertices.copy(); f=m.faces.copy()
        mask,r=review_support(v,f)
        self.assertTrue(np.array_equal(v,m.vertices)); self.assertTrue(np.array_equal(f,m.faces))
        self.assertEqual(r['decision'],'review_only')
        self.assertGreater(r['new_boundary_edges'],0)
    def test_reject_invalid_face(self):
        m=trimesh.creation.box(); f=m.faces.copy();f[0,0]=100
        with self.assertRaises(ValueError):review_support(m.vertices,f)
    def test_reject_invalid_fraction(self):
        m=trimesh.creation.box()
        with self.assertRaises(ValueError):review_support(m.vertices,m.faces,band=.5)
    def test_open_mesh_not_auto_approved(self):
        m=trimesh.creation.box(); _,r=review_support(m.vertices,m.faces[1:])
        self.assertGreater(r['original_boundary_edges'],0);self.assertEqual(r['decision'],'review_only')
    def test_no_candidates(self):
        v=np.array([[0.,0,0],[1,1,0],[0,1,0]])
        mask,r=review_support(v,np.array([[0,1,2]]))
        self.assertFalse(mask.any());self.assertEqual(r['candidate_faces'],0)
if __name__=='__main__':unittest.main()
