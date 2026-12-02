import unittest
from dependency_review import SCOPES, validate, response_ids, pom_licenses
from pathlib import Path
import tempfile
import hashlib

class DependencyReviewTests(unittest.TestCase):
    def graph(self):
        return {s:{"components":["g:n:1"],"direct":["g:n:1"]} for s in SCOPES}
    def test_scope_and_direct_membership(self):
        self.assertEqual(len(validate(self.graph(),{("g","n","1")})[("g","n","1")]),4)
    def test_unpinned_or_missing_scope_rejected(self):
        with self.assertRaises(ValueError):
            validate(self.graph(),set())
        g=self.graph()
        del g[SCOPES[0]]
        with self.assertRaises(ValueError):
            validate(g,{("g","n","1")})
    def test_response_not_silently_partial(self):
        self.assertEqual(response_ids({"results":[{},{"vulns":[{"id":"GHSA-example"}]}]},2),[[],["GHSA-example"]])
        for response in ({"results":[]},{"results":[{"next_page_token":"next"}]},{"results":[{"error":"failed"}]}):
            with self.assertRaises(ValueError):
                response_ids(response,1)
    def test_license_evidence_requires_pinned_bytes(self):
        key=("g","n","1")
        data=b"<project><licenses><license><name>Example</name></license></licenses></project>"
        with tempfile.TemporaryDirectory() as d:
            cache=Path(d)
            p=cache/"g/n/1/hash/n-1.pom"
            p.parent.mkdir(parents=True)
            p.write_bytes(data)
            self.assertEqual(pom_licenses(key,{(*key,"n-1.pom"):hashlib.sha256(data).hexdigest()},cache)["status"],"DECLARED_REVIEW_REQUIRED")
            self.assertEqual(pom_licenses(key,{(*key,"n-1.pom"):"0"*64},cache)["status"],"VERIFIED_POM_NOT_IN_CACHE")
