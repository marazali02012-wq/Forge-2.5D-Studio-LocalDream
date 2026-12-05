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
