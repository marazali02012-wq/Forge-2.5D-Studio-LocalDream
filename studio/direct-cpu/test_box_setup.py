from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from hashlib import sha256
import time
import unittest

from editor_ui import box_setup
from editor_ui.invite import HOST, ORIGIN
from render_upstash_pilot import make_app
from test_editor_invite import req
from test_upstash_relay import BROWSER, WORKER, BODY, FakeUpstream, running

SETUP="4"*64
PORT="testOnlyFakeToken-1234567890"


class SetupTests(unittest.TestCase):
    def inputs(self, **kw):
        return {"FORGE_ACTIVATE_PILOT":"1","FORGE_PILOT_MODE":"cold","FORGE_RELAY_CLIENT_TOKEN":BROWSER,
                "FORGE_WORKER_TOKEN":WORKER,"FORGE_UPSTASH_HOST":box_setup.BOX,"FORGE_BOX_SETUP_TICKET":SETUP,
                "FORGE_BOX_SETUP_EXPIRES":str(int(time.time())+300)}|kw

    @contextmanager
    def pair(self):
        upstream=ThreadingHTTPServer(("127.0.0.1",0),FakeUpstream)
        upstream.received,upstream.code,upstream.digest=[],200,sha256(BODY).hexdigest()
        upstream.probes,upstream.ready_codes,upstream.ready_mark=[],[204],True
        with running(upstream) as prt:
            app=make_app(("127.0.0.1",0),HOST,self.inputs())
            app.open_probe=lambda t:HTTPConnection("127.0.0.1",prt,timeout=t)
            app.open_upstream=lambda:HTTPConnection("127.0.0.1",prt,timeout=2)
            with running(app) as port:
                yield (port,upstream)

    def wire(self, port, value, **headers):
        return req(port,"POST",box_setup.PATH,value,**({"Content-Type":"text/plain"}|headers))

    def gen(self, port):
        return req(port,"POST","/v1/generate",b"fixture",Authorization="Bearer "+BROWSER,**{"Content-Type":"image/png"})

    def test_seed_auth_exact_origin_no_echo_and_one_use(self):
        with self.pair() as (port,upstream):
            self.assertEqual(self.gen(port)[0],503)
            data=SETUP+"\n"+PORT
            self.assertEqual(self.wire(port,data,Origin="https://wrong.example")[0],403)
            self.assertEqual(self.wire(port,"5"*64+"\n"+PORT)[0],401)
            self.assertEqual(self.wire(port,data+"\n")[0],401)
            self.assertEqual((upstream.probes,upstream.received),([],[]))
            status,_,response=self.wire(port,data)
            self.assertEqual((status,response),(204,b""))
            self.assertEqual(self.wire(port,data)[0],401)
            self.assertNotIn(PORT.encode(),req(port,"GET",box_setup.PATH)[2])
            self.assertEqual(self.gen(port)[0],200)
            self.assertEqual(upstream.probes,[("/v1/ready","Bearer "+PORT,WORKER,None)])
            self.assertEqual(upstream.received,[("/v1/generate","Bearer "+PORT,WORKER,b"fixture")])

    def test_only_expected_test_host_port_and_mode(self):
        cases=[("other.onrender.com",self.inputs()),(HOST,self.inputs(FORGE_UPSTASH_HOST="other.preview.box.upstash.com")),
               (HOST,self.inputs(FORGE_PILOT_MODE="basic")),(HOST,self.inputs(FORGE_UPSTASH_BASIC_PAIR="x:y")),
               (HOST,self.inputs(FORGE_BOX_SETUP_TICKET=WORKER)),(HOST,self.inputs(FORGE_BOX_SETUP_EXPIRES="0"))]
        for host, env in cases:
            with running(make_app(("127.0.0.1",0),host,env)) as port:
                self.assertEqual(req(port,"GET",box_setup.PATH,Host=host)[0],404)

    def test_secret_expires_in_memory(self):
        t=[0]
        setup=box_setup.BoxSetup(SETUP,90,now=lambda:t[0])
        t[0]=30
        self.assertTrue(setup.configure((SETUP+"\n"+PORT).encode()))
        self.assertEqual(setup.authorization(),"Bearer "+PORT)
        t[0]=7230
        self.assertIsNone(setup.authorization())
        self.assertIsNone(setup.secret)
