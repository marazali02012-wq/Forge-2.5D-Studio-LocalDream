import unittest,numpy as np
from project import depth_buffer,shade

class TestProjection(unittest.TestCase):
    def test_nearest_triangle_is_independent_of_draw_order(self):
        p=np.array([[1.,1.],[4.,1.],[1.,4.]]*2)
        z=np.array([-.2,-.2,-.2,.3,.3,.3])
        mask=np.ones((6,6),bool)
        f=np.array([[0,1,2],[3,4,5]])
        a=depth_buffer(p,z,f,mask);b=depth_buffer(p,z,f[::-1],mask)
        np.testing.assert_array_equal(a,b);self.assertAlmostEqual(a[2,2],.3);self.assertTrue(np.isneginf(a[5,5]))
    def test_true_camera_tilt_preserves_distance(self):
        v=np.array([[.2,.3,.4],[.12,.55,.56]])
        np.testing.assert_allclose(np.linalg.norm(v,axis=1),np.linalg.norm(shade(v,12),axis=1))
        np.testing.assert_array_equal(shade(v,0),v)
if __name__=="__main__":unittest.main()
