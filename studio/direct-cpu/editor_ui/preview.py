"""Recreate only the pinned public editor on the isolated HTTPS test host."""
from urllib.request import HTTPRedirectHandler, build_opener
from urllib.error import HTTPError, URLError
from threading import Lock

from .build import build, PIN

HOST = "forge-upstash-relay-qa.onrender.com"
SOURCE = "https://forge-r70-editor-preview.onrender.com/"
LIMIT = 5_000_000
_cache = None
_lock = Lock()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def page(handler, *, studio=False):
    if handler.path != ("/qa/studio" if studio else "/qa/editor") or handler.one("Host") != HOST or not handler.host_ok():
        return False
    global _cache
    if _cache is None:
        # Bound the one download; concurrent requests fail fast rather than queue.
        if not _lock.acquire(blocking=False):
            handler.info(503, error="Test ekranı hazırlanıyor. Yeniden dene.")
            return True
        try:
            if _cache is None:
                with build_opener(NoRedirect()).open(SOURCE, timeout=8) as response:
                    data = response.read(LIMIT + 1)
                if len(data) > LIMIT:
                    raise ValueError(PIN)
                _cache = build(data)
        except (ValueError, HTTPError, URLError, OSError):
            handler.info(503, error="Test ekranının kaynak sürümü doğrulanamadı.")
            return True
        finally:
            _lock.release()
    content = _cache
    if studio:
        content = content.replace(b'<dialog id="f3-panel"', b'<dialog id="f3-panel" data-f3-session="1"', 1)
    handler.reply(200, content, "text/html; charset=utf-8", {
        "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
        "X-Robots-Tag": "noindex, nofollow",
    })
    return True
