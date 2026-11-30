import unittest
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'studio/cloud-ai'))
from subject_mask import refine_alpha
class Test(unittest.TestCase):
 def setUp(self):
  self.a=np.zeros((40,50),np.float32);self.a[5:35,10:40]=.8
  self.exclude=np.zeros_like(self.a,bool);self.exclude[28:35,10:40]=True
  self.keep=np.zeros_like(self.a,bool);self.keep[25:35,20:23]=True
 def test_protect_and_no_growth(self):
  out,r=refine_alpha(self.a,self.exclude,self.keep)
  self.assertTrue(np.all(out<=self.a));self.assertTrue(np.array_equal(out[self.keep],self.a[self.keep]));self.assertEqual(out[30,15],0);self.assertEqual(r['decision'],'review_only')
 def test_no_mutation(self):
  a=self.a.copy();refine_alpha(self.a,self.exclude,self.keep);np.testing.assert_array_equal(a,self.a)
 def test_reject_massive_removal(self):
  with self.assertRaises(ValueError):refine_alpha(self.a,np.ones_like(self.keep),self.keep)
 def test_reject_bad_shape(self):
  with self.assertRaises(ValueError):refine_alpha(self.a,self.exclude[:1],self.keep)
 def test_reject_nonfinite(self):
  self.a[0,0]=np.nan
  with self.assertRaises(ValueError):refine_alpha(self.a,self.exclude,self.keep)
 def test_noop(self):
  out,r=refine_alpha(self.a,np.zeros_like(self.keep),self.keep);np.testing.assert_array_equal(out,self.a);self.assertEqual(r['removed_alpha_fraction'],0)
if __name__=='__main__':unittest.main()
