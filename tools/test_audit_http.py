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
