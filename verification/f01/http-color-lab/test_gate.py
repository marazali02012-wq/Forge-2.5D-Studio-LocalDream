from pathlib import Path
import sys,unittest
from lab_gate import maybe_linear,eligible

class GateTest(unittest.TestCase):
    def test_default_off_or_unrecognized(self):
        for value in ("","0","yes","true"," 1"):
            self.assertFalse(eligible(value,"127.0.0.1","/v1/generate","128"))
    def test_exact_on_and_only_static_128(self):
        self.assertTrue(eligible("1","127.0.0.1","/v1/generate","128"))
        self.assertTrue(eligible("1","127.0.0.1","/v1/generate?resolution=128","128"))
        for uri,res in [("/v1/generate-rig","128"),("/v1/generate?resolution=192","192"),("/v1/generate","192"),("/other","128")]:
            self.assertFalse(eligible("1","127.0.0.1",uri,res))
    def test_bind_not_http_header(self):
        for ip in ("0.0.0.0","::","10.0.0.5"):
            self.assertFalse(eligible("1",ip,"/v1/generate","128"))
    def test_format_and_double_conversion_fall_back(self):
        from compact import make
        self.assertEqual(maybe_linear(b"unknown",lambda b:True),b"unknown")
        f=(reference/"horse/generated.glb").read_bytes()
        converted,_=make(f,16)
        self.assertEqual(maybe_linear(converted,lambda b:True),converted)
        self.assertEqual(maybe_linear(f,lambda b:False),f)
        self.assertEqual(maybe_linear(f,lambda b:True),converted)

if __name__=="__main__":reference=Path(sys.argv.pop());unittest.main()
