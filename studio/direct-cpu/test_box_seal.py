import base64
import shutil
import subprocess
import time
import unittest

from editor_ui.box_seal import Seal, RestoredBox
from editor_ui.box_setup import PATH
from editor_ui.invite import HOST
from render_upstash_pilot import make_app
from test_box_setup import SETUP, PORT
import test_box_setup as harness
from test_editor_invite import req
from test_upstash_relay import running


@unittest.skipUnless(shutil.which("openssl"),"OpenSSL CLI required")
class SealTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        k=subprocess.run(["openssl","genpkey","-algorithm","RSA","-pkeyopt","rsa_keygen_bits:4096"],
                         capture_output=True,check=True,timeout=15).stdout
        cls.private=base64.b64encode(k).decode()

    def test_restore_from_encrypted_config_but_no_setup_route(self):
        seal=Seal(self.private)
        cipher=seal.seal(PORT.encode())
        self.assertNotIn(PORT,cipher)
        self.assertEqual(seal.open(cipher),PORT)
        self.assertNotEqual(cipher,seal.seal(PORT.encode()))
        env=harness.SetupTests().inputs(FORGE_BOX_SETUP_TICKET="",FORGE_BOX_SEAL_PRIVATE=self.private,
                                FORGE_BOX_SEALED_TOKEN=cipher,FORGE_BOX_SEALED_UNTIL=str(int(time.time())+180))
        app=make_app(("127.0.0.1",0),HOST,env)
        self.assertEqual(app.box_setup.authorization(),"Bearer "+PORT)
        with running(app) as port:
            self.assertEqual(req(port,"GET",PATH)[0],404)

    def test_corruption_and_expiry_are_rejected(self):
        seal=Seal(self.private)
        sealed=bytearray(base64.b64decode(seal.seal(PORT.encode())))
        sealed[-1]^=1
        with self.assertRaises(ValueError):
            seal.open(base64.b64encode(sealed).decode())
        with self.assertRaises(ValueError):
            RestoredBox(self.private,seal.seal(PORT.encode()),0)

    def test_setup_returns_ciphertext_only_to_authorized_post(self):
        env=harness.SetupTests().inputs(FORGE_BOX_SEAL_PRIVATE=self.private)
        with running(make_app(("127.0.0.1",0),HOST,env)) as port:
            code,_,body=harness.SetupTests().wire(port,SETUP+"\n"+PORT)
            self.assertEqual(code,200)
            self.assertNotIn(PORT.encode(),body)
            self.assertIn(b'"sealed"',body)
            self.assertEqual(harness.SetupTests().wire(port,SETUP+"\n"+PORT)[0],401)
