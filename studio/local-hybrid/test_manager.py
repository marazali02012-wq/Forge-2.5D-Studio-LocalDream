import unittest
from manager import choose_device
class Routing(unittest.TestCase):
 def setUp(self):
  self.cuda={"backend":"cuda","devices":[{"index":0,"usable":False},{"index":1,"usable":True,"free_bytes":7}]}
 def test_automatic_prefers_tested_device(self):self.assertEqual(choose_device("auto",self.cuda),"cuda:1")
 def test_auto_without_gpu(self):self.assertEqual(choose_device("auto",{"backend":"cpu","devices":[]}),"cpu")
 def test_forced_cpu(self):self.assertEqual(choose_device("cpu",self.cuda),"cpu")
 def test_forced_cuda_not_silently_fake(self):
  with self.assertRaises(ValueError):choose_device("cuda",{"backend":"unknown","devices":[]})
 def test_rocm_is_not_treated_as_verified_cuda(self):self.assertEqual(choose_device("auto",{"backend":"rocm","devices":[{"usable":True}]}),"cpu")
if __name__=="__main__":unittest.main()
