import json
import unittest
from pathlib import Path
from verify_phase01 import validate

class Phase01Tests(unittest.TestCase):
    def setUp(self):
        self.audit = json.loads((Path(__file__).resolve().parents[1] / "references/phase-01-diagnostics.json").read_text())
    def test_complete(self):
        self.assertEqual(validate(self.audit)["snapshots"], 15)
    def test_missing_task(self):
        self.audit["tasks"].pop()
        with self.assertRaises(ValueError): validate(self.audit)
    def test_changed_blob(self):
        self.audit["tasks"][0]["report_blob"] = "0"*40
        with self.assertRaises(ValueError): validate(self.audit)
    def test_fake_total(self):
        self.audit["totals"]["planned_cases"] = 0
        with self.assertRaises(ValueError): validate(self.audit)
    def test_premature_feasibility(self):
        self.audit["feasibility_status"] = "passed"
        with self.assertRaises(ValueError): validate(self.audit)
    def test_import_approval(self):
        self.audit["imports_approved"] = True
        with self.assertRaises(ValueError): validate(self.audit)
    def test_closed_risk(self):
        self.audit["risks"][0]["status"] = "closed"
        with self.assertRaises(ValueError): validate(self.audit)
    def test_missing_gate(self):
        self.audit["feasibility_gates"].pop()
        with self.assertRaises(ValueError): validate(self.audit)
    def test_fake_hardware(self):
        self.audit["hardware_tests_executed"] = True
        with self.assertRaises(ValueError): validate(self.audit)
    def test_fake_gate(self):
        self.audit["feasibility_gates"][0]["status"] = "passed"
        with self.assertRaises(ValueError): validate(self.audit)
