import unittest
from unittest.mock import patch

from editor_ui import preview


class Request:
    path = "/qa/editor"

    def __init__(self, host, allowed=True):
        self.host, self.allowed, self.response = host, allowed, None

    def one(self, name):
        assert name == "Host"
        return self.host

    def host_ok(self):
        return self.allowed

    def info(self, code, **info):
        self.response = code, info

    def reply(self, code, body, media, headers):
        self.response = code, body, media, headers


class PreviewTests(unittest.TestCase):
    @patch.object(preview, "build_opener")
    def test_exact_host_and_path_only(self, opener):
        for request in (Request("other.onrender.com"), Request(preview.HOST, False)):
            self.assertFalse(preview.page(request))
        request = Request(preview.HOST)
        request.path = "/qa/editor?token=no"
        self.assertFalse(preview.page(request))
        opener.assert_not_called()

    @patch.object(preview, "build_opener")
    @patch.object(preview, "_cache", None)
    def test_changed_source_fails_closed(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b"source changed"
        request = Request(preview.HOST)
        self.assertTrue(preview.page(request))
        self.assertEqual(request.response[0], 503)
        self.assertIsNone(preview._cache)

    @patch.object(preview, "_cache", b"pinned rebuilt preview")
    def test_cached_preview_has_safe_headers(self):
        request = Request(preview.HOST)
        self.assertTrue(preview.page(request))
        self.assertEqual(request.response[:2], (200, b"pinned rebuilt preview"))
        self.assertEqual(request.response[3]["X-Frame-Options"], "DENY")
        self.assertEqual(request.response[3]["Referrer-Policy"], "no-referrer")
