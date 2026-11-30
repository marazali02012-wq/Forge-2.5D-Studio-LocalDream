import unittest
import sys
from pathlib import Path
import numpy as np
import cv2
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'studio/cloud-ai'))
from prompt_mask import propose
class TestPrompt(unittest.TestCase):
 def setUp(self):
  self.rgb=np.full((100,100,3),245,np.uint8); self.rgb[10:70,25:75]=[30,40,50]; self.rgb[70:90,10:90]=[170,160,155]
  self.a=np.zeros((100,100),np.float32); self.a[10:70,25:75]=1; self.a[70:90,10:90]=1
  self.region=np.zeros_like(self.a,bool);self.region[60:,:]=True
  self.keep=np.zeros_like(self.region);self.keep[60:69,30:70]=True
  self.drop=np.zeros_like(self.region);self.drop[85:90,10:90]=True
 def test_prompt(self):
  out,r=propose(self.rgb,self.a,self.region,self.keep,self.drop,max_removed=.4)
  self.assertTrue(np.all(out<=self.a)); self.assertTrue(np.array_equal(out[~self.region],self.a[~self.region]));self.assertTrue(np.array_equal(out[self.keep],self.a[self.keep]));self.assertEqual(out[self.drop].sum(),0);self.assertLess(out[70:90].sum(),self.a[70:90].sum());self.assertEqual(r['decision'],'review_only')
 def test_overlap(self):
  with self.assertRaises(ValueError):propose(self.rgb,self.a,self.region,self.keep,self.keep)
 def test_no_seeds(self):
  with self.assertRaises(ValueError):propose(self.rgb,self.a,self.region,self.keep,np.zeros_like(self.drop))
 def test_invalid_region(self):
  with self.assertRaises(ValueError):propose(self.rgb,self.a,np.zeros_like(self.region),self.keep,self.drop)
 def test_limit(self):
  with self.assertRaises(ValueError):propose(self.rgb,self.a,self.region,self.keep,self.drop,max_removed=.001)
if __name__=='__main__':unittest.main()
