import unittest,numpy as np
from warp_math import *
class Tests(unittest.TestCase):
 def test_finite_and_no_fold(self):
    z,w,a=phase_nodes(.87,128)
    self.assertTrue(np.isfinite(w).all())
    self.assertTrue(np.all(np.diff(z+a*w)>0))
 def test_neutral_protected_and_full_offset_lower(self):
    v=np.array([[0,0,.21],[.2,-.1,-.65],[0,0,-.37]],dtype=np.float32)
    p=mapped_vertices(v,.87,128)
    np.testing.assert_array_equal(p[:2],v[:2])
    np.testing.assert_allclose(p[2]-v[2],np.repeat(.87/127,3),atol=1e-7)
 def test_interpolated_grid_node_map(self):
    z,w,d=phase_nodes(.87,128)
    v=np.stack([np.zeros_like(z),np.zeros_like(z),z],axis=1)
    np.testing.assert_array_equal(mapped_vertices(v,.87,128),v+d*w[:,None])
if __name__=="__main__":unittest.main()
