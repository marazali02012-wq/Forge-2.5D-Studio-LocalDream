import hashlib
import json
import struct
import unittest
from http_ab import verify_glb, parse_timing, PNG

def build(*, skin=False):
    doc = {"asset":{"version":"2.0"}, "meshes":[{"primitives":[{"attributes":{"POSITION":0}, "indices":1}]}],
           "accessors":[{"count":3},{"count":3}]}
    if skin:
        doc["skins"]=[{"joints":list(range(26))}]
        doc["nodes"]=[{"skin":0,"mesh":0}]
        doc["animations"]=[{"name": x} for x in ("idle","walk","attack","hurt","death")]
    j = json.dumps(doc).encode()
    j += b" " * (-len(j) % 4)
    return struct.pack("<4sIIII",b"glTF",2,20+len(j),len(j),0x4e4f534a) + j

class Tests(unittest.TestCase):
    def test_body_and_expected_mode(self):
        for animated in (False, True):
            b=build(skin=animated)
            s=hashlib.sha256(b).hexdigest()
            self.assertEqual(verify_glb(b,s,animated)["joints"],26 if animated else 0)
            with self.assertRaises(ValueError):
                verify_glb(b,s,not animated)
            with self.assertRaises(ValueError):
                verify_glb(b,"0"*64,animated)
            with self.assertRaises(ValueError):
                verify_glb(b[:-1],hashlib.sha256(b[:-1]).hexdigest(),animated)
    def test_timing_requires_stage_fields_and_hot_cold(self):
        t = 'mesh;dur=400.0, inference;dur=50.5, load;dur=20.0, model-cache;desc="hit", rig;dur=8.0'
        self.assertEqual(parse_timing(t,True)["rig_ms"],8)
        self.assertEqual(parse_timing(t,True)["cache"],"hit")
        for bad in (t.replace("hit","other"),t.replace("50.5","nan"),t.replace("400.0","5"),
                    t+", rig;dur=1",t.replace("rig;dur=8.0",""),t.replace("20.0","-1")):
            with self.assertRaises(ValueError):parse_timing(bad,True)
    def test_png_signature(self):
        self.assertEqual(PNG.hex(),"89504e470d0a1a0a")

if __name__=="__main__":unittest.main()
