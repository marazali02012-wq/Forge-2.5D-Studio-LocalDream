from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.client import HTTPConnection
import importlib.util
import time
import unittest
from serve_static import LIVE
from test_upstash_relay import running, BODY, BROWSER, WORKER


class PollTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('outbound_pilot'), 'outbound pilot must exist')
        import outbound_pilot
        self.s = outbound_pilot.make_poll_server(('127.0.0.1',0), 'test.local', BROWSER, WORKER)
        self.s.deadline_seconds = 2
        self.cm = running(self.s)
        self.port = self.cm.__enter__()
        self.addCleanup(self.cm.__exit__,None,None,None)

    def req(self, path, key, body=b'', method='POST', **more):
        c=HTTPConnection('127.0.0.1',self.port,timeout=4)
        try:
            c.request(method,path,body,{'Host':'test.local','Authorization':'Bearer '+key,**more})
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read()
        finally:
            c.close()

    def send(self):
        return self.req('/v1/generate',BROWSER,b'image',Origin=LIVE,**{'Content-Type':'image/png'})

    def claim(self):
        for _ in range(50):
            r=self.req('/v1/worker/claim',WORKER)
            if r[0]!=204:return r
            time.sleep(.01)
        self.fail('worker did not receive a job')

    def test_only_work_token_reads_and_can_complete_only_once(self):
        self.assertEqual(self.req('/v1/worker/claim',BROWSER)[0],401)
        self.assertEqual(self.req('/v1/generate',WORKER,b'image',Origin=LIVE)[0],401)
        self.assertEqual(self.req('/v1/generate',BROWSER,method='OPTIONS',Origin=LIVE,
                                  **{'Access-Control-Request-Method':'POST'})[0],204)
        self.assertEqual(self.req('/v1/worker/claim',WORKER)[0],204)
        with ThreadPoolExecutor() as e:
            request=e.submit(self.send)
            status,headers,payload=self.claim()
            self.assertEqual((status,payload),(200,b'image'))
            self.assertEqual(self.send()[0],429)
            self.assertEqual(self.req('/v1/worker/claim',WORKER)[0],204)
            job=headers['X-Forge-Job']
            self.assertEqual(self.req('/v1/worker/result/'+'0'*32,WORKER,BODY,
                **{'Content-Type':'model/gltf-binary'})[0],409)
            self.assertEqual(self.req('/v1/worker/result/'+job,WORKER,BODY,
                **{'Content-Type':'model/gltf-binary'})[0],204)
            self.assertEqual(request.result()[2],BODY)
            self.assertEqual(self.req('/v1/worker/result/'+job,WORKER,BODY,
                **{'Content-Type':'model/gltf-binary'})[0],409)

    def test_synthetic_page_has_no_local_file_input_and_still_needs_key(self):
        status,headers,page=self.req('/qa/synthetic',BROWSER,method='GET')
        self.assertEqual(status,200)
        self.assertIn(b'FORGE_QA_SYNTHETIC',page)
        self.assertNotIn(b'type="file"',page)
        self.assertEqual(self.req('/v1/generate','0'*64,b'image',Origin='http://test.local')[0],403)
        self.assertEqual(self.req('/v1/generate','0'*64,b'image',Origin='https://test.local')[0],401)

    def test_no_worker_refuses_without_queue(self):
        self.assertEqual(self.send()[0],503)
        self.assertEqual(self.req('/v1/worker/claim',WORKER)[0],204)
        self.s.worker_seen -= 90
        self.assertEqual(self.send()[0],503)
        self.assertEqual(self.req('/v1/worker/claim',WORKER)[0],204)

    def test_worker_disappears_after_heartbeat_times_out_and_drops_image(self):
        self.assertEqual(self.req('/v1/worker/claim',WORKER)[0],204)
        self.s.deadline_seconds=.08
        self.assertEqual(self.send()[0],504)
        self.assertEqual(self.req('/v1/worker/claim',WORKER)[0],204)


class ScopedOwnerInviteTests(unittest.TestCase):
    def test_canary_uses_a_single_scoped_session_over_exact_origin(self):
        from editor_ui.invite import CANARY_GENERATE, CANARY_SESSION, HOST
        from render_upstash_pilot import make_app
        from test_editor_invite import req

        tokens = ('6'*64, '7'*64)
        env = {'FORGE_ACTIVATE_PILOT': '1', 'FORGE_PILOT_MODE': 'outbound',
               'FORGE_WORKER_TOKEN': WORKER, 'FORGE_RELAY_CLIENT_TOKEN': BROWSER,
               'FORGE_STUDIO_CANARY_INVITES': ','.join(tokens),
               'FORGE_STUDIO_PILOT_EXPIRES': str(int(time.time())+100)}
        app = make_app(('127.0.0.1', 0), HOST, env)
        with running(app) as port:
            preflight = {'Access-Control-Request-Method': 'POST'}
            self.assertEqual(req(port, 'OPTIONS', CANARY_GENERATE, **preflight)[0], 403)
            self.assertEqual(req(port, 'OPTIONS', CANARY_GENERATE, Origin=LIVE, **preflight)[0], 204)
            plain = {'Content-Type': 'text/plain'}
            self.assertEqual(req(port, 'POST', CANARY_SESSION, tokens[0], **plain)[0], 403)
            code, headers, session = req(port, 'POST', CANARY_SESSION, tokens[0], Origin=LIVE, **plain)
            self.assertEqual(code, 200)
            self.assertEqual(headers['Access-Control-Allow-Origin'], LIVE)
            self.assertNotIn('Set-Cookie', headers)
            self.assertEqual(req(port, 'POST', CANARY_SESSION, tokens[0], Origin=LIVE, **plain)[0], 401)
            self.assertEqual(req(port, 'POST', CANARY_SESSION, tokens[1], Origin=LIVE, **plain)[0], 200)
            auth = {'Content-Type': 'image/png', 'Authorization': 'ForgeSession '+session.decode()}
            self.assertEqual(req(port, 'POST', CANARY_GENERATE, b'image', **auth)[0], 403)
            self.assertEqual(req(port, 'POST', CANARY_GENERATE, b'image', Origin=LIVE,
                                 **(auth | {'Authorization': 'Bearer '+BROWSER}))[0], 401)
            self.assertEqual(req(port, 'POST', CANARY_GENERATE, b'image', Origin=LIVE, **auth)[0], 503)
            self.assertTrue(app.studio_canary.accepts(session.decode(), job=True))

    def test_private_cookie_claims_exactly_one_job_on_qa(self):
        from editor_ui.invite import HOST,ORIGIN,ACCESS
        from render_upstash_pilot import make_app
        invite='8'*64
        previous_worker='9'*64
        env={'FORGE_ACTIVATE_PILOT':'1','FORGE_PILOT_MODE':'outbound',
             'FORGE_WORKER_TOKEN':previous_worker,'FORGE_OUTBOUND_WORKER_TOKEN':WORKER,
             'FORGE_RELAY_CLIENT_TOKEN':BROWSER,'FORGE_STUDIO_INVITE':invite,
             'FORGE_STUDIO_INVITE_EXPIRES':str(int(time.time())+100)}
        app=make_app(('127.0.0.1',0),HOST,env)
        app.deadline_seconds=2
        with running(app) as port:
            def req(path,data=b'',**headers):
                c=HTTPConnection('127.0.0.1',port,timeout=4)
                try:
                    c.request('POST',path,data,{'Host':HOST,'Origin':ORIGIN}|headers)
                    r=c.getresponse()
                    return r.status,dict(r.getheaders()),r.read()
                finally: c.close()
            hdr={'Content-Type':'image/png'}
            self.assertEqual(req('/v1/generate',b'a',**hdr)[0],401)
            self.assertEqual(req(ACCESS,invite,Origin=LIVE,**{'Content-Type':'text/plain'})[0],403)
            status,headers,_=req(ACCESS,invite,**{'Content-Type':'text/plain'})
            self.assertEqual(status,204)
            cookie=headers['Set-Cookie'].split(';')[0]
            self.assertEqual(req('/v1/worker/claim',Authorization='Bearer '+previous_worker)[0],401)
            self.assertEqual(req('/v1/generate',b'a',Cookie=cookie,**hdr)[0],503)
            wa={'Authorization':'Bearer '+WORKER}
            self.assertEqual(req('/v1/worker/claim',**wa)[0],204)
            with ThreadPoolExecutor() as e:
                result=e.submit(req,'/v1/generate',b'new-image',Cookie=cookie,**hdr)
                for _ in range(60):
                    code,headers,photo=req('/v1/worker/claim',**wa)
                    if code==200: break
                    time.sleep(.02)
                self.assertEqual((code,photo),(200,b'new-image'))
                self.assertEqual(req('/v1/worker/result/'+headers['X-Forge-Job'],BODY,
                                     **(wa|{'Content-Type':'model/gltf-binary'}))[0],204)
                self.assertEqual(result.result()[2],BODY)
            self.assertEqual(req('/v1/generate',b'a',Cookie=cookie,**hdr)[0],401)
            self.assertEqual(req(ACCESS,invite,**{'Content-Type':'text/plain'})[0],401)
