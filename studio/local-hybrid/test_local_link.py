import unittest
from local_link import MAX_UPLOAD, check_upload, allowed_host
class Boundary(unittest.TestCase):
 def check(self, **kw):
  args=dict(origin="http://127.0.0.1:9999",expected="http://127.0.0.1:9999",token="local-token",expected_token="local-token",media="image/png",length="15",transfers=None);args.update(kw)
  return check_upload(**args)
 def test_exact_local_origin_and_token(self):self.assertIsNone(self.check())
 def test_mixed_origin_missing_token(self):
  self.assertEqual(self.check(origin="https://example.invalid")[0],403)
  self.assertEqual(self.check(token=None)[0],403)
 def test_bounds(self):
  self.assertEqual(self.check(length=str(MAX_UPLOAD+1))[0],413)
  self.assertEqual(self.check(length="x")[0],400)
  self.assertEqual(self.check(transfers="chunked")[0],400)
 def test_no_generic_file_upload(self):self.assertEqual(self.check(media="text/html")[0],415)
 def test_no_remote_host(self):
  self.assertTrue(allowed_host("127.0.0.1:9999",9999))
  self.assertFalse(allowed_host("forge.example:9999",9999))
if __name__=="__main__":unittest.main()
