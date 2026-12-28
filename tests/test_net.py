from http.client import HTTPResponse
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request

from quake.net import _CatalogueRedirects, fetch


class FetchTests(unittest.TestCase):
    def get(self, payload, **options):
        socket = Mock()
        socket.makefile.return_value = BytesIO(payload)
        response = HTTPResponse(socket)
        response.begin()
        with patch("urllib.request.OpenerDirector.open", return_value=response):
            return fetch("https://example.org/catalogue", tries=1, max_bytes=4, **options)

    def test_size_limit_applies_to_network_and_cached_files(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder) / "feed"
            for headers in (b"", b"Transfer-Encoding: chunked\r\n"):
                body = b"12345" if not headers else b"5\r\n12345\r\n0\r\n\r\n"
                with self.assertRaisesRegex(ValueError, "exceeds"):
                    self.get(b"HTTP/1.1 200 OK\r\n" + headers + b"\r\n" + body, cache_path=str(cache))
                self.assertFalse(cache.exists())
            self.assertEqual(self.get(b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\n1234", cache_path=str(cache)), b"1234")
            self.assertEqual(cache.read_bytes(), b"1234")
            cache.write_bytes(b"12345")
            with self.assertRaisesRegex(ValueError, "exceeds"):
                fetch("https://example.org/catalogue", str(cache), max_bytes=4)

    def test_incomplete_response_fails_and_no_content_is_empty(self):
        with self.assertRaisesRegex(ConnectionError, "Incomplete"):
            self.get(b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\n12")
        self.assertEqual(self.get(b"HTTP/1.1 204 No Content\r\n\r\n"), b"")

    def test_redirect_does_not_read_the_intermediate_body(self):
        stream = BytesIO(b"HTTP/1.1 302 Found\r\nLocation: /final\r\nContent-Length: 10000000\r\n\r\n")
        socket = Mock()
        socket.makefile.return_value = stream
        response = HTTPResponse(socket)
        response.begin()
        handler = _CatalogueRedirects()
        handler.parent = Mock()
        req = Request("https://example.org/catalogue")
        req.timeout = 3
        with patch.object(stream, "read", side_effect=AssertionError("read redirect body")):
            handler.http_error_302(req, response, 302, "Found", response.headers)
        redirected = handler.parent.open.call_args.args[0]
        self.assertEqual(redirected.full_url, "https://example.org/final")
