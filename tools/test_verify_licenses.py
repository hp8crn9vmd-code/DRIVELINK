import copy
import json
import unittest
from pathlib import Path
from verify_licenses import validate

class LicenseAuditTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        self.sources = json.loads((root / "references/sources.json").read_text())
        self.audit = json.loads((root / "references/licenses.json").read_text())

    def test_coverage(self):
        self.assertEqual(validate(self.sources, self.audit), 15)

    def test_missing_record(self):
        self.audit["records"].pop()
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_duplicate(self):
        self.audit["records"].append(copy.deepcopy(self.audit["records"][0]))
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_unknown_cannot_be_permissive(self):
        next(r for r in self.audit["records"] if r["license"] == "NOASSERTION")["decision"] = "conditional-permissive"
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_no_implicit_import_approval(self):
        self.audit["records"][0]["code_import_approved"] = True
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_missing_evidence(self):
        self.audit["records"][0]["license_blob"] = None
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_unapproved_product_license(self):
        self.audit["product_license"] = "proprietary"
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)

    def test_unpinned_release(self):
        self.audit["records"][-1]["sha"] = "0" * 40
        with self.assertRaises(ValueError):
            validate(self.sources, self.audit)
