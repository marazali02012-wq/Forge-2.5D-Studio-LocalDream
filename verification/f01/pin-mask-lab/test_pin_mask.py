from pin_mask_ab import *
import unittest

class PinControl(unittest.TestCase):
 def test_only_named_alpha_changed(self):
    a=np.full((624,468,4),255,np.uint8)
    b,s=erase_only_pins(a,REGIONS)
    self.assertTrue(np.array_equal(a[:,:,:3],b[:,:,:3]))
    m=np.zeros(a.shape[:2],bool)
    for x0,y0,x1,y1 in REGIONS:m[y0:y1,x0:x1]=True
    self.assertTrue(np.array_equal(a[:,:,3]!=b[:,:,3],m))
    self.assertEqual(sum(s),int(m.sum()))
 def test_bbox_guard(self):
    self.assertIn(b"bounds=(0, 0, 4, 7)",fix_bbox(ANCHOR,(0,0,4,7)))
    for invalid in (b"",ANCHOR+ANCHOR):
      self.assertRaises(ValueError,fix_bbox,invalid,(0,0,4,7))
 def test_known_shape_only(self):
    self.assertRaises(ValueError,erase_only_pins,np.ones((16,16,4)),REGIONS)

if __name__=="__main__":unittest.main()
