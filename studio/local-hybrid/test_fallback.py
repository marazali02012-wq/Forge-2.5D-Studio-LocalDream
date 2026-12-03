import signal,unittest
from unittest.mock import patch
from manager import fallback_eligible,reprobe_after_cuda_crash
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
 def test_definite_cuda_loss_after_native_crash(self):
  no_gpu={"backend":"cuda","torch_version":"test+cuda","devices":[],
          "reason":"No usable device or driver for this PyTorch runtime"}
  for probe in (no_gpu,no_gpu|{"devices":[{"index":0,"usable":False}]}):
   with patch("manager.inspect_gpu",return_value=probe) as inspect:
    self.assertTrue(reprobe_after_cuda_crash("auto","cuda:0",-signal.SIGABRT,"gpu-python"))
    inspect.assert_called_once_with("gpu-python")
 def test_no_retry_for_uncertain_probe_or_healthy_cuda(self):
  for probe in ({"backend":"unknown","devices":[]},{"backend":"cpu","devices":[]},
                {"backend":"cuda","torch_version":"test+cuda","devices":[]},
                {"backend":"cuda","torch_version":"test+cuda","devices":[{"index":0,"usable":True}]}):
   with patch("manager.inspect_gpu",return_value=probe):
    self.assertFalse(reprobe_after_cuda_crash("auto","cuda:0",-signal.SIGSEGV,"gpu-python"))
 def test_cancellation_regular_failure_cpu_and_strict_cuda_never_probe(self):
  with patch("manager.inspect_gpu") as inspect:
   for mode,device,rc in (("auto","cuda:0",-signal.SIGTERM),("auto","cuda:0",-signal.SIGKILL),
                         ("auto","cuda:0",1),("cuda","cuda:0",-signal.SIGABRT),("auto","cpu",-signal.SIGABRT)):
    self.assertFalse(reprobe_after_cuda_crash(mode,device,rc,"gpu-python"))
   inspect.assert_not_called()
if __name__=="__main__":unittest.main()
