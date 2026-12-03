import csv
import io
import unittest
from verify_requirements import EXEC, TRACE, PLAN, ROOT, validate, verify, safe_source


class RequirementsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = [(ROOT / path).read_text(encoding="utf-8") for path in (EXEC, TRACE, PLAN)]

    def check(self, inputs):
        return validate(*inputs, source_exists=lambda p: safe_source(p, ROOT))

    def change(self, file, task, field, value):
        inputs = list(self.inputs)
        records = list(csv.reader(io.StringIO(inputs[file])))
        col = records[0].index(field)
        for row in records[1:]:
            if row[0] == task:
                row[col] = value
        out = io.StringIO()
        csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows(records)
        inputs[file] = out.getvalue()
        return inputs

    def test_repository(self):
        result = verify()
        self.assertEqual(result["tasks"], 160)
        self.assertEqual(result["formal_counts"]["APPROVED"], 8)
        self.assertFalse(result["implementation_or_field_acceptance_inferred"])

    def test_missing_id(self):
        inputs = list(self.inputs)
        inputs[0] = "\n".join(l for l in inputs[0].splitlines() if not l.startswith('"01.01",'))
        with self.assertRaisesRegex(ValueError, "task IDs"):
            self.check(inputs)

    def test_duplicate_id(self):
        with self.assertRaisesRegex(ValueError, "task IDs"):
            self.check(self.change(0, "01.02", "task_id", "01.01"))

    def test_wrong_header(self):
        inputs = list(self.inputs)
        inputs[0] = inputs[0].replace('"task_id"', '"wrong"', 1)
        with self.assertRaisesRegex(ValueError, "header"):
            self.check(inputs)

    def test_cross_matrix_title(self):
        with self.assertRaisesRegex(ValueError, "matrix mismatch title"):
            self.check(self.change(1, "19.08", "title_or_pr_label", "incorrect"))

    def test_cross_matrix_status(self):
        with self.assertRaisesRegex(ValueError, "matrix mismatch scope_status"):
            self.check(self.change(1, "19.08", "scope_status", "PROVISIONAL_LAB"))

    def test_cross_matrix_approval(self):
        with self.assertRaisesRegex(ValueError, "matrix mismatch formal_acceptance"):
            self.check(self.change(1, "19.08", "formal_acceptance", "APPROVED"))

    def test_consistent_but_unauthorized_approval(self):
        inputs = self.change(0, "19.08", "formal_acceptance", "APPROVED")
        inputs[1] = self.change(1, "19.08", "formal_acceptance", "APPROVED")[1]
        with self.assertRaisesRegex(ValueError, "unauthorized approval"):
            self.check(inputs)

    def test_missing_source(self):
        with self.assertRaisesRegex(ValueError, "missing recovery source"):
            self.check(self.change(1, "19.08", "source_file", "not-present.md"))

    def test_unsafe_source(self):
        self.assertFalse(safe_source("../MASTER_PLAN.md", ROOT))
        self.assertFalse(safe_source("/MASTER_PLAN.md", ROOT))

    def test_plan_missing_link(self):
        inputs = list(self.inputs)
        lines = inputs[2].splitlines()
        for i, line in enumerate(lines):
            if line.startswith("| 19.08 |"):
                lines[i] = line.replace("؛ [PR #173](https://github.com/hp8crn9vmd-code/DRIVELINK/pull/173)", "")
        inputs[2] = "\n".join(lines)
        with self.assertRaisesRegex(ValueError, "plan status/provenance/PR mismatch"):
            self.check(inputs)

    def test_plan_wrong_text(self):
        inputs = list(self.inputs)
        inputs[2] = inputs[2].replace("| 19.08 | إصلاح الأخطاء وإعادة الاختبارات الشاملة |",
                                      "| 19.08 | incorrect |", 1)
        with self.assertRaisesRegex(ValueError, "plan text mismatch"):
            self.check(inputs)

    def test_reused_pr(self):
        link = "https://github.com/hp8crn9vmd-code/DRIVELINK/pull/172"
        inputs = self.change(0, "19.08", "pr_url", link)
        inputs[1] = self.change(1, "19.08", "pr_url", link)[1]
        with self.assertRaisesRegex(ValueError, "invalid or reused PR"):
            self.check(inputs)

    def test_wrong_pr_repository(self):
        link = "https://github.com/other/repository/pull/173"
        inputs = self.change(0, "19.08", "pr_url", link)
        inputs[1] = self.change(1, "19.08", "pr_url", link)[1]
        with self.assertRaisesRegex(ValueError, "invalid or reused PR"):
            self.check(inputs)


if __name__ == "__main__":
    unittest.main()
