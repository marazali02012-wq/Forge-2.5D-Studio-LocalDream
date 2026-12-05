"""Opt-in static pilot: Forge CORS terminates before the protected Upstash edge."""
import argparse
import base64
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import hmac
from ipaddress import IPv4Address, IPv4Network
import os
from pathlib import Path
import re
import struct
import time
from urllib.parse import urlsplit

from serve_static import Handler, Server, LIVE, LIMIT_IN, LIMIT_OUT, MIME, COMPUTE_SECONDS
from editor_ui import invite as studio, box_setup

ROUTE = "/v1/generate"
HOST = r"[a-z0-9][a-z0-9-]{0,61}\.preview\.box\.upstash\.com"
KEY = r"[a-f0-9]{64}"
WORKER_HEADER = "X-Forge-Worker-Token"
READY_ROUTE = "/v1/ready"
READY_HEADER = "X-Forge-Ready"
READY_VALUE = "static-v1"
WAKE_SECONDS = 42
EXECUTE_SECONDS = 217
BOX_PRIVATE = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


class WorkerHandler(Handler):
    def host_ok(self):
        if super().host_ok():
            return True
        public = getattr(self.server, "proxy_public", None)
        if not public or self.one("X-Forwarded-Host") != public or not self.authorized():
            return False
        local, port = self.connection.getsockname()[:2]
        try:
            address = IPv4Address(local)
        except ValueError:
            return False
        return (any(address in subnet for subnet in BOX_PRIVATE)
                and self.one("Host") == f"{address}:{port}")

    def do_GET(self):
        if self.path != READY_ROUTE:
            return super().do_GET()
        if not self.host_ok() or not self.authorized():
            return self.info(404, error="Bulunamadı.")
        rt = self.server.runtime
        if not rt or not (rt / "runtime.json").is_file() or not (rt / "manager.py").is_file():
            return self.info(503, error="Motor hazır değil.")
        return self.reply(204, b"", "text/plain", {READY_HEADER: READY_VALUE})

    def authorized(self):
        key = self.one(WORKER_HEADER) or ""
        return len(key) == 64 and hmac.compare_digest(key.encode(), self.server.token)


class RelayHandler(Handler):
    def do_GET(self):
        if self.server.cold:
            if box_setup.route(self,"GET"):
                return
            if studio.get_page(self):
                return
            from editor_ui.preview import page
            if page(self):
                return
        if not self.host_ok() or self.path != "/health":
            return self.info(404, error="Bulunamadı.")
        return self.info(200, service="forge-upstash-relay", route="static-cold-v1" if self.server.cold else "static-v1")

    def wake_worker(self, upstream_auth):
        s = self.server
        deadline = time.monotonic() + s.wake_seconds
        for attempt in range(3):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            conn = s.open_probe(remaining)
            try:
                # Only this authenticated, bodyless GET may be retried. Never resend a POST.
                conn.request("GET", READY_ROUTE, headers={
                    "Authorization": upstream_auth,
                    WORKER_HEADER: s.worker_key,
                })
                r = conn.getresponse()
                if r.status == 204:
                    return r.getheader(READY_HEADER) == READY_VALUE and time.monotonic() < deadline
                if r.status not in (502, 503, 504):
                    return False
            except (OSError, HTTPException):
                if attempt == 2:
                    return False
            finally:
                conn.close()
            if attempt < 2:
                time.sleep(min(s.wake_retry_delay, max(0, deadline - time.monotonic())))
        return False

    def do_POST(self):
        s = self.server
        if s.cold and (box_setup.route(self,"POST") or studio.post_access(self)):
            return
        main = self.path == studio.MAIN_GENERATE
        allowed_origin = studio.main_origin(self) if main else self.one("Origin") == s.origin
        if s.cold and not main:
            allowed_origin |= studio.same_origin(self)
        if not self.host_ok() or not allowed_origin:
            return self.info(403, error="Bu editör adresi yetkili değil.")
        if self.path not in (ROUTE,studio.MAIN_GENERATE):
            return self.info(404, error="Bu deneme yalnız statik GLB destekler.")
        normal = False if main else self.authorized()
        invite = getattr(s, "studio_invite", None)
        session = studio.cookie(self) if invite and (main or studio.same_origin(self)) else None
        if not normal and (not invite or not invite.accepts(session, job=True)):
            return self.info(401, error="Test oturumu geçersiz veya kullanılmış.")
        upstream_auth = s.box_setup.authorization() if s.box_setup else s.basic
        if not upstream_auth:
            return self.info(503, error="Korumalı test motoru bağlı değil.")
        media = self.one("Content-Type")
        if media not in MIME:
            return self.info(415, error="PNG, JPEG veya WebP seç.")
        n = self.one("Content-Length") or ""
        if self.headers.get_all("Transfer-Encoding") or not re.fullmatch(r"[1-9][0-9]{0,7}", n):
            return self.info(400, error="Dosya boyutu doğrulanamadı.")
        size = int(n)
        if size > LIMIT_IN:
            return self.info(413, error="Fotoğraf en fazla 5 MiB olabilir.")
        if not s.compute.acquire(blocking=False):
            return self.info(429, error="Deneme motoru meşgul; iş kuyruğa alınmadı.")
        try:
            body = self.rfile.read(size)
            if len(body) != size:
                return self.info(400, error="Fotoğraf yüklemesi eksik.")
            if s.cold and not self.wake_worker(upstream_auth):
                return self.info(503, error="Üretim motoru zamanında açılamadı; görsel motora gönderilmedi.")
            if not normal and not invite.accepts(session, job=True, claim=True):
                return self.info(401, error="Test oturumu geçersiz veya kullanılmış.")
            conn = s.open_upstream()
            try:
                conn.request("POST", ROUTE, body=body, headers={
                    "Authorization": upstream_auth,
                    WORKER_HEADER: s.worker_key,
                    "Content-Type": media,
                    "Origin": "https://" + s.upstream_host,
                })
                r = conn.getresponse()
                if r.status == 429:
                    return self.info(429, error="Upstash motoru meşgul; iş kuyruğa alınmadı.")
                if r.status == 504:
                    return self.info(504, error="Üretim süre sınırında durduruldu.")
                if r.status != 200 or r.getheader("Content-Type") != "model/gltf-binary":
                    return self.info(502, error="Korumalı üretim sunucusu geçerli GLB döndürmedi.")
                glb = r.read(LIMIT_OUT + 1)
                digest = sha256(glb).hexdigest()
                claimed = r.getheader("X-Forge-GLB-SHA256") or ""
                if (not 28 <= len(glb) <= LIMIT_OUT
                        or struct.unpack_from("<4sII", glb) != (b"glTF", 2, len(glb))
                        or not re.fullmatch(KEY, claimed) or not hmac.compare_digest(digest, claimed)):
                    return self.info(502, error="Upstash GLB doğrulaması geçmedi.")
                return self.reply(200, glb, "model/gltf-binary", {
                    "X-Forge-GLB-SHA256": digest,
                    "Access-Control-Expose-Headers": "X-Forge-GLB-SHA256",
                })
            finally:
                conn.close()
        except TimeoutError:
            return self.info(504, error="Upstash denemesi süre sınırını aştı.")
        except (OSError, HTTPException):
            return self.info(502, error="Korumalı Upstash bağlantısı tamamlanamadı.")
        finally:
            s.compute.release()


def make_relay(address, hosts, origin, browser_key, worker_key, basic_pair, upstream_host, *, cold=False, setup=None):
    site = urlsplit(origin)
    if (site.scheme != "https" or not site.hostname or site.username or site.password
            or site.path or site.query or site.fragment or not hosts):
        raise ValueError("An exact HTTPS editor origin and permitted Host are required.")
    if not re.fullmatch(HOST, upstream_host):
        raise ValueError("Use the exact Upstash preview hostname.")
    if not all(re.fullmatch(KEY, key) for key in (browser_key, worker_key)) or browser_key == worker_key:
        raise ValueError("Use two independent 32-byte hex tokens.")
    user, sep, password = basic_pair.partition(":")
    if setup and (not cold or upstream_host != box_setup.BOX or hosts != {studio.HOST} or basic_pair):
        raise ValueError("Temporary setup is limited to the dedicated QA path.")
    if not setup and (not sep or not user or not password or not basic_pair.isascii() or len(basic_pair) > 256):
        raise ValueError("Configure a valid Upstash Basic auth pair on the relay only.")
    s = Server(address, None, browser_key.encode(), origin, hosts, 0)
    s.RequestHandlerClass = RelayHandler
    s.basic = None if setup else "Basic " + base64.b64encode(basic_pair.encode()).decode()
    s.box_setup = setup
    s.worker_key, s.upstream_host = worker_key, upstream_host
    s.cold = cold
    s.wake_seconds, s.wake_retry_delay = WAKE_SECONDS, 3
    s.open_probe = lambda seconds: HTTPSConnection(upstream_host, 443, timeout=seconds)
    s.open_upstream = lambda: HTTPSConnection(upstream_host, 443, timeout=EXECUTE_SECONDS if cold else COMPUTE_SECONDS + 10)
    return s


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=("relay", "worker"))
    p.add_argument("--bind", choices=("127.0.0.1", "0.0.0.0"), default="127.0.0.1")
    p.add_argument("--behind-https-proxy", action="store_true")
    p.add_argument("--port", type=int, default=7860)
    p.add_argument("--host", required=True, help="Exact Host as seen by this process")
    p.add_argument("--upstream-host", required=True, help="Exact Upstash preview hostname")
    p.add_argument("--editor-origin", default=LIVE)
    p.add_argument("--runtime", type=Path)
    args = p.parse_args()
    if args.bind != "127.0.0.1" and not args.behind_https_proxy:
        p.error("Public binding requires a configured HTTPS proxy.")
    if not re.fullmatch(HOST, args.upstream_host):
        p.error("Invalid Upstash preview hostname.")
    worker_key = os.environ.pop("FORGE_WORKER_TOKEN", "")
    browser_key = os.environ.pop("FORGE_RELAY_CLIENT_TOKEN", "")
    basic = os.environ.pop("FORGE_UPSTASH_BASIC_PAIR", "")
    address = (args.bind, args.port)
    if args.role == "relay":
        try:
            s = make_relay(address, {args.host}, args.editor_origin, browser_key, worker_key, basic,
                           args.upstream_host)
        except ValueError as e:
            p.error(str(e))
    else:
        if not re.fullmatch(KEY, worker_key) or not args.runtime or not (args.runtime / "manager.py").is_file():
            p.error("Worker needs its own token and an installed runtime.")
        s = Server(address, args.runtime, worker_key.encode(), "https://" + args.upstream_host,
                   {args.host}, 2)
        s.RequestHandlerClass = WorkerHandler
        s.proxy_public = args.upstream_host if args.behind_https_proxy else None
    with s:
        s.serve_forever()


if __name__ == "__main__":
    main()
