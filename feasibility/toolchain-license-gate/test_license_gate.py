import unittest
from license_gate import dispositions,SCOPES

class GateTests(unittest.TestCase):
    def fixture(self):
        def row(i,missing=False):
            return {"coordinate":f"g:a{i}:1","selected":True,"jars":[],
                    "pom_license":{"status":"NO_PINNED_POM" if missing else "DIRECT_DECLARATION",
                                   "declared":[] if missing else [{"name":"Apache-2.0","url":""}]}}
        base={"status":"REVIEW_REQUIRED_NOT_APPROVED","pins":542,"records":[row(i,i<45) for i in range(310)]}
        sup={"status":"SUPPLEMENTAL_EVIDENCE_NOT_APPROVED","resolved_declarations":45,"selected_unresolved":[],
             "records":[row(i) for i in range(45)]}
        actual={"status":"ACTUAL_RUNTIME_GRAPH_NOT_APPROVED","scopes":{s:["g:a0:1"] for s in SCOPES}}
        return base,sup,actual
    def test_complete_evidence_not_release_approval(self):
        base,sup,actual=self.fixture()
        result=dispositions(base,sup,actual)
        self.assertEqual(result["runtime"],["g:a0:1"])
        self.assertFalse(result["release_approved"])
    def test_unexpected_runtime_blocked(self):
        base,sup,actual=self.fixture()
        actual["scopes"]["labDebugRuntimeClasspath"]=["g:unknown:1"]
        with self.assertRaises(ValueError):
            dispositions(base,sup,actual)
    def test_multiple_or_unknown_runtime_license_blocked(self):
        base,sup,actual=self.fixture()
        sup["records"][0]["pom_license"]["declared"].append({"name":"LGPL, version 2.1","url":""})
        with self.assertRaises(ValueError):
            dispositions(base,sup,actual)
        sup["records"][0]["pom_license"]["declared"]=[{"name":"Unreviewed","url":""}]
        with self.assertRaises(ValueError):
            dispositions(base,sup,actual)
