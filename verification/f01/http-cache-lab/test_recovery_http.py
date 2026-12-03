import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from recovery_http import failed_job

class FailureResponseAcceptance(unittest.TestCase):
    def test_only_server_error_without_model_digest_counts(self):
        good_body=b'{"error":"generation failed"}'
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"fixture.png"
            f.write_bytes(b"placeholder-test-only")
            for status,headers,body,passes in [
                (500,{},good_body,True), (500,{"X-Forge-GLB-SHA256":"unexpected"},good_body,False),
                (429,{},good_body,False), (500,{},b'{"error":"different"}',False),
            ]:
                with self.subTest(status=status,headers=headers,body=body):
                    error=HTTPError("http://127.0.0.1:9",status,"test",headers,io.BytesIO(body))
                    with patch("recovery_http.urlopen",side_effect=error):
                        if passes:
                            self.assertFalse(failed_job(("http://127.0.0.1:9","test",0),f)["glb_delivered"])
                        else:
                            with self.assertRaises(RuntimeError):
                                failed_job(("http://127.0.0.1:9","test",0),f)
if __name__=="__main__":
    unittest.main()
