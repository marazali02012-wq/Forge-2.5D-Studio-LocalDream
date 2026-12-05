from http.client import HTTPConnection
from hashlib import sha256
from http.server import ThreadingHTTPServer
import time
import unittest

from editor_ui.invite import MAIN_GENERATE, MAIN_ORIGIN, MAIN_SESSION, HOST
from render_upstash_pilot import make_app
from test_editor_invite import ENV,TOKEN,req
from test_upstash_relay import running, BROWSER, FakeUpstream, BODY


class MainRewriteTests(unittest.TestCase):
    def app(self, enabled=True):
        env=ENV|{"FORGE_STUDIO_INVITE_EXPIRES":str(int(time.time())+300),
                 "FORGE_STUDIO_MAIN_REWRITE":"1" if enabled else "0"}
        return make_app(("127.0.0.1",0),HOST,env)

    def redeem(self, port, **over):
        headers={"Origin":MAIN_ORIGIN,"Sec-Fetch-Site":"same-origin","Content-Type":"text/plain"}|over
        return req(port,"POST",MAIN_SESSION,TOKEN,**headers)

    def generate(self, port, cookie="", **over):
        headers={"Origin":MAIN_ORIGIN,"Sec-Fetch-Site":"same-origin","Content-Type":"image/png","Cookie":cookie}|over
        return req(port,"POST",MAIN_GENERATE,b"fixture",**headers)

    def test_off_by_default_foreign_origin_and_fetch_site_rejected(self):
        with running(self.app(False)) as port:
            self.assertEqual(self.redeem(port)[0],403)
        with running(self.app()) as port:
            self.assertEqual(self.redeem(port,Origin="https://other.invalid")[0],403)
            self.assertEqual(self.redeem(port,**{"Sec-Fetch-Site":"cross-site"})[0],403)
            self.assertEqual(self.generate(port,Authorization="Bearer "+BROWSER)[0],401)
            self.assertEqual(self.generate(port,Origin="https://other.invalid")[0],403)

    def test_main_cookie_is_issued_without_domain_and_grants_one_post(self):
        edge=ThreadingHTTPServer(("127.0.0.1",0),FakeUpstream)
        edge.received,edge.code,edge.digest=[],200,sha256(BODY).hexdigest()
        edge.probes,edge.ready_codes,edge.ready_mark=[],[204],True
        with running(edge) as gateway:
            app=self.app()
            app.open_probe=lambda t:HTTPConnection("127.0.0.1",gateway,timeout=t)
            app.open_upstream=lambda:HTTPConnection("127.0.0.1",gateway,timeout=2)
            with running(app) as port:
                status,headers,_=self.redeem(port)
                self.assertEqual(status,204)
                self.assertNotIn("Domain=",headers["Set-Cookie"])
                self.assertIn("Secure; SameSite=Strict",headers["Set-Cookie"])
                cookie=headers["Set-Cookie"].split(";",1)[0]
                self.assertEqual(self.generate(port,cookie,**{"Sec-Fetch-Site":"cross-site"})[0],403)
                self.assertEqual(self.generate(port,cookie)[2],BODY)
                self.assertEqual(self.generate(port,cookie)[0],401)
                self.assertEqual(len(edge.received),1)
