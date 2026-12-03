import re,tempfile,unittest
from pathlib import Path
from local_queue import Queue,CapacityError
class TestQueue(unittest.TestCase):
 def setUp(self):
  self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup)
  self.q=Queue(Path(self.d.name)/"q.db",max_active=2,per_owner=1,worker_slots=1)
 def test_fifo_slots_and_foreign_owner(self):
  a=self.q.submit("a",b"first");b=self.q.submit("b",b"second")
  self.assertIsNone(self.q.result("b",a))
  self.assertEqual(self.q.claim()[0],a);self.assertIsNone(self.q.claim())
  self.q.finish(a,glb=b"glb",report={"device":"cpu"})
  self.assertEqual(self.q.claim()[0],b);self.assertEqual(self.q.result("a",a)[1],b"glb")
 def test_bounded(self):
  self.q.submit("a",b"1")
  with self.assertRaises(CapacityError): self.q.submit("a",b"2")
  self.q.submit("b",b"2")
  with self.assertRaises(CapacityError): self.q.submit("c",b"3")
 def test_active_not_overwritten(self):
  a=self.q.submit("a",b"x");self.assertEqual(self.q.reap(0),0);self.q.claim()
  self.assertEqual(self.q.reap(-1),1)
  self.assertFalse(self.q.finish(a,glb=b"x",report={}));self.assertEqual(self.q.result("a",a)[0],"failed")
if __name__=="__main__":unittest.main()
