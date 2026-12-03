import unittest
from manager import fallback_eligible
class Fallback(unittest.TestCase):
 def test_recoverable_auto_cuda(self):
  for k in ["cuda_unavailable","cuda_out_of_memory"]:
   self.assertTrue(fallback_eligible("auto","cuda:0",{"device":"cuda:0","reason":k}))
 def test_strict_gpu_not_replaced(self):
  self.assertFalse(fallback_eligible("cuda","cuda:0",{"device":"cuda:0","reason":"cuda_unavailable"}))
 def test_bad_inputs_and_other_backend_never_replaced(self):
  for payload in [None, {"device":"cuda:0","reason":"decode_failure"}, {"device":"cpu","reason":"cuda_out_of_memory"}]:
   self.assertFalse(fallback_eligible("auto","cuda:0",payload))
 def test_cpu_never_retried(self):
  self.assertFalse(fallback_eligible("auto","cpu",{"device":"cpu","reason":"cuda_unavailable"}))
if __name__=="__main__":unittest.main()
