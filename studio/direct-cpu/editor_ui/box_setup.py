"""Temporary single-use setup for a dedicated protected Box test port."""
import base64
from hashlib import sha256
import hmac
import re
from subprocess import TimeoutExpired
from threading import Lock
import time

from .invite import same_origin, HEADERS as QUIET

PATH = "/qa/box-setup"
BOX = "vocal-monster-16598-7862.preview.box.upstash.com"
TICKET = re.compile(rb"[a-f0-9]{64}")
PORT_TOKEN = re.compile(rb"[A-Za-z0-9_.~-]{20,256}")
JS = """
const ticket=location.hash.slice(1);
if(location.hash)history.replaceState(null,'',location.pathname);
const form=document.querySelector('form'), message=document.querySelector('p'), input=document.querySelector('input');
if(!/^[a-f0-9]{64}$/.test(ticket)){form.hidden=true;message.textContent='Bu geçici kurulum bağlantısı geçersiz.'}
form.onsubmit=async e=>{
 e.preventDefault();
 const value=input.value.trim();input.value='';
 if(!/^[A-Za-z0-9_.~-]{20,256}$/.test(value)){message.textContent='Yalnız test portu erişim anahtarını yapıştır.';return}
 try{
  const r=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'text/plain'},body:ticket+'\\n'+value,redirect:'error',credentials:'omit',cache:'no-store'});
  if(![200,204].includes(r.status))throw Error();
  form.hidden=true;message.textContent='Korumalı test bağlantısı kaydedildi.';
  if(r.status===200){
   const sealed=(await r.json()).sealed;
   if(!/^[A-Za-z0-9+/=]{600,700}$/.test(sealed))throw Error();
   const display=document.createElement('textarea');
   display.readOnly=true;display.rows=6;display.cols=35;
   display.setAttribute('aria-label','Şifreli kurulum kaydı');display.value=sealed;
   message.after(display);
  };
 }catch{message.textContent='Kurulum tamamlanamadı veya bağlantının süresi doldu.'}
};
""".strip()
PAGE = ("<!doctype html><html lang=tr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<title>Forge test bağlantısı</title><h1>Forge test bağlantısı</h1><p role=status>Yalnız ayrı Upstash test portunun anahtarını kullan. Hesap şifresi girme.</p>"
        "<form><label>Test portu erişim anahtarı <input type=password autocomplete=off spellcheck=false required maxlength=256></label>"
        "<button>Test bağlantısını doğrula</button></form><script>"+JS+"</script></html>").encode()
H = QUIET | {"Content-Security-Policy": "default-src 'none'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; script-src 'sha256-"
              +base64.b64encode(sha256(JS.encode()).digest()).decode()+"'"}


class BoxSetup:
    def __init__(self, ticket, deadline, *, now=time.time, sealer=None):
        self.sealer=sealer
        if not TICKET.fullmatch(ticket.encode()):
            raise ValueError("Invalid setup authorization.")
        self.deadline=int(deadline)
        if not 0<self.deadline-now()<=600:
            raise ValueError("Expired setup authorization.")
        self.ticket=sha256(ticket.encode()).digest()
        self.now=now
        self.until=0
        self.secret=None
        self.lock=Lock()

    def configure(self, data):
        t, _, value=data.partition(b"\n")
        if not TICKET.fullmatch(t) or not PORT_TOKEN.fullmatch(value):
            return False
        with self.lock:
            if self.ticket is None or self.now()>=self.deadline or not hmac.compare_digest(self.ticket,sha256(t).digest()):
                return False
            self.ticket=None
            self.secret=value.decode()
            self.until=self.now()+7200
            return True

    def authorization(self):
        with self.lock:
            if not self.secret or self.now()>=self.until:
                self.secret=None
                return None
            return "Bearer "+self.secret


def route(handler, method):
    setup=getattr(handler.server,"box_setup",None)
    if handler.path!=PATH or not isinstance(setup,BoxSetup) or not handler.host_ok():
        return False
    if method=="GET":
        handler.reply(200,PAGE,"text/html; charset=utf-8",H)
        return True
    if not same_origin(handler):
        handler.info(403,error="Kurulum yetkisi yok.")
        return True
    n=handler.one("Content-Length") or ""
    if (handler.one("Content-Type")!="text/plain" or not re.fullmatch(r"[0-9]{2,3}",n)
            or not 85<=int(n)<=321 or handler.headers.get_all("Transfer-Encoding")):
        handler.info(400,error="Kurulum isteği geçersiz.")
    else:
        data=handler.rfile.read(int(n))
        if not setup.configure(data):
            handler.info(401,error="Kurulum bağlantısı geçersiz veya kullanılmış.")
        elif setup.sealer:
            try:
                sealed=setup.sealer.seal(data.split(b"\n",1)[1])
            except (ValueError,OSError,TimeoutExpired):
                handler.info(503,error="Geçici bağlantı alındı; şifreli kayıt üretilemedi.")
            else:
                handler.info(200,sealed=sealed)
        else:
            handler.reply(204,b"","text/plain")
    return True
