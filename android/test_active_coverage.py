import hashlib
import tempfile
import unittest
from pathlib import Path
from verify_active_coverage import compare_cache

class ActiveCoverageTests(unittest.TestCase):
    def test_cache_match_and_missing_independent_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=("g","a","1","a-1.jar")
            b=("g","b","1","b-1.pom")
            data=b"test"
            digest=hashlib.sha256(data).hexdigest()
            p=root/"g/a/1/hash/a-1.jar"
            p.parent.mkdir(parents=True)
            p.write_bytes(data)
            calls=[]
            def fetch(key,sha):
                calls.append(key)
                return {"coordinate":list(key),"sha256":sha}
            result=compare_cache({a:digest,b:digest},root,fetch)
            self.assertEqual(len(result),2)
            self.assertEqual(calls,[b])
            p.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                compare_cache({a:digest},root,fetch)
