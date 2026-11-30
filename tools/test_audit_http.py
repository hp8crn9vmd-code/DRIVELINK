import io
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from audit_http import fetch_json

URL = "https://api.github.com/repos/example/project/commits/abc"
def error(code, headers=None):
    return HTTPError(URL, code, "fixture", headers or {}, None)

class AuditHttpTests(unittest.TestCase):
    @patch("audit_http.time.sleep")
    @patch("audit_http.urlopen")
    def test_transient(self, call, sleep):
        call.side_effect = [error(503), io.BytesIO(b'{"ok":true}')]
        self.assertEqual(fetch_json(URL), {"ok": True})
        self.assertEqual(call.call_count, 2)
        sleep.assert_called_once_with(1)

    @patch("audit_http.time.sleep")
    @patch("audit_http.urlopen")
    def test_forbidden(self, call, sleep):
        call.side_effect = error(403)
        with self.assertRaises(HTTPError): fetch_json(URL)
        self.assertEqual(call.call_count, 1)
        sleep.assert_not_called()

    @patch("audit_http.time.sleep")
    @patch("audit_http.urlopen")
    def test_retry_after(self, call, sleep):
        call.side_effect = [error(429, {"Retry-After":"3"}), io.BytesIO(b'{}')]
        self.assertEqual(fetch_json(URL), {})
        sleep.assert_called_once_with(3)

    @patch("audit_http.time.sleep")
    @patch("audit_http.urlopen")
    def test_long_wait_fails(self, call, sleep):
        call.side_effect = error(429, {"Retry-After":"60"})
        with self.assertRaises(HTTPError): fetch_json(URL)
        sleep.assert_not_called()

    @patch("audit_http.time.sleep")
    @patch("audit_http.urlopen")
    def test_exhausted(self, call, sleep):
        call.side_effect = URLError("offline")
        with self.assertRaises(URLError): fetch_json(URL)
        self.assertEqual(call.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    @patch("audit_http.urlopen")
    def test_invalid_json(self, call):
        call.return_value = io.BytesIO(b'bad')
        with self.assertRaises(ValueError): fetch_json(URL)
        self.assertEqual(call.call_count, 1)
