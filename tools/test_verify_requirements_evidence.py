import csv
import io
import unittest
from verify_requirements_evidence import ROOT, FILES, validate, verify, git_blob


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = [(ROOT / p).read_text(encoding="utf-8") for p in FILES]

    def change(self, file, task, field, value):
        inputs = list(self.inputs)
        rows = list(csv.reader(io.StringIO(inputs[file])))
        col = rows[0].index(field)
        for row in rows[1:]:
            if row[0] == task:
                row[col] = value
        out = io.StringIO()
        csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows(rows)
        inputs[file] = out.getvalue()
        return inputs

    def reject(self, file, task, field, value, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(*self.change(file, task, field, value))

    def test_frozen_repository(self):
        r = verify()
        self.assertEqual((r["tasks"], r["reviewed"], r["no_pr"]), (160, 153, 7))
        self.assertEqual((r["success_run_ids"], r["failed_run_ids"], r["prior_runtime_success_run_ids"]), (399, 5, 16))
        self.assertFalse(r["live_github_or_implementation_verified"])

    def test_missing_evidence(self):
        inputs = list(self.inputs)
        inputs[3] = "\n".join(l for l in inputs[3].splitlines() if not l.startswith('"01.01",'))
        with self.assertRaisesRegex(ValueError, "CI missing"):
            validate(*inputs)

    def test_duplicate_evidence(self):
        self.reject(3, "01.02", "task_id", "01.01", "CI missing")

    def test_bad_head(self):
        self.reject(3, "01.01", "observed_head_sha", "0"*40, "ancestry mismatch")

    def test_diverged(self):
        self.reject(3, "01.01", "behind_by", "1", "ancestry mismatch")

    def test_bad_comparison_target(self):
        self.reject(3, "01.01", "comparison_target_sha", "not-a-sha", "ancestry mismatch")

    def test_reused_run(self):
        self.reject(3, "01.02", "success_run_ids", "46450482064", "invalid/reused run")

    def test_hidden_failure(self):
        self.reject(3, "18.05", "failed_run_ids", "", "historical failure changed")

    def test_missing_prior_runtime(self):
        self.reject(3, "18.05", "prior_runtime_sha", "", "incomplete prior-runtime")

    def test_field_scope_inflation(self):
        self.reject(3, "10.08", "review_scope", "CI_METADATA_AND_ANCESTRY_ONLY", "scope inflation")

    def test_false_approval(self):
        self.reject(0, "20.01", "formal_acceptance", "APPROVED", "unauthorized approval")

    def test_disposition_decision(self):
        self.reject(4, "19.01", "review_decision", "RETAIN_STATIC_APPROVAL_ONLY", "disposition mismatch")

    def test_disposition_criterion(self):
        self.reject(4, "20.02", "acceptance_criterion", "", "disposition mismatch")

    def test_disposition_exception(self):
        self.reject(4, "18.07", "exception", "", "disposition mismatch")

    def test_missing_provenance(self):
        self.reject(1, "20.02", "source_file", "", "missing provenance")

    def test_invented_pr(self):
        self.reject(2, "20.02", "observed_pr_number", "175", "unexpected PR")

    def test_blob_identity(self):
        self.assertEqual(git_blob(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
        self.assertNotEqual(git_blob(b"data"), git_blob(b"data\n"))


if __name__ == "__main__":
    unittest.main()
