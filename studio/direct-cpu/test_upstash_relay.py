import base64
from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib
import struct
import threading
import unittest

from serve_static import LIVE

BROWSER = '1' * 64
WORKER = '2' * 64
BASIC = 'Basic ' + base64.b64encode(b'pilot:unit').decode()
BODY = b'glTF' + struct.pack('<II', 2, 28) + b' ' * 16

@contextmanager
def running(server):
    t = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01})
    t.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        t.join()
        server.server_close()

def query(port, method='POST', path='/v1/generate', **more):
    c = HTTPConnection('127.0.0.1', port, timeout=3)
    headers = {'Host': '127.0.0.1', 'Origin': LIVE, 'Authorization': 'Bearer ' + BROWSER, 'Content-Type': 'image/png'}
    headers.update(more)
    try:
        c.request(method, path, b'test-image' if method == 'POST' else None, headers)
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()
    finally:
        c.close()

class FakeUpstream(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass
    def do_POST(self):
        s = self.server
        s.received.append((self.path, self.headers.get('Authorization'),
                           self.headers.get('X-Forge-Worker-Token'),
                           self.rfile.read(int(self.headers['Content-Length']))))
        self.send_response(s.code)
        self.send_header('Content-Type', 'model/gltf-binary')
        self.send_header('Content-Length', str(len(BODY)))
        self.send_header('X-Forge-GLB-SHA256', s.digest)
        # These must never be passed back to the browser.
        self.send_header('Set-Cookie', 'not-for-browser=1')
        self.send_header('Location', 'https://other.invalid/')
        self.end_headers()
        self.wfile.write(BODY)

class RelayTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('upstash_relay'),
                             'Forge relay must implement the browser/Upstash auth split')
        self.relay = importlib.import_module('upstash_relay')

    @contextmanager
    def endpoints(self, code=200, digest=None):
        u = ThreadingHTTPServer(('127.0.0.1', 0), FakeUpstream)
        u.received, u.code, u.digest = [], code, digest or sha256(BODY).hexdigest()
        with running(u) as gateway:
            s = self.relay.make_relay(('127.0.0.1', 0), {'127.0.0.1'}, LIVE,
                                      BROWSER, WORKER, 'pilot:unit', 'pilot-7860.preview.box.upstash.com')
            # Socket fixture only: production always uses the pinned verified HTTPS host.
            s.open_upstream = lambda: HTTPConnection('127.0.0.1', gateway, timeout=2)
            with running(s) as port:
                yield port, u.received

    def test_preflight_stays_on_relay(self):
        with self.endpoints() as (port, received):
            status, headers, _ = query(port, 'OPTIONS', **{'Access-Control-Request-Method': 'POST'})
            self.assertEqual(status, 204)
            self.assertEqual(headers['Access-Control-Allow-Origin'], LIVE)
            self.assertEqual(received, [])

    def test_forwards_once_with_separate_credentials_and_returns_verified_bytes(self):
        with self.endpoints() as (port, received):
            status, headers, body = query(port)
            self.assertEqual((status, body), (200, BODY))
            self.assertEqual(headers['X-Forge-GLB-SHA256'], sha256(BODY).hexdigest())
            self.assertNotIn('Set-Cookie', headers)
            self.assertNotIn('Location', headers)
            self.assertEqual(received, [('/v1/generate', BASIC, WORKER, b'test-image')])

    def test_rejects_other_origin_token_route_and_type(self):
        with self.endpoints() as (port, received):
            self.assertEqual(query(port, Origin='https://other.invalid')[0], 403)
            self.assertEqual(query(port, Authorization='Bearer ' + WORKER)[0], 401)
            self.assertEqual(query(port, path='/v1/generate-rig')[0], 404)
            self.assertEqual(query(port, **{'Content-Type': 'text/plain'})[0], 415)
            self.assertEqual(query(port, Host='other.invalid')[0], 403)
            self.assertEqual(received, [])

    def test_rejects_unverified_response_without_retry(self):
        for digest in ('0' * 64, 'é' * 64):
            with self.subTest(digest=digest), self.endpoints(digest=digest) as (port, received):
                self.assertEqual(query(port)[0], 502)
                self.assertEqual(len(received), 1)

    def test_does_not_follow_redirect_or_echo_gateway_error(self):
        for code in (302, 401, 403):
            with self.subTest(code=code), self.endpoints(code=code) as (port, received):
                status, headers, body = query(port)
                self.assertEqual(status, 502)
                self.assertNotIn('Location', headers)
                self.assertNotIn(b'pilot:unit', body)
                self.assertEqual(len(received), 1)

    def test_worker_checks_separate_header(self):
        r = self.relay
        for auth in ('Bearer ' + BROWSER, BASIC):
            worker = object.__new__(r.WorkerHandler)
            worker.server = type('S', (), {'token': WORKER.encode()})()
            worker.one = lambda k: auth if k == 'Authorization' else None
            self.assertFalse(worker.authorized())
            worker.one = lambda k: WORKER if k == 'X-Forge-Worker-Token' else auth
            self.assertTrue(worker.authorized())

    def test_rejects_bad_config(self):
        for addr, token in [('evil.invalid', WORKER), ('evil.preview.box.upstash.com.evil.invalid', WORKER),
                            ('pilot-7860.preview.box.upstash.com', BROWSER)]:
            with self.assertRaises(ValueError):
                self.relay.make_relay(('127.0.0.1', 0), {'127.0.0.1'}, LIVE, BROWSER, token, 'pilot:unit', addr)
