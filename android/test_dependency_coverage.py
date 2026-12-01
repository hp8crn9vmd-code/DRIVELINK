import tempfile
import unittest
from pathlib import Path
from verify_dependency_coverage import read_metadata, missing_entries, check_url

class CoverageTests(unittest.TestCase):
    def test_exact_and_subset(self):
        a={("g","n","v","n-v.jar"):"a",("g","m","v","m-v.jar"):"b"}
        self.assertEqual(missing_entries(a,a),{})
        self.assertEqual(missing_entries(a,{next(iter(a)):"a"}),{list(a)[1]:"b"})
    def test_changed_and_new_rejected(self):
        a={("g","n","v","n-v.jar"):"a"}
        for b in ({next(iter(a)):"b"},{("g","x","v","x-v.jar"):"a"}):
            with self.assertRaises(ValueError):
                missing_entries(a,b)
    def test_destinations(self):
        for url in ("http://dl.google.com/a","https://dl.google.com.evil.test/a","https://x@dl.google.com/a","https://evil.test/a"):
            with self.assertRaises(ValueError):
                check_url(url)
        self.assertEqual(check_url("https://dl.google.com/a"),"https://dl.google.com/a")
    def test_reject_empty_policy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"metadata.xml"
            p.write_text('<verification-metadata xmlns="https://schema.gradle.org/dependency-verification"><configuration><verify-metadata>false</verify-metadata></configuration><components/></verification-metadata>')
            with self.assertRaises(ValueError):
                read_metadata(p)
