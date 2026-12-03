"""Queue session persistence through two separate server lifetimes."""
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from local_link import LocalServer


@contextmanager
def running(directory, port=0):
    with LocalServer(port, directory, 1, None, 10) as server:
        server.enable_queue(directory)
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def request(server, path, headers=None, data=None):
    con = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    try:
        con.request("POST" if data else "GET", path, body=data, headers=headers or {})
        response = con.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        con.close()


def open_page(server, cookie=None):
    status, headers, body = request(server, "/", {"Cookie": cookie} if cookie else None)
    assert status == 200
    new_cookie = headers.get("Set-Cookie", "").split(";")[0]
    return {"Cookie": new_cookie or cookie,
            "X-Forge-Token": re.search(rb'data-token="([^"]+)', body)[1].decode()}


class ResumeTest(unittest.TestCase):
    def test_owner_can_list_after_restart_but_cannot_see_other_owner(self):
        with TemporaryDirectory() as path:
            directory = Path(path)
            with running(directory) as before:
                port = before.server_port
                a, b = open_page(before), open_page(before)
                def submit(owner):
                    code, _, data = request(before, "/jobs", owner | {
                        "Origin": before.origin, "Content-Type": "image/png"}, b"routing fixture")
                    self.assertEqual(code, 202)
                    return json.loads(data)["id"]
                aid, bid = submit(a), submit(b)
            with running(directory, port) as after:
                self.assertEqual(open_page(after, a["Cookie"]), a)
                self.assertEqual(open_page(after, b["Cookie"]), b)
                for session, own, other in ((a, aid, bid), (b, bid, aid)):
                    code, _, data = request(after, "/jobs", session)
                    self.assertEqual(code, 200)
                    self.assertEqual(json.loads(data)["jobs"][0]["id"], own)
                    self.assertEqual(request(after, f"/jobs/{other}", session)[0], 404)
                    self.assertEqual(request(after, f"/jobs/{other}/download", session)[0], 404)
                self.assertEqual(request(after, "/jobs")[0], 403)
            key = directory / "session.key"
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            self.assertEqual(len(key.read_bytes()), 32)
            key.chmod(0o644)
            with self.assertRaises(ValueError), LocalServer(0, directory, 1, None, 10) as rejected:
                rejected.enable_queue(directory)
