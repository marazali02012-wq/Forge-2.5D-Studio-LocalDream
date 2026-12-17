"""One-off Workers Free QA client; no provider registration or deployment."""
import argparse, base64, hashlib, io, json, os, re, time, urllib.error, urllib.request, uuid
from pathlib import Path
from PIL import Image

MODEL = '@cf/black-forest-labs/flux-2-klein-4b'
MAX_BODY = 20 * 1024 * 1024
RESERVE = 60  # Conservative reserve per text-only 2-tile result (published 52.10).
COMMON = ' Head to toe, both boots visible, clear face, readable silhouette, simple background, original fantasy card illustration, no lettering, no border.'
CARDS = [(name,p+COMMON) for name,p in [
 ('01-koz-buyucusu','One full-body ember mage, copper-trimmed red cloak, one amber crystal staff, warm forge light.'),
 ('02-ayaz-muhafizi','One full-body frost sentinel, steel-blue layered armor, one clearly visible ice-edged shield, soft winter light.'),
 ('03-zehir-eczacisi','One full-body poison alchemist, bronze half mask with eyes visible, olive leather coat, one clearly visible green glass flask.'),
 ('04-kok-ustasi','One full-body root shaman, weathered bark armor, amber vine staff, warm forest light.'),
 ('05-tunc-zanaatkari','One full-body bronze artificer, tool belt and brass shoulder plates, one glowing lantern, quiet workshop.'),
]]

class Stop(Exception): pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def preflight(key, account, plan, remaining, first, count):
    if not key or not re.fullmatch(r'[A-Za-z0-9_-]+',key): raise Stop('Güvenli API anahtarı yok veya biçimi geçersiz.')
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account): raise Stop('Hesap kimliği geçersiz.')
    if plan!='free': raise Stop('Workers Free doğrulanmadı.')
    if not (1<=first<=5 and 1<=count<=6-first): raise Stop('Yalnız 5 sabit portre sırayla denenebilir.')
    if not (RESERVE*count<=remaining<=10000): raise Stop('Doğrulanmış kalan ücretsiz kota yetersiz/geçersiz.')
    return CARDS[first-1:first-1+count]

def form(prompt):
    boundary='ForgeQA'+uuid.uuid4().hex
    parts=[f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k,v in [('prompt',prompt),('width','512'),('height','768')]]
    return f'multipart/form-data; boundary={boundary}', (''.join(parts)+f'--{boundary}--\r\n').encode()

def decode(body):
    try:
        data=json.loads(body)
        if data.get('success') is not True: raise ValueError()
        raw=base64.b64decode(data['result']['image'],validate=True)
        fmt={ 'PNG':'.png','JPEG':'.jpg','WEBP':'.webp'}
        with Image.open(io.BytesIO(raw)) as im:
            if im.size!=(512,768): raise Stop(f'Boyut yanlış: {im.width}×{im.height}; duruldu.')
            suffix=fmt[im.format]
            im.verify()
        with Image.open(io.BytesIO(raw)) as im: im.load()
        return raw,suffix
    except Stop: raise
    except Exception: raise Stop('Yanıt geçerli, çözülebilen bir 512×768 görsel değil.')

def request_for(account,key):
    opener=urllib.request.build_opener(NoRedirect())
    url=f'https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}'
    def post(prompt):
        c,b=form(prompt)
        req=urllib.request.Request(url,data=b,method='POST',headers={'Authorization':'Bearer '+key,'Content-Type':c,'Accept':'application/json'})
        try:
            with opener.open(req,timeout=60) as r:
                raw=r.read(MAX_BODY+1)
                if len(raw)>MAX_BODY: raise Stop('Yanıt boyut sınırını aştı; duruldu.')
                return raw
        except urllib.error.HTTPError as e: raise Stop(f'Cloudflare HTTP {e.code}; yeniden denenmedi.')
        except (OSError, urllib.error.URLError): raise Stop('Ağ veya zaman aşımı; yeniden denenmedi.')
    return post

def batch(out, cards, post):
    out.mkdir(mode=0o700,parents=True,exist_ok=True)
    for name,prompt in cards:
        # Claim before POST; uncertain outcomes are never auto-resubmitted, even on a fresh process.
        flag=out/(name+'.attempted')
        try:
            with flag.open('x') as f: f.write('Network call attempted or pending. Do not auto-retry.\n')
        except FileExistsError: raise Stop(f'{name}: daha önce denendi; yeniden gönderilmedi.')
        start=time.monotonic()
        raw,suffix=decode(post(prompt))
        wall=round(time.monotonic()-start,3)
        with (out/(name+suffix)).open('xb') as f: f.write(raw)
        record={'model':MODEL,'width':512,'height':768,'bytes':len(raw),
                'sha256':hashlib.sha256(raw).hexdigest(),'end_to_end_s':wall,
                'queue_s':None,'watermark_visual_status':'pending','quality_status':'pending'}
        with (out/(name+'.json')).open('x') as f: json.dump(record,f,indent=2)
        print(name,wall,'sn',record['sha256'],flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--verified-free',action='store_true',help='Yalnız hesap ve planı panelde hemen önce doğruladıysan.')
    p.add_argument('--remaining',type=int,required=True,help='Panelden doğruladığın kalan ücretsiz nöron; tahmin değil.')
    p.add_argument('--first',type=int,default=1); p.add_argument('--count',type=int,default=1)
    p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    key=os.environ.get('CLOUDFLARE_API_TOKEN',''); acc=os.environ.get('CLOUDFLARE_ACCOUNT_ID','')
    try:
        cards=preflight(key,acc,'free' if a.verified_free else 'unknown',a.remaining,a.first,a.count)
        batch(a.output,cards,request_for(acc,key))
    except Stop as e: p.exit(2,str(e)+'\n')

if __name__=='__main__':main()
