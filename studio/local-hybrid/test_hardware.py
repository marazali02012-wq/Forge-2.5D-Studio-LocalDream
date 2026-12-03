import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from hardware import cpu_budget, classify, detect
class Health(unittest.TestCase):
 def test_affinity_limits(self):
  self.assertEqual(cpu_budget(8,"250000 100000"),2.5)
  self.assertEqual(cpu_budget(2,"800000 100000"),2)
  self.assertEqual(cpu_budget(3,"max 100000"),3)
 def test_unsupported_or_unhealthy_gpu_not_selectable(self):
  for row in (None,{"backend":"cpu","devices":[]},{"backend":"cuda","devices":[{"usable":False}]},{"backend":"rocm","devices":[{"usable":True}]}):
   self.assertEqual(classify(row),"cpu")
 def test_tested_cuda_compute_visible(self):
  self.assertEqual(classify({"backend":"cuda","devices":[{"usable":True}]}),"cuda")
 def test_constrained_cpu(self):
  with TemporaryDirectory() as tmp:
   p=Path(tmp);(p/"cpu.max").write_text("100000 100000")
   (p/"memory.max").write_text("10000");(p/"memory.current").write_text("6000")
   d=detect(p, gpu_probe=lambda:{"backend":"cpu","devices":[]})
   self.assertEqual(d["cpu"]["effective_cores"],1)
   self.assertEqual(d["memory"]["cgroup_available_bytes"],4000)
   self.assertEqual(d["hardware_candidate"],"cpu")
if __name__=="__main__": unittest.main()
