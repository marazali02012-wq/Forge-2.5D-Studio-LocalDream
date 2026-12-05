import io
import hashlib
import json
import tempfile
from pathlib import Path
import struct
import unittest
from urllib.error import HTTPError

import cold_https_acceptance as cold

KEY="a"*64
scene=json.dumps({"asset":{"version":"2.0"},"meshes":[{}]}).encode()
scene+=b" "*((-len(scene))%4)
GLB=struct.pack("<4sIIII",b"glTF",2,20+len(scene),len(scene),0x4e4f534a)+scene


class Response(io.BytesIO):
    status=200


class Opener:
    def __init__(self, *, status=200, wrong_hash=False, data=GLB, media="model/gltf-binary"):
        self.calls=[]
        self.http_status=status
        self.response=Response(data)
        self.response.headers={"Content-Type":media,"Content-Length":str(len(data)),
                               "X-Forge-GLB-SHA256":"0"*64 if wrong_hash else hashlib.sha256(data).hexdigest()}

    def open(self, req, timeout):
        self.calls.append((req.full_url,req.get_method(),timeout))
        if self.http_status!=200:
            raise HTTPError(req.full_url,self.http_status,"mock",{"Location":"https://other.invalid"},
                            io.BytesIO(b"contains-no-trusted-evidence"))
        return self.response


class AcceptanceTests(unittest.TestCase):
    def test_positive_is_not_mistaken_for_cold_proof(self):
        t=Opener()
        proof,body=cold.probe(b"fixture",KEY,t)
        self.assertEqual(t.calls,[(cold.ROUTE,"POST",270)])
        self.assertEqual(body,GLB)
        self.assertTrue(proof["within_five_minutes"])
        self.assertEqual(proof["cold_start"],"not_classified_without_box_evidence")
        self.assertNotIn(KEY,str(proof))

    def test_http_redirect_or_error_is_not_retried(self):
        for status in (302, 401, 429, 503, 504):
            t=Opener(status=status)
            proof,body=cold.probe(b"fixture",KEY,t)
            self.assertEqual(len(t.calls),1)
            self.assertEqual(proof["http_status"],status)
            self.assertFalse(proof["success"])
            self.assertIsNone(body)
            self.assertNotIn("contains-no-trusted-evidence", str(proof))

    def test_wrong_hash_truncation_or_media_is_rejected(self):
        for options in ({"wrong_hash":True},{"data":GLB[:-5]},{"media":"text/html"}):
            proof,body=cold.probe(b"fixture",KEY,Opener(**options))
            self.assertFalse(proof["success"])
            self.assertIsNone(body)

    def test_rejects_unowned_style_and_symlink_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"key"
            p.write_text(KEY)
            p.chmod(0o644)
            with self.assertRaises(cold.EvidenceError):
                cold.token_from(p)
            p.chmod(0o600)
            self.assertEqual(cold.token_from(p),KEY)
            q=Path(d)/"alias"
            q.symlink_to(p)
            with self.assertRaises(OSError):
                cold.token_from(q)
