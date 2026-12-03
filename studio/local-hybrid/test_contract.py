import pathlib, tempfile, unittest
from runtime import parse, check_file
class Contract(unittest.TestCase):
 def test_run_requires_input(self):
  with self.assertRaises(SystemExit): parse(["run","--runtime","rt","--output","out"])
 def test_bad_digest_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   m=pathlib.Path(t)/"bad";m.write_bytes(b"wrong")
   with self.assertRaises(ValueError):check_file(m,"0"*64)
 def test_unsupported_resolution(self):
  with self.assertRaises(SystemExit):
   parse(["run","--runtime","rt","--image","in.jpg","--output","out","--resolution","500"])
 def test_valid_model_file_hash(self):
  import hashlib
  with tempfile.TemporaryDirectory() as t:
   m=pathlib.Path(t)/"asset";m.write_bytes(b"fixture")
   check_file(m,hashlib.sha256(b"fixture").hexdigest())
if __name__=="__main__": unittest.main()
