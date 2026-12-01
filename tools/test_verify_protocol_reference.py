import copy
import json
import unittest
from verify_protocol_reference import ROOT, validate, verify_tree

class ProtocolReferenceTests(unittest.TestCase):
    def setUp(self):
        self.sources = json.loads((ROOT / "references/sources.json").read_text())
        self.catalog = json.loads((ROOT / "references/protocol-05-01.json").read_text())

    def test_valid(self):
        validate(self.sources, self.catalog)

    def test_physical_claim_rejected(self):
        self.catalog["device_verified"] = True
        with self.assertRaises(ValueError):
            validate(self.sources, self.catalog)

    def test_unknown_evidence_rejected(self):
        self.catalog["messages"][0]["evidence"].append("E99")
        with self.assertRaises(ValueError):
            validate(self.sources, self.catalog)

    def test_unpinned_source_rejected(self):
        self.catalog["evidence"][0]["commit"] = "0"*40
        with self.assertRaises(ValueError):
            validate(self.sources, self.catalog)

    def test_duplicate_service_rejected(self):
        self.catalog["messages"].append(copy.deepcopy(self.catalog["messages"][0]))
        with self.assertRaises(ValueError):
            validate(self.sources, self.catalog)

    def test_partial_fields_rejected(self):
        self.catalog["messages"][3]["fields"] = [{"number":1,"name":"invented","type":"int32","required":True}]
        with self.assertRaises(ValueError):
            validate(self.sources, self.catalog)

    def test_video_schema_disagreement_rejected(self):
        self.catalog["messages"][2]["fields"][0]["name"] = "unexpected"
        with self.assertRaises(ValueError):
            validate(self.sources, self.catalog)

    def test_tree_mismatch_rejected(self):
        e = self.catalog["evidence"][0]
        tree = {"truncated":False,"tree":[{"type":"blob","path":e["path"],"sha":"0"*40}]}
        with self.assertRaises(ValueError):
            verify_tree(tree,[e])
        tree["tree"][0]["sha"] = e["blob"]
        verify_tree(tree,[e])
        tree["truncated"] = True
        with self.assertRaises(ValueError):
            verify_tree(tree,[e])

    def test_swapped_service_name_rejected(self):
        self.catalog["messages"][0]["name"]="wrong"
        with self.assertRaises(ValueError):
            validate(self.sources,self.catalog)

    def test_invented_version_field_rejected(self):
        self.catalog["messages"][0]["fields"][0]["name"]="invented"
        with self.assertRaises(ValueError):
            validate(self.sources,self.catalog)

    def test_partial_promotion_rejected(self):
        self.catalog["messages"][3]["status"]="SOURCE"
        self.catalog["messages"][3]["fields"]=copy.deepcopy(self.catalog["messages"][2]["fields"])
        with self.assertRaises(ValueError):
            validate(self.sources,self.catalog)

    def test_wrong_evidence_link_rejected(self):
        self.catalog["messages"][0]["evidence"]=["E14"]
        with self.assertRaises(ValueError):
            validate(self.sources,self.catalog)

    def test_missing_evidence_record_rejected(self):
        self.catalog["evidence"]=[e for e in self.catalog["evidence"] if e["id"]!="E15"]
        with self.assertRaises(ValueError):
            validate(self.sources,self.catalog)

    def test_boolean_channel_rejected(self):
        self.catalog["channels"][0]["id"]=True
        with self.assertRaises(ValueError):
            validate(self.sources,self.catalog)
