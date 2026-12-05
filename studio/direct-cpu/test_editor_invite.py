from http.client import HTTPConnection
from threading import Thread
import time
import unittest

from editor_ui.invite import Invite, HOST, ORIGIN, COOKIE
from render_upstash_pilot import make_app
from test_upstash_relay import running, BROWSER, WORKER

TOKEN="3"*64
ENV={"FORGE_ACTIVATE_PILOT":"1","FORGE_PILOT_MODE":"cold","FORGE_RELAY_CLIENT_TOKEN":BROWSER,
     "FORGE_WORKER_TOKEN":WORKER,"FORGE_UPSTASH_BASIC_PAIR":"pilot:unit",
     "FORGE_UPSTASH_HOST":"pilot-7860.preview.box.upstash.com","FORGE_STUDIO_INVITE":TOKEN}


def req(port,method,path,body=None,**over):
    c=HTTPConnection("127.0.0.1",port,timeout=2)
    try:
        c.request(method,path,body,{"Host":HOST,"Origin":ORIGIN,**over})
        r=c.getresponse()
        return r.status,dict(r.getheaders()),r.read()
    finally:
        c.close()


class InviteTests(unittest.TestCase):
    def app(self, **extra):
        return make_app(("127.0.0.1",0),HOST,ENV|{"FORGE_STUDIO_INVITE_EXPIRES":str(int(time.time())+300)}|extra)

    def test_only_same_origin_and_one_redemption(self):
        with running(self.app()) as port:
            self.assertEqual(req(port,"GET","/qa/studio")[0],303)
            self.assertEqual(req(port,"POST","/qa/access",TOKEN,Origin="https://other.invalid",**{"Content-Type":"text/plain"})[0],403)
            self.assertEqual(req(port,"POST","/qa/access","0"*64,**{"Content-Type":"text/plain"})[0],401)
            code,headers,_=req(port,"POST","/qa/access",TOKEN,**{"Content-Type":"text/plain"})
            self.assertEqual(code,204)
            for part in (COOKIE+"=","Path=/","HttpOnly","Secure","SameSite=Strict"):
                self.assertIn(part,headers["Set-Cookie"])
            self.assertEqual(req(port,"POST","/qa/access",TOKEN,**{"Content-Type":"text/plain"})[0],401)

    def test_cross_origin_cookie_cannot_submit_even_from_live_origin(self):
        with running(self.app()) as port:
            _,head,_=req(port,"POST","/qa/access",TOKEN,**{"Content-Type":"text/plain"})
            session=head["Set-Cookie"].split(";",1)[0]
            code,_,_=req(port,"POST","/v1/generate",b"image",Cookie=session,Origin="https://forge-r70-editor-preview.onrender.com",**{"Content-Type":"image/png"})
            self.assertEqual(code,401)
            self.assertEqual(req(port,"POST","/v1/generate",b"image",Cookie=session+"; "+session,**{"Content-Type":"image/png"})[0],401)

    def test_access_page_does_not_publish_key_and_has_csp(self):
        with running(self.app()) as port:
            code,headers,body=req(port,"GET","/qa/access")
            self.assertEqual(code,200)
            self.assertNotIn(TOKEN.encode(),body)
            self.assertIn("frame-ancestors 'none'",headers["Content-Security-Policy"])
            self.assertEqual(headers["Referrer-Policy"],"no-referrer")

    def test_falls_closed_if_past_expiry_or_activation_off(self):
        bad=(self.app(FORGE_STUDIO_INVITE_EXPIRES="0"),self.app(FORGE_ACTIVATE_PILOT="0"),
             self.app(FORGE_STUDIO_INVITE=WORKER))
        for app in bad:
            with running(app) as port:
                self.assertEqual(req(port,"GET","/qa/access")[0],404)
                self.assertEqual(req(port,"POST","/qa/access",TOKEN,**{"Content-Type":"text/plain"})[0],503)

    def test_double_claim_and_expiry(self):
        clock=[0]
        i=Invite(TOKEN,120,now=lambda:clock[0])
        session=i.redeem(TOKEN.encode())
        results=[]
        threads=[Thread(target=lambda:results.append(i.accepts(session,job=True,claim=True))) for _ in range(3)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(sum(results),1)
        self.assertTrue(i.accepts(session))
        clock[0]=601
        self.assertFalse(i.accepts(session))
