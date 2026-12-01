import unittest
from unittest.mock import patch
from audit_http import public_request, NoRedirect

class AuditHTTPTests(unittest.TestCase):
    url="https://api.github.com/repos/a/b/commits/"+"a"*40
    def test_token(self):
        with patch.dict("os.environ",{"DRIVELINK_AUDIT_TOKEN":"fixture"}):
            self.assertEqual(public_request(self.url).get_header("Authorization"),"Bearer fixture")
    def test_no_token(self):
        with patch.dict("os.environ",{},clear=True):
            self.assertIsNone(public_request(self.url).get_header("Authorization"))
    def test_invalid_destination(self):
        for url in (self.url.replace("api.github.com","example.org"),self.url.replace("https:","http:"),self.url+"?x=1"):
            with self.assertRaises(ValueError):
                public_request(url)
    def test_redirect_denied(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,"",{},"https://example.org"))


from urllib.error import HTTPError
from audit_http import open_pinned

class RetryTests(unittest.TestCase):
    def test_transient_retry(self):
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
            opener=factory.return_value
            opener.open.side_effect=[HTTPError("url",500,"error",{},None),"ok"]
            self.assertEqual(open_pinned(public_request(AuditHTTPTests.url)),"ok")
            self.assertEqual(opener.open.call_count,2)
            sleep.assert_called_once_with(1)
    def test_retry_limit(self):
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep"):
            opener=factory.return_value
            opener.open.side_effect=HTTPError("url",503,"error",{},None)
            with self.assertRaises(HTTPError):
                open_pinned(public_request(AuditHTTPTests.url))
            self.assertEqual(opener.open.call_count,3)
    def test_no_retry_for_forbidden(self):
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
            opener=factory.return_value
            opener.open.side_effect=HTTPError("url",403,"error",{},None)
            with self.assertRaises(HTTPError):
                open_pinned(public_request(AuditHTTPTests.url))
            self.assertEqual(opener.open.call_count,1)
            sleep.assert_not_called()
    def test_bounded_rate_limit(self):
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
            opener=factory.return_value
            opener.open.side_effect=[HTTPError("url",429,"limit",{"Retry-After":"3"},None),"ok"]
            self.assertEqual(open_pinned(public_request(AuditHTTPTests.url)),"ok")
            sleep.assert_called_once_with(3)
    def test_long_rate_limit_fails(self):
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
            factory.return_value.open.side_effect=HTTPError("url",429,"limit",{"Retry-After":"60"},None)
            with self.assertRaises(HTTPError):
                open_pinned(public_request(AuditHTTPTests.url))
            sleep.assert_not_called()
    def test_primary_reset_bounded(self):
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep, patch("audit_http.time.time",return_value=100):
            factory.return_value.open.side_effect=[HTTPError("url",403,"limit",{"X-RateLimit-Remaining":"0","X-RateLimit-Reset":"103"},None),"ok"]
            self.assertEqual(open_pinned(public_request(AuditHTTPTests.url)),"ok")
            sleep.assert_called_once_with(4)
    def test_redirect_not_retried(self):
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
            factory.return_value.open.side_effect=HTTPError("url",302,"redirect",{},None)
            with self.assertRaises(HTTPError):
                open_pinned(public_request(AuditHTTPTests.url))
            sleep.assert_not_called()
    def test_network_retry_limit(self):
        from urllib.error import URLError
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
            factory.return_value.open.side_effect=URLError("offline")
            with self.assertRaises(URLError):
                open_pinned(public_request(AuditHTTPTests.url))
            self.assertEqual(factory.return_value.open.call_count,3)
            self.assertEqual(sleep.call_count,2)

    def test_http_error_resources_closed_on_terminal_rejection(self):
        import io
        for code, headers in [(403,{}),(302,{}),(429,{"Retry-After":"60"}),(429,{"Retry-After":"invalid"}),(403,{"X-RateLimit-Remaining":"0","X-RateLimit-Reset":"invalid"})]:
            body=io.BytesIO(b"fixture")
            error=HTTPError("url",code,"fixture",headers,body)
            with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
                factory.return_value.open.side_effect=error
                with self.assertRaises(HTTPError):
                    open_pinned(public_request(AuditHTTPTests.url))
                self.assertTrue(body.closed)
                sleep.assert_not_called()
    def test_http_error_resources_closed_on_retry_exhaustion(self):
        import io
        bodies=[io.BytesIO(b"fixture") for _ in range(3)]
        with patch("audit_http.build_opener") as factory, patch("audit_http.time.sleep") as sleep:
            factory.return_value.open.side_effect=[HTTPError("url",503,"fixture",{},b) for b in bodies]
            with self.assertRaises(HTTPError):
                open_pinned(public_request(AuditHTTPTests.url))
            self.assertTrue(all(b.closed for b in bodies))
            self.assertEqual(sleep.call_count,2)
