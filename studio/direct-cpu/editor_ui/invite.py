"""Single-use, short-lived invitation for the isolated Studio test only."""
import base64
from hashlib import sha256
import hmac
import re
import secrets
from threading import Lock
import time

from .preview import HOST

ORIGIN = "https://" + HOST
ACCESS = "/qa/access"
STUDIO = "/qa/studio"
MAIN_SESSION = "/forge-ai/session"
MAIN_GENERATE = "/forge-ai/generate"
MAIN_ORIGIN = "https://forge-r70-editor-preview.onrender.com"
CANARY_SESSION = "/canary/session"
CANARY_GENERATE = "/canary/generate"
COOKIE = "__Host-forge_test"
HEX = re.compile(r"[a-f0-9]{64}")
ACCESS_JS = """
async function claim(){
 const token=location.hash.slice(1);
 if(!token)return;
 history.replaceState(null,'',location.pathname);
 const status=document.querySelector('p');
 if(!/^[a-f0-9]{64}$/.test(token))return;
 status.textContent='Test bağlantısı açılıyor…';
 try{
  const r=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'text/plain'},body:token,credentials:'same-origin',redirect:'error',cache:'no-store'});
  if(r.status!==204)throw Error();
  location.replace('/qa/studio');
 }catch{status.textContent='Test bağlantısı geçersiz, süresi dolmuş veya kullanılmış.'}
}
window.addEventListener('hashchange',claim);
claim();
""".strip()
ACCESS_HTML = ("<!doctype html><html lang=tr><meta charset=utf-8>"
               "<meta name=viewport content='width=device-width,initial-scale=1'>"
               "<title>Forge Studio test erişimi</title><main><h1>Forge Studio testi</h1>"
               "<p role=status>Bu önizlemeyi açmak için sana verilen test bağlantısını kullan.</p>"
               "</main><script>" + ACCESS_JS + "</script></html>").encode()
CSP = ("default-src 'none'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; script-src 'sha256-"
       + base64.b64encode(sha256(ACCESS_JS.encode()).digest()).decode() + "'")
HEADERS = {"Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow"}


class Invite:
    def __init__(self, supplied, expires, *, now=time.time):
        if not isinstance(supplied,str) or not HEX.fullmatch(supplied):
            raise ValueError("Invalid testing invite.")
        self.now = now
        self.expiry = int(expires)
        if not 0 < self.expiry - now() <= 600:
            raise ValueError("Testing invite must expire within ten minutes.")
        self.digest = sha256(supplied.encode()).digest()
        self.lock = Lock()
        self.session = None
        self.until = 0
        self.spent = False

    def redeem(self, value):
        with self.lock:
            if self.session or self.now() >= self.expiry or not hmac.compare_digest(self.digest, sha256(value).digest()):
                return None
            self.session = secrets.token_hex(32)
            self.until = self.now() + 600
            return self.session

    def accepts(self, value, *, job=False, claim=False):
        with self.lock:
            if (not self.session or self.now() >= self.until or not value
                    or (job and self.spent) or not hmac.compare_digest(self.session, value)):
                return False
            if claim:
                self.spent = True
            return True


class Invites:
    def __init__(self, supplied, expires):
        tokens = supplied.split(",")
        if len(tokens) > 8 or len(set(tokens)) != len(tokens):
            raise ValueError("Use up to eight distinct invitations.")
        self.invites = tuple(Invite(token, expires) for token in tokens)

    def redeem(self, value):
        for invite in self.invites:
            if session := invite.redeem(value):
                return session
        return None

    def accepts(self, value, **kwargs):
        return any(invite.accepts(value, **kwargs) for invite in self.invites)


def cookie(handler):
    header = handler.one("Cookie") or ""
    if len(header)>4096:
        return None
    found = [part.strip().removeprefix(COOKIE+"=") for part in header.split(";")
             if part.strip().startswith(COOKIE+"=")]
    return found[0] if len(found)==1 and HEX.fullmatch(found[0]) else None


def same_origin(handler):
    return handler.one("Host")==HOST and handler.host_ok() and handler.one("Origin")==ORIGIN


def main_origin(handler):
    return (getattr(handler.server,"studio_main_enabled",False)
            and handler.one("Host")==HOST and handler.host_ok()
            and handler.one("Origin")==MAIN_ORIGIN and handler.one("Sec-Fetch-Site")=="same-origin")


def canary_origin(handler):
    return (getattr(handler.server, "studio_canary", None) is not None
            and handler.one("Host") == HOST and handler.host_ok()
            and handler.one("Origin") == MAIN_ORIGIN)


def canary_session(handler):
    header = handler.one("Authorization") or ""
    match = re.fullmatch(r"ForgeSession ([a-f0-9]{64})", header)
    return match[1] if match else None


def get_page(handler):
    invite = getattr(handler.server,"studio_invite",None)
    if not invite or handler.one("Host")!=HOST or not handler.host_ok():
        return False
    if handler.path==ACCESS:
        handler.reply(200, ACCESS_HTML, "text/html; charset=utf-8", HEADERS)
    elif handler.path==STUDIO:
        if not invite.accepts(cookie(handler)):
            handler.reply(303,b"","text/plain",{"Location":ACCESS,"Referrer-Policy":"no-referrer"})
        else:
            from .preview import page
            return page(handler, studio=True)
    else:
        return False
    return True


def post_access(handler):
    main=handler.path==MAIN_SESSION
    canary=handler.path==CANARY_SESSION
    if not main and not canary and handler.path!=ACCESS:
        return False
    invite = getattr(handler.server,"studio_canary" if canary else "studio_invite",None)
    allowed = canary_origin(handler) if canary else main_origin(handler) if main else same_origin(handler)
    if not invite or not allowed:
        handler.info(403,error="Test bağlantısı kabul edilmedi.")
        return True
    if (handler.one("Content-Type")!="text/plain" or handler.one("Content-Length")!="64"
            or handler.headers.get_all("Transfer-Encoding")):
        handler.info(400,error="Test bağlantısı geçersiz.")
        return True
    value=handler.rfile.read(64)
    token=invite.redeem(value)
    if not token:
        handler.info(401,error="Test bağlantısı geçersiz veya kullanılmış.")
    elif canary:
        handler.reply(200, token.encode(), "text/plain")
    else:
        handler.reply(204,b"","text/plain",{"Set-Cookie":COOKIE+"="+token+
                      "; Path=/; Max-Age=600; HttpOnly; Secure; SameSite=Strict"})
    return True
