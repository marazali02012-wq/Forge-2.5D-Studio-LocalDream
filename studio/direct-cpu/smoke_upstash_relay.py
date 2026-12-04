"""Real CPU smoke through the relay and a local Basic gateway fixture; no Internet."""
import argparse
import base64
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import time

from serve_static import LIVE, Server
from test_upstash_relay import running
from upstash_relay import WorkerHandler, make_relay, WORKER_HEADER


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runtime", type=Path)
    p.add_argument("png", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    browser_key, worker_key = (secrets.token_hex(32) for _ in range(2))
    pair = "smoke:" + secrets.token_hex(16)
    basic = "Basic " + base64.b64encode(pair.encode()).decode()
    hostname = "fixture-7860.preview.box.upstash.com"
    worker = Server(("127.0.0.1", 0), a.runtime.resolve(), worker_key.encode(),
                    "https://" + hostname, {"worker.local"}, 2)
    worker.RequestHandlerClass = WorkerHandler
    calls = []

    class Gateway(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass
        def do_OPTIONS(self):
            self.send_error(403)
        def do_POST(self):
            if self.headers.get("Authorization") != basic:
                self.send_error(401)
                return
            calls.append(self.path)
            c = HTTPConnection("127.0.0.1", worker.server_port, timeout=222)
            try:
                c.request("POST", self.path, body=self.rfile.read(int(self.headers["Content-Length"])),
                          headers={"Host": "worker.local", "Origin": self.headers["Origin"],
                                   "Content-Type": self.headers["Content-Type"],
                                   WORKER_HEADER: self.headers[WORKER_HEADER]})
                r = c.getresponse()
                body = r.read()
                self.send_response(r.status)
                for key in ("Content-Type", "X-Forge-GLB-SHA256"):
                    if r.getheader(key):
                        self.send_header(key, r.getheader(key))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            finally:
                c.close()

    with running(worker):
        gate = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
        with running(gate):
            relay = make_relay(("127.0.0.1", 0), {"relay.local"}, LIVE,
                               browser_key, worker_key, pair, hostname)
            relay.open_upstream = lambda: HTTPConnection("127.0.0.1", gate.server_port, timeout=222)
            with running(relay) as port:
                c = HTTPConnection("127.0.0.1", port, timeout=240)
                headers = {"Host": "relay.local", "Origin": LIVE}
                try:
                    c.request("OPTIONS", "/v1/generate", headers=headers |
                              {"Access-Control-Request-Method": "POST",
                               "Access-Control-Request-Headers": "authorization,content-type"})
                    r = c.getresponse()
                    assert r.status == 204 and r.getheader("Access-Control-Allow-Origin") == LIVE
                    r.read()
                    assert not calls
                    start = time.monotonic()
                    c.request("POST", "/v1/generate", body=a.png.read_bytes(), headers=headers |
                              {"Authorization": "Bearer " + browser_key, "Content-Type": "image/png"})
                    r = c.getresponse()
                    out = r.read()
                    assert r.status == 200, (r.status, out[:160])
                    digest = sha256(out).hexdigest()
                    assert r.getheader("X-Forge-GLB-SHA256") == digest and calls == ["/v1/generate"]
                    a.output.write_bytes(out)
                    print(json.dumps({"scope": "local gateway fixture, real CPU GLB",
                                      "preflight": 204, "prod_upstash": False, "post": r.status,
                                      "seconds": round(time.monotonic() - start, 3),
                                      "bytes": len(out), "sha256": digest, "upstream_posts": len(calls)}))
                finally:
                    c.close()


if __name__ == "__main__":
    main()
