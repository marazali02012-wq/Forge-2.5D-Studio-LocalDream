"""Loopback Box-edge fixture; simulated wake, followed by the real CPU worker."""
import argparse
import hashlib
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time

from serve_static import LIVE, Server
from test_upstash_relay import BROWSER, WORKER, BASIC, running
from upstash_relay import make_relay, WorkerHandler, READY_ROUTE, WORKER_HEADER

HOST = "pilot-7860.preview.box.upstash.com"


def run(runtime, image, target):
    data = image.read_bytes()
    with Server(("127.0.0.1", 0), runtime, WORKER.encode(), "https://" + HOST, {HOST}, 4) as worker:
        worker.RequestHandlerClass = WorkerHandler
        events = []
        activated = False

        class Gate(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def proxy(self):
                nonlocal activated
                if self.headers.get("Authorization") != BASIC:
                    return self.send_error(401)
                events.append((self.command, self.path))
                if not activated:
                    if self.command != "GET" or self.path != READY_ROUTE:
                        return self.send_error(503)
                    activated = True
                    return self.send_error(503)
                with_conn = HTTPConnection("127.0.0.1", worker.server_port, timeout=220)
                try:
                    payload = self.rfile.read(int(self.headers["Content-Length"])) if self.command == "POST" else None
                    headers = {"Host": HOST, WORKER_HEADER: self.headers[WORKER_HEADER]}
                    if self.command == "POST":
                        headers.update({"Content-Type": self.headers["Content-Type"], "Origin": self.headers["Origin"]})
                    with_conn.request(self.command, self.path, payload, headers)
                    reply = with_conn.getresponse()
                    body = reply.read()
                    self.send_response(reply.status)
                    for h in ("Content-Type", "X-Forge-Ready", "X-Forge-GLB-SHA256"):
                        if reply.getheader(h):
                            self.send_header(h, reply.getheader(h))
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                finally:
                    with_conn.close()
            do_GET = do_POST = proxy

        # Worker socket accepts only through the local gate; gate controls first access.
        with running(worker), running(ThreadingHTTPServer(("127.0.0.1", 0), Gate)) as gateway:
            s = make_relay(("127.0.0.1", 0), {"127.0.0.1"}, LIVE, BROWSER, WORKER,
                           "pilot:unit", HOST, cold=True)
            s.open_probe = lambda seconds: HTTPConnection("127.0.0.1", gateway, timeout=seconds)
            s.open_upstream = lambda: HTTPConnection("127.0.0.1", gateway, timeout=217)
            with running(s) as port:
                c = HTTPConnection("127.0.0.1", port, timeout=265)
                start = time.monotonic()
                try:
                    c.request("POST", "/v1/generate", data, {"Host": "127.0.0.1", "Origin": LIVE,
                              "Authorization": "Bearer " + BROWSER, "Content-Type": "image/png"})
                    r = c.getresponse()
                    glb = r.read()
                    if r.status != 200:
                        raise RuntimeError((r.status, glb))
                    digest = hashlib.sha256(glb).hexdigest()
                    assert digest == r.getheader("X-Forge-GLB-SHA256")
                    assert events == [("GET", READY_ROUTE), ("GET", READY_ROUTE), ("POST", "/v1/generate")]
                    target.write_bytes(glb)
                    return {"seconds": round(time.monotonic() - start, 3), "bytes": len(glb),
                            "sha256": digest, "gateway": "loopback simulated wake, actual TripoSR CPU",
                            "upstream_calls": events}
                finally:
                    c.close()

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime", "image", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.runtime, a.image, a.output), indent=2))
