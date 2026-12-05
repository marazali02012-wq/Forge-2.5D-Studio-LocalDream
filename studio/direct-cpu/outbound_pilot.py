"""Short experimental single-job relay; the worker connects out over TLS."""
from dataclasses import dataclass, field
import base64
from pathlib import Path
from hashlib import sha256
import hmac
import re
import secrets
import struct
import time
from threading import Event

from serve_static import Handler, Server, LIVE, MIME, LIMIT_IN, LIMIT_OUT
from upstash_relay import KEY
from editor_ui.preview import page as qa_editor_page
from editor_ui import invite as studio


@dataclass
class Job:
    job_id: str
    media: str
    image: bytes
    claimed: bool = False
    finished: Event = field(default_factory=Event)
    result: bytes | None = None


QA_HTML = Path(__file__).with_name("qa_synthetic.html").read_bytes()
QA_JS = QA_HTML.split(b"<script>",1)[1].split(b"</script>",1)[0]
QA_CSP = "default-src 'none'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; script-src 'sha256-" + base64.b64encode(sha256(QA_JS).digest()).decode() + "'"


class PollHandler(Handler):
    def do_OPTIONS(self):
        if self.path not in (studio.CANARY_SESSION, studio.CANARY_GENERATE):
            return super().do_OPTIONS()
        if not studio.canary_origin(self) or self.one('Access-Control-Request-Method') != 'POST':
            return self.info(403, error='Köken veya rota kabul edilmedi.')
        return self.reply(204, b'', 'text/plain', {
            'Access-Control-Allow-Methods': 'POST',
            'Access-Control-Allow-Headers': 'Authorization, Content-Type',
        })

    def do_GET(self):
        if studio.get_page(self) or qa_editor_page(self):
            return
        if self.host_ok() and self.path == '/health':
            with self.server.job_lock:
                ready, busy = self.worker_ready(), self.server.job is not None
            return self.info(200, service='forge-upstash-relay', active=True, route='outbound-pilot', worker_ready=ready, busy=busy)
        if self.host_ok() and self.path == '/qa/synthetic':
            return self.reply(200, QA_HTML, 'text/html; charset=utf-8', {
                'Content-Security-Policy':QA_CSP, 'Referrer-Policy':'no-referrer'})
        return self.info(404, error='Bulunamadı.')

    def worker_ready(self):
        seen = self.server.worker_seen
        return seen is not None and time.monotonic()-seen < 12

    def body(self, limit):
        n = self.one('Content-Length') or ''
        if self.headers.get_all('Transfer-Encoding') or not re.fullmatch(r'[1-9][0-9]{0,7}', n):
            self.info(400, error='Dosya boyutu doğrulanamadı.')
            return None
        length = int(n)
        if length > limit:
            self.info(413, error='Dosya boyutu sınırı aşıldı.')
            return None
        data = self.rfile.read(length)
        if len(data) != length:
            self.info(400, error='Dosya eksik.')
            return None
        return data

    def do_POST(self):
        if not self.host_ok():
            return self.info(403, error='Adres uyuşmuyor.')
        if studio.post_access(self):
            return
        if self.path.startswith('/v1/worker/'):
            auth = self.one('Authorization') or ''
            if len(auth) != 71 or not hmac.compare_digest(auth.encode(), b'Bearer '+self.server.worker_key):
                return self.info(401, error='İşçi yetkisiz.')
            return self.worker()
        canary = self.path == studio.CANARY_GENERATE
        if not canary and self.path != '/v1/generate':
            return self.info(404, error='Yalnız statik GLB denemesi.')
        if canary:
            if not studio.canary_origin(self):
                return self.info(403, error='Editör kaynağı yetkisiz.')
            normal = False
            invite = self.server.studio_canary
            session = studio.canary_session(self)
        else:
            if self.one('Origin') not in (self.server.origin, 'https://'+self.one('Host')):
                return self.info(403, error='Editör kaynağı yetkisiz.')
            normal = self.authorized()
            invite = getattr(self.server,'studio_invite',None)
            session = studio.cookie(self) if invite and studio.same_origin(self) else None
        if not normal and (not invite or not invite.accepts(session,job=True)):
            return self.info(401, error='Deneme oturumu geçersiz veya kullanılmış.')
        media = self.one('Content-Type')
        if media not in MIME:
            return self.info(415, error='PNG, JPEG veya WebP seç.')
        s = self.server
        if not s.compute.acquire(False):
            return self.info(429, error='Bir deneme sürüyor; iş kuyruğa alınmadı.')
        try:
            with s.job_lock:
                ready = self.worker_ready()
            if not ready:
                return self.info(503, error="Hızlı motor çevrimdışı; iş kuyruğa alınmadı.")
            image = self.body(LIMIT_IN)
            if image is None:
                return
            j = Job(secrets.token_hex(16), media, image)
            with s.job_lock:
                ready = self.worker_ready()
                if ready:
                    if not normal and not invite.accepts(session,job=True,claim=True):
                        return self.info(401,error='Deneme oturumu geçersiz veya kullanılmış.')
                    s.job = j
            if not ready:
                return self.info(503, error="Hızlı motor çevrimdışı; iş kuyruğa alınmadı.")
            if not j.finished.wait(s.deadline_seconds):
                return self.info(504, error='Deneme süre sınırını aştı.')
            if j.result is None:
                return self.info(502, error='İşçi geçerli GLB döndürmedi.')
            return self.reply(200, j.result, 'model/gltf-binary', {
                'X-Forge-GLB-SHA256': sha256(j.result).hexdigest(),
                'Access-Control-Expose-Headers': 'X-Forge-GLB-SHA256'})
        finally:
            with s.job_lock:
                s.job = None
            s.compute.release()

    def worker(self):
        s = self.server
        if self.path == '/v1/worker/claim':
            if self.one('Content-Length') not in ('0', None) or self.headers.get_all('Transfer-Encoding'):
                return self.info(400, error='İstek gövdesi boş olmalı.')
            with s.job_lock:
                s.worker_seen = time.monotonic()
                j = s.job
                if j is not None and not j.claimed:
                    j.claimed = True
                    data, j.image = j.image, b''
                else:
                    j = None
            if j is None:
                return self.reply(204, b'', 'text/plain')
            return self.reply(200, data, j.media, {'X-Forge-Job': j.job_id})
        m = re.fullmatch(r'/v1/worker/(result|fail)/([a-f0-9]{32})', self.path)
        if not m:
            return self.info(404, error='Bulunamadı.')
        action, job_id = m.groups()
        with s.job_lock:
            j = s.job
            allowed = j is not None and j.claimed and not j.finished.is_set() and j.job_id == job_id
        if not allowed:
            return self.info(409, error='İş artık sonuç beklemiyor.')
        data = None
        if action == 'result':
            if self.one('Content-Type') != 'model/gltf-binary':
                return self.info(415, error='Gerçek GLB bekleniyor.')
            data = self.body(LIMIT_OUT)
            if data is None:
                return
            if len(data) < 28 or struct.unpack_from('<4sII', data) != (b'glTF', 2, len(data)):
                return self.info(422, error='GLB başlığı geçersiz.')
        elif self.one('Content-Length') not in ('0', None) or self.headers.get_all('Transfer-Encoding'):
            return self.info(400, error='İstek gövdesi boş olmalı.')
        with s.job_lock:
            accepted = s.job is j and not j.finished.is_set()
            if accepted:
                j.result = data
                j.finished.set()
        if not accepted:
            return self.info(409, error='İş artık sonuç beklemiyor.')
        return self.reply(204, b'', 'text/plain')


def make_poll_server(address, host, client_key, worker_key):
    from threading import Lock
    if not host or not all(re.fullmatch(KEY,k) for k in (client_key,worker_key)) or client_key == worker_key:
        raise ValueError('Two distinct pilot credentials are required.')
    app = Server(address, None, client_key.encode(), LIVE, {host}, 0)
    app.RequestHandlerClass = PollHandler
    app.worker_key = worker_key.encode()
    app.job_lock, app.job, app.worker_seen = Lock(), None, None
    app.deadline_seconds = 220
    return app
