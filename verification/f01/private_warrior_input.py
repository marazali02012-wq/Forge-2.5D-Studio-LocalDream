"""Restore exactly the previously submitted warrior in the runner's temporary directory."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from zipfile import ZipFile, is_zipfile

SOURCE = '78be6bb8d1386e5dd443965a1cf0e236b57e1af5ab8120bbf3d31033f93391f1'
RPC = 'https://api.kaggle.com/v1/datasets.DatasetApiService/'
MAX = 8_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def signed(url):
    parts = urlsplit(url)
    host = parts.hostname or ''
    if (parts.scheme != 'https' or parts.username or parts.password or parts.port not in (None,443)
            or not any(host == root or host.endswith('.'+root) for root in ('storage.googleapis.com','kaggleusercontent.com'))):
        raise ValueError('Unexpected private download location')
    return Request(url, headers={'User-Agent':'ForgeStudio/1.0'})


def restore(path, credential):
    opener = build_opener(NoRedirect())
    auth = 'Basic '+base64.b64encode((credential['username']+':'+credential['key']).encode()).decode()
    body = json.dumps({'ownerSlug':credential['username'],'datasetSlug':'forge-warrior-test'}).encode()
    def rpc(name):
        request = Request(RPC+name, data=body, headers={'Authorization':auth,'Content-Type':'application/json','User-Agent':'ForgeStudio/1.0'})
        try:
            return opener.open(request,timeout=50)
        except HTTPError as exc:
            if name == 'DownloadDataset' and exc.code in (301,302,303,307,308):
                return opener.open(signed(exc.headers['Location']),timeout=60)
            raise RuntimeError(f'{name} HTTP {exc.code}') from None
    with rpc('GetDataset') as resp:
        if json.loads(resp.read(262144)).get('isPrivate') is not True:
            raise ValueError('Private dataset not verified')
    with rpc('DownloadDataset') as resp:
        raw=resp.read(MAX+1)
        if resp.headers.get_content_type() == 'application/json':
            meta=json.loads(raw)
            with opener.open(signed(meta.get('url') or meta['redirectUrl']),timeout=60) as data:
                raw=data.read(MAX+1)
    if len(raw)>MAX:
        raise ValueError('Source too large')
    if is_zipfile(io.BytesIO(raw)):
        with ZipFile(io.BytesIO(raw)) as z:
            accepted=[]
            for entry in z.infolist():
                if entry.filename.lower().endswith(('.png','.jpg','.jpeg','.webp')) and entry.file_size <= 5*1024*1024:
                    value=z.read(entry)
                    if hashlib.sha256(value).hexdigest()==SOURCE:
                        accepted.append(value)
            if len(accepted)!=1:
                raise ValueError('Original image unavailable in the private archive')
            raw=accepted.pop()
    if hashlib.sha256(raw).hexdigest()!=SOURCE or len(raw)>5*1024*1024 or not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Original PNG identity mismatch')
    path.write_bytes(raw)
    path.chmod(0o600)
    print('Private original PNG recovered and verified')


if __name__=='__main__':
    try:
        restore(Path(os.environ['IMAGE']),json.loads(os.environ['KAGGLE_JSON']))
    except Exception as exc:
        # Signed URLs, authentication and filenames are never logged.
        raise SystemExit(f'Private source unavailable ({str(exc) if isinstance(exc,(ValueError,RuntimeError)) else type(exc).__name__})') from None
