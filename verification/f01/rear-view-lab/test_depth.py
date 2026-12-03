import unittest
import numpy as np
from depth_rear import nearest

class GeometryTests(unittest.TestCase):
    def test_frontmost_surface_wins_between_layers(self):
        a=np.array([[0,0,.5],[1,0,.6],[0,1,.5]])
        b=a.copy(); b[:,2]+=2
        u=np.array([.25,.45,.9]);v=np.array([.25,.45,.9])
        np.testing.assert_array_equal(nearest(np.array([a,b]),u,v),nearest(np.array([b,a]),u,v))
        z=nearest(np.array([a,b]),u,v)
        self.assertAlmostEqual(z[0,0],2.525)
        self.assertTrue(np.isneginf(z[2,2]))
    def test_lateral_degenerate_triangle_not_intersected(self):
        tri=np.array([[[0,0,0],[0,0,1],[0,1,2]]])
        z=nearest(tri,np.array([0,.2]),np.array([0,.2]))
        self.assertTrue(np.isneginf(z).all())

if __name__=="__main__":unittest.main()
