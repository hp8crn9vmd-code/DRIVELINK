import copy
import json
import unittest
from pathlib import Path
from verify_settings_audit import validate, verify_tree

class SettingsAuditTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.sources = json.loads((root / "references/sources.json").read_text())
        self.audit = json.loads((root / "references/settings-audit.json").read_text())
    def test_coverage(self):
        self.assertEqual(len(validate(self.sources, self.audit)), 15)
    def test_missing_reference(self):
        self.audit["records"].pop()
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_duplicate_reference(self):
        self.audit["records"].append(copy.deepcopy(self.audit["records"][0]))
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_wrong_visibility(self):
        self.audit["records"][-1]["visibility"] = "public"
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_unpinned_evidence(self):
        self.audit["evidence"][0]["sha"] = "0"*40
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_missing_review_evidence(self):
        self.audit["evidence"].pop(0)
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_false_runtime_success(self):
        self.audit["cases"][0]["status"] = "passed"
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_duplicate_case(self):
        self.audit["cases"].append(copy.deepcopy(self.audit["cases"][0]))
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_remote_blob(self):
        tree = {"truncated":False,"tree":[{"type":"blob","path":"X.kt","sha":"a"*40}]}
        evidence = [{"path":"X.kt","blob_sha":"a"*40}]
        verify_tree(tree, evidence)
        evidence[0]["blob_sha"] = "b"*40
        with self.assertRaises(ValueError): verify_tree(tree, evidence)
    def test_truncated_tree(self):
        with self.assertRaises(ValueError): verify_tree({"truncated":True,"tree":[]}, [])
