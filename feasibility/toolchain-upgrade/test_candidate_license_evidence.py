import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from candidate_license_evidence import verify_comparison, jar_notices

class CandidateLicenseEvidenceTests(unittest.TestCase):
    def test_comparison_must_cover_every_pin(self):
        key=("g","a","1","a-1.jar")
        good={"status":"NOT_APPROVED","comparison":"MATCHED_INDEPENDENT_DOWNLOADS","total":1,"matched":1,
              "evidence":[{"coordinate":list(key),"sha256":"a"}]}
        verify_comparison({key:"a"},good)
        for change in ({"matched":0},{"evidence":[]},{"evidence":[{"coordinate":list(key),"sha256":"b"}]}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                verify_comparison({key:"a"},{**good,**change})
    def test_notice_names_only_after_hash_match(self):
        key=("g","a","1","a-1.jar")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"g/a/1/cache/a-1.jar"
            p.parent.mkdir(parents=True)
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("META-INF/LICENSE.txt","example")
                z.writestr("META-INF/NOTICE","example")
                z.writestr("Example.class",b"not executed")
            sha=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(jar_notices(Path(d),key,sha)["names"],["META-INF/LICENSE.txt","META-INF/NOTICE"])
            self.assertEqual(jar_notices(Path(d),key,"0"*64)["status"],"VERIFIED_JAR_NOT_IN_CACHE")
