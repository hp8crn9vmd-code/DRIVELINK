import unittest
from compare_coverage import validate, roots_for

class CoverageTests(unittest.TestCase):
    def fixture(self):
        coord="g:a:1"
        key=("g","a","1","a-1.jar")
        spec={"status":"UNAPPROVED_PASSIVE_COVERAGE","scopes":{"single":[coord]}}
        obs={"status":"OBSERVED_NOT_APPROVED","failures":[],"scopes":{"single":{"components":[coord],
             "artifacts":[{"coordinate":coord,"name":key[3],"sha256":"a"*64}]}}}
        return spec,obs,{key:"a"*64},key
    def test_known_and_new(self):
        spec,obs,pins,key=self.fixture()
        self.assertEqual(validate(spec,obs,pins,pins),list(pins.items()))
        self.assertEqual(validate(spec,obs,pins,{}),list(pins.items()))
    def test_changed_known_rejected(self):
        spec,obs,pins,key=self.fixture()
        with self.assertRaises(ValueError):
            validate(spec,obs,pins,{key:"b"*64})
    def test_missing_scope_or_root_rejected(self):
        spec,obs,pins,key=self.fixture()
        spec["scopes"]["extra"]=["g:b:1"]
        with self.assertRaises(ValueError):
            validate(spec,obs,pins,{})
        del spec["scopes"]["extra"]
        spec["scopes"]["single"]=["g:a:2"]
        with self.assertRaises(ValueError):
            validate(spec,obs,pins,{})
    def test_classifier_coordinate(self):
        self.assertEqual(roots_for("g:a:1:linux@jar"),("g","a","1"))

    def test_lint_must_select_aligned_fixed_http_versions(self):
        roots=["org.apache.httpcomponents:httpclient:4.5.14","org.apache.httpcomponents:httpmime:4.5.14"]
        pins={}
        rows=[]
        for root in roots:
            g,a,v=root.split(":")
            name=f"{a}-{v}.jar"
            pins[(g,a,v,name)]="a"*64
            rows.append({"coordinate":root,"name":name,"sha256":"a"*64})
        spec={"status":"UNAPPROVED_PASSIVE_COVERAGE","scopes":{"lintTools":roots}}
        obs={"status":"OBSERVED_NOT_APPROVED","failures":[],"scopes":{"lintTools":{"components":roots[:],"artifacts":rows}}}
        self.assertEqual(len(validate(spec,obs,pins,{})),2)
        obs["scopes"]["lintTools"]["components"].append("org.apache.httpcomponents:httpclient:4.5.6")
        pins[("org.apache.httpcomponents","httpclient","4.5.6","httpclient-4.5.6.jar")]="b"*64
        with self.assertRaises(ValueError):
            validate(spec,obs,pins,{})
