"""Opt-in static pilot: Forge CORS terminates before the protected Upstash edge."""
import argparse
import base64
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
import hmac
import os
from pathlib import Path
import re
import struct
from urllib.parse import urlsplit

from serve_static import Handler, Server, LIVE, LIMIT_IN, LIMIT_OUT, MIME, COMPUTE_SECONDS

ROUTE = "/v1/generate"
HOST = r"[a-z0-9][a-z0-9-]{0,61}\.preview\.box\.upstash\.com"
KEY = r"[a-f0-9]{64}"
WORKER_HEADER = "X-Forge-Worker-Token"


class WorkerHandler(Handler):
    def authorized(self):
        key = self.one(WORKER_HEADER) or ""
        return len(key) == 64 and hmac.compare_digest(key.encode(), self.server.token)


class RelayHandler(Handler):
    def do_GET(self):
        if not self.host_ok() or self.path != "/health":
            return self.info(404, error="Bulunamadı.")
        return self.info(200, service="forge-upstash-relay", route="static-v1")

    def do_POST(self):
        s = self.server
        if not self.host_ok() or self.one("Origin") != s.origin:
            return self.info(403, error="Bu editör adresi yetkili değil.")
        if self.path != ROUTE:
            return self.info(404, error="Bu deneme yalnız statik GLB destekler.")
        if not self.authorized():
            return self.info(401, error="Deneme anahtarı geçersiz.")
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
            conn = s.open_upstream()
            try:
                conn.request("POST", ROUTE, body=body, headers={
                    "Authorization": s.basic,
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


def make_relay(address, hosts, origin, browser_key, worker_key, basic_pair, upstream_host):
    site = urlsplit(origin)
    if (site.scheme != "https" or not site.hostname or site.username or site.password
            or site.path or site.query or site.fragment or not hosts):
        raise ValueError("An exact HTTPS editor origin and permitted Host are required.")
    if not re.fullmatch(HOST, upstream_host):
        raise ValueError("Use the exact Upstash preview hostname.")
    if not all(re.fullmatch(KEY, key) for key in (browser_key, worker_key)) or browser_key == worker_key:
        raise ValueError("Use two independent 32-byte hex tokens.")
    user, sep, password = basic_pair.partition(":")
    if not sep or not user or not password or not basic_pair.isascii() or len(basic_pair) > 256:
        raise ValueError("Configure a valid Upstash Basic auth pair on the relay only.")
    s = Server(address, None, browser_key.encode(), origin, hosts, 0)
    s.RequestHandlerClass = RelayHandler
    s.basic = "Basic " + base64.b64encode(basic_pair.encode()).decode()
    s.worker_key, s.upstream_host = worker_key, upstream_host
    s.open_upstream = lambda: HTTPSConnection(upstream_host, 443, timeout=COMPUTE_SECONDS + 10)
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
    with s:
        s.serve_forever()


if __name__ == "__main__":
    main()
