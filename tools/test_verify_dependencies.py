import copy
import json
import unittest
from pathlib import Path
from verify_dependencies import validate, verify_tree

class DependencyAuditTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.sources = json.loads((root / "references/sources.json").read_text())
        self.audit = json.loads((root / "references/dependencies.json").read_text())
    def test_coverage(self):
        self.assertEqual(len(validate(self.sources, self.audit)), 15)
    def test_missing_snapshot(self):
        self.audit["records"].pop()
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_duplicate_snapshot(self):
        self.audit["records"].append(copy.deepcopy(self.audit["records"][0]))
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_truncated_tree(self):
        self.audit["records"][0]["tree_truncated"] = True
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_invalid_path(self):
        self.audit["records"][0]["descriptor_paths"].append("../bad")
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_unpinned_evidence(self):
        self.audit["evidence"][0]["path"] = "unknown"
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_import_not_approved(self):
        self.audit["decisions"][0]["approved"] = True
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_wrong_visibility(self):
        self.audit["records"][-1]["visibility"] = "public"
        with self.assertRaises(ValueError): validate(self.sources, self.audit)
    def test_remote_fixture(self):
        r = {"repository": "a/b", "sha": "a"*40, "descriptor_paths": ["build.gradle.kts"], "binary_paths": ["assets/scrcpy-server-v4.1"]}
        tree = {"truncated": False, "tree": [{"type":"blob","path":"build.gradle.kts","sha":"b"*40},{"type":"blob","path":"assets/scrcpy-server-v4.1","sha":"c"*40}]}
        ev = [{"repository":"a/b","sha":"a"*40,"path":"build.gradle.kts","blob_sha":"b"*40}]
        verify_tree(r, tree, ev)
        ev[0]["blob_sha"] = "d"*40
        with self.assertRaises(ValueError): verify_tree(r, tree, ev)
    def test_remote_missing_binary(self):
        r = {"repository":"a/b","sha":"a"*40,"descriptor_paths":[],"binary_paths":["x.apk"]}
        with self.assertRaises(ValueError): verify_tree(r, {"truncated":False,"tree":[]}, [])
