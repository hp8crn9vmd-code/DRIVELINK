import tempfile
import unittest
from pathlib import Path
from merge_stage import combine,write_xml,read_metadata

class MergeTests(unittest.TestCase):
    def test_exact_union_and_conflict(self):
        a=("g","a","1","a-1.jar")
        b=("g","b","1","b-1.pom")
        pins=combine({a:"a"*64},{a:"a"*64,b:"b"*64})
        self.assertEqual(len(pins),2)
        with self.assertRaises(ValueError):
            combine({a:"a"*64},{a:"b"*64})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"verification-metadata.xml"
            write_xml(pins,path)
            self.assertEqual(read_metadata(path),pins)
    def test_duplicate_file_size_conflict(self):
        with self.assertRaises(ValueError):
            combine({"a":{"bytes":1,"sha256":"a"*64}},{"a":{"bytes":2,"sha256":"a"*64}})
