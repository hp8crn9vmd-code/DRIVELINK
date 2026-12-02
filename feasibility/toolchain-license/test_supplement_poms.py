import unittest
from unittest.mock import MagicMock
from supplement_poms import fetch, collect

class SupplementTests(unittest.TestCase):
    def test_publisher_observation_does_not_approve(self):
        url="https://repo.maven.apache.org/maven2/g/a/1/a-1.pom"
        data=b'<project><groupId>g</groupId><artifactId>a</artifactId><version>1</version><licenses><license><name>Example</name></license></licenses></project>'
        opener=MagicMock()
        r=opener.open.return_value.__enter__.return_value
        r.status=200
        r.geturl.return_value=url
        r.read.return_value=data
        result=collect({"coordinate":"g:a:1","selected":True},url,opener)
        self.assertEqual(result["status"],"PUBLISHER_POM_OBSERVED_NOT_PINNED")
        self.assertEqual(result["pom"]["licenses"][0]["name"],"Example")
    def test_redirect_or_wrong_response_rejected(self):
        opener=MagicMock()
        r=opener.open.return_value.__enter__.return_value
        r.status=200
        r.geturl.return_value="https://example.com/pom"
        with self.assertRaises(ValueError):
            fetch("https://repo.maven.apache.org/maven2/g/a/1/a-1.pom",opener)
