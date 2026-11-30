import copy
import json
import unittest
from pathlib import Path
from verify_architecture import validate, verify_tree

class ArchitectureAuditTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.sources = json.loads((root / "references/sources.json").read_text())
        self.audit = json.loads((root / "references/architecture.json").read_text())

    def test_coverage(self):
        self.assertEqual(len(validate(self.sources, self.audit)), 15)

    def test_missing_snapshot(self):
        self.audit["records"].pop()
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_duplicate_snapshot(self):
        self.audit["records"].append(copy.deepcopy(self.audit["records"][0]))
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_truncated_tree(self):
        self.audit["records"][0]["tree_truncated"] = True
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_invalid_counts(self):
        self.audit["records"][0]["files"] = -1
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_private_visibility(self):
        self.audit["records"][-1]["visibility"] = "public"
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_unpinned_evidence(self):
        self.audit["evidence"][0]["sha"] = "0" * 40
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_remote_mismatch(self):
        with self.assertRaises(ValueError):
            verify_tree(self.audit["records"][0], {"truncated": False, "tree": []}, [])

    def test_remote_valid_and_blob_mismatch(self):
        row = {"repository": "a/b", "sha": "a" * 40, "entries": 1, "files": 1, "source_extension_files": 1}
        tree = {"truncated": False, "tree": [{"type": "blob", "path": "Main.kt", "sha": "b" * 40}]}
        e = [{"repository": "a/b", "sha": "a" * 40, "path": "Main.kt", "blob_sha": "b" * 40}]
        verify_tree(row, tree, e)
        e[0]["blob_sha"] = "c" * 40
        with self.assertRaises(ValueError):
            verify_tree(row, tree, e)
