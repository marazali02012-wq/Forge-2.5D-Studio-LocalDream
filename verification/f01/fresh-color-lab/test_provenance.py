"""Candidate isolation: no new hash becomes eligible in the existing lab gate."""
from pathlib import Path
import hashlib,json,sys,unittest
from compact import make,KNOWN_STATIC,read

D=Path(sys.argv.pop())
class Scope(unittest.TestCase):
 def test_existing_gate_would_not_serve_new_fixtures(self):
    self.assertEqual(len(KNOWN_STATIC),3)
    for n in ("iso_house","flamingo"):
       for k in ("generated","candidate"):
         with self.subTest(name=n,mode=k),self.assertRaises(ValueError):
           make((D/n/(k+".glb")).read_bytes(),16)
 def test_manifest_binds_real_fixture_inputs(self):
    reg=json.loads((D/"temporary-fixture-registry.json").read_text())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for n,r in reg.items():
        with self.subTest(name=n):
            self.assertEqual(sha(D/"source"/(n+".png")),r["source_input_sha256"])
            self.assertEqual(sha(D/n/"generated.glb"),r["raw_sha256"])
            self.assertEqual(sha(D/n/"candidate.glb"),r["candidate_sha256"])
            self.assertEqual(read((D/n/"generated.glb").read_bytes())[0]["meshes"],read((D/n/"candidate.glb").read_bytes())[0]["meshes"])
if __name__=="__main__":unittest.main()
