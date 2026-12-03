"""Exercise dispatch and owner isolation through the local HTTP entry point."""
import http.client
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from local_link import LocalServer

class QueueBrowserTest(unittest.TestCase):
    def test_separate_browser_owners_and_direct_default(self):
        with TemporaryDirectory() as temp:
            with LocalServer(0, Path(temp), 1, None, 10) as direct:
                self.assertIsNone(getattr(direct, "queue", None))
            with LocalServer(0, Path(temp), 1, None, 10) as server:
                self.assertTrue(hasattr(server, "enable_queue"), "Optional browser queue is missing")
                server.enable_queue(Path(temp))
                thread = Thread(target=server.serve_forever)
                thread.start()
                def req(method, path, headers=None, image=None):
                    c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
                    try:
                        c.request(method, path, image, headers or {})
                        r = c.getresponse()
                        return r.status, dict(r.getheaders()), r.read()
                    finally:
                        c.close()
                def browser():
                    status, headers, html = req("GET", "/")
                    self.assertEqual(status, 200)
                    return {"Cookie": headers["Set-Cookie"].split(";")[0],
                            "X-Forge-Token": re.search(rb'data-token="([^"]+)', html)[1].decode()}
                try:
                    a,b = browser(), browser()
                    self.assertNotEqual(a, b)
                    headers = {"Origin": server.origin, "Content-Type":"image/png"}
                    self.assertEqual(req("POST", "/generate", a | headers, b"fixture")[0], 404)
                    code, _, body = req("POST", "/jobs", a | headers, b"fixture")
                    self.assertEqual(code, 202)
                    import json
                    jid=json.loads(body)["id"]
                    self.assertEqual(req("GET", "/jobs/"+jid, a)[0], 200)
                    self.assertEqual(req("GET", "/jobs/"+jid, b)[0], 404)
                    self.assertEqual(req("GET", "/jobs/"+jid+"/download", b)[0], 404)
                    self.assertEqual(req("GET", "/jobs/"+jid+"/download", a)[0], 409)
                finally:
                    server.shutdown()
                    thread.join()
