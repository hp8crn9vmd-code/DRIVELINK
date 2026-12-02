import unittest
from preflight import inspect,pom_url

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
