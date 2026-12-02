import hashlib
import unittest
from unittest.mock import MagicMock
from review_poms import fetch_pom

class ReviewPomsTests(unittest.TestCase):
    def test_exact_bytes_required(self):
        data=b"<project/>"
        url="https://repo.maven.apache.org/maven2/g/a/1/a-1.pom"
        row={"source":url,"sha256":hashlib.sha256(data).hexdigest()}
        opener=MagicMock()
        response=opener.open.return_value.__enter__.return_value
        response.status=200
        response.geturl.return_value=url
        response.read.return_value=data
        self.assertEqual(fetch_pom(row,opener),data)
        response.read.return_value=b"changed"
        with self.assertRaises(ValueError):
            fetch_pom(row,opener)
    def test_unapproved_source_rejected(self):
        opener=MagicMock()
        with self.assertRaises(ValueError):
            fetch_pom({"source":"https://example.com/a.pom","sha256":"0"*64},opener)
        opener.open.assert_not_called()
