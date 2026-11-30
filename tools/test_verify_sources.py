import copy
import json
import unittest
from pathlib import Path
from verify_sources import validate

class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((Path(__file__).resolve().parents[1] / "references/sources.json").read_text(encoding="utf-8"))

    def test_valid_manifest(self):
        self.assertEqual(len(validate(self.data)), len(self.data["references"]))
        self.assertGreaterEqual(len(validate(self.data)), 8)

    def test_short_sha_rejected(self):
        self.data["references"][0]["sha"] = "123abc"
        with self.assertRaises(ValueError):
            validate(self.data)

    def test_duplicate_rejected(self):
        self.data["references"].append(copy.deepcopy(self.data["references"][0]))
        with self.assertRaises(ValueError):
            validate(self.data)

    def test_invalid_repository_rejected(self):
        self.data["references"][0]["repository"] = "../bad/path"
        with self.assertRaises(ValueError):
            validate(self.data)

    def test_invalid_status_rejected(self):
        self.data["selection_status"] = "done"
        with self.assertRaises(ValueError):
            validate(self.data)

    def test_invalid_visibility_rejected(self):
        self.data["references"][0]["visibility"] = "unknown"
        with self.assertRaises(ValueError):
            validate(self.data)

    def test_unknown_parent_rejected(self):
        self.data['references'][1]['upstream'] = 'unknown/missing'
        with self.assertRaises(ValueError):
            validate(self.data)

    def test_bad_release_digest_rejected(self):
        self.data['release_references'][0]['sha256'] = 'bad'
        with self.assertRaises(ValueError):
            validate(self.data)
