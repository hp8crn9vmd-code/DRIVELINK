import unittest
from preflight import inspect,pom_url,fetch_metadata,retry_delay
from urllib.error import HTTPError
from datetime import datetime, timezone
from unittest.mock import Mock
import io

class PreflightTests(unittest.TestCase):
    def test_allowlist(self):
        self.assertTrue(pom_url("org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.21","central").startswith("https://repo.maven.apache.org/"))
        for coord,repo in (("g:a:1","central"),("org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.21","google")):
            with self.assertRaises(ValueError):
                pom_url(coord,repo)
    def test_metadata_identity(self):
        data=b'<project xmlns="http://maven.apache.org/POM/4.0.0"><groupId>g</groupId><artifactId>a</artifactId><version>1</version></project>'
        self.assertEqual(inspect(data,"g:a:1")["status"],"OBSERVED_NOT_APPROVED")
        with self.assertRaises(ValueError):
            inspect(data,"g:a:2")
    def test_dtd_rejected(self):
        with self.assertRaises(ValueError):
            inspect(b'<!DOCTYPE project><project/>',"g:a:1")

    def test_transient_retry_is_bounded(self):
        opener=Mock()
        opener.open.side_effect=[HTTPError("https://example.test",429,"limited",{"Retry-After":"7"},io.BytesIO()) for _ in range(3)]
        delays=[]
        result=fetch_metadata(opener,"https://example.test","g:a:1",sleep=delays.append)
        self.assertEqual(result["status"],"UNAVAILABLE_OR_INVALID")
        self.assertEqual(opener.open.call_count,3)
        self.assertEqual(delays,[7,10])

    def test_nontransient_and_long_retry_after_stop(self):
        for code,header in ((404,"1"),(429,"120"),(429,"invalid")):
            with self.subTest(code=code,header=header):
                opener=Mock()
                opener.open.side_effect=HTTPError("https://example.test",code,"error",{"Retry-After":header},io.BytesIO())
                delays=[]
                result=fetch_metadata(opener,"https://example.test","g:a:1",sleep=delays.append)
                self.assertEqual(result["http_status"],code)
                self.assertEqual(opener.open.call_count,1)
                self.assertEqual(delays,[])

    def test_retry_after_http_date(self):
        now=datetime(2026,12,2,19,0,0,tzinfo=timezone.utc)
        self.assertEqual(retry_delay("Wed, 02 Dec 2026 19:00:20 GMT",1,now),20)
        self.assertIsNone(retry_delay("Wed, 02 Dec 2026 19:01:00 GMT",1,now))

    def test_retry_then_valid_response(self):
        url="https://example.test"
        response=Mock()
        response.status=200
        response.geturl.return_value=url
        response.read.return_value=b'<project xmlns="http://maven.apache.org/POM/4.0.0"><groupId>g</groupId><artifactId>a</artifactId><version>1</version></project>'
        response.__enter__=Mock(return_value=response)
        response.__exit__=Mock(return_value=False)
        opener=Mock()
        opener.open.side_effect=[HTTPError(url,503,"busy",{},io.BytesIO()),response]
        delays=[]
        result=fetch_metadata(opener,url,"g:a:1",sleep=delays.append)
        self.assertEqual(result["status"],"OBSERVED_NOT_APPROVED")
        self.assertEqual(delays,[5])
        self.assertEqual([x["http_status"] for x in result["attempts"]],[503,200])
