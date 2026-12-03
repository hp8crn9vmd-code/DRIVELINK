import hashlib
import tempfile
import unittest
from pathlib import Path
from materialize_coverage import materialize

class MaterializeTests(unittest.TestCase):
    def test_only_exact_reviewed_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            cache=root/"cache"
            src=cache/"g/a/1/hash/a-1.jar"
            src.parent.mkdir(parents=True)
            src.write_bytes(b"sample")
            pins={("g","a","1","a-1.jar"):hashlib.sha256(b"sample").hexdigest()}
            report={"status":"NOT_APPROVED","advisory_status":"NO_MATCHES_REPORTED","flagged":{},
                    "total":1,"known_matches":1,"new_matches":0}
            m=materialize(pins,cache,root/"out",report)
            self.assertEqual(m["bytes"],6)
            self.assertEqual((root/"out/g/a/1/a-1.jar").read_bytes(),b"sample")
            with self.assertRaises(ValueError):
                materialize(pins,cache,root/"blocked",{**report,"flagged":{"g:a:1":["GHSA-example"]}})
            src.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                materialize(pins,cache,root/"changed",report)
