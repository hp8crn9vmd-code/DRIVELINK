import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from verify_history_security import scan


class HistorySecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args],
                              check=True, capture_output=True).stdout

    def commit(self, data, message="fixture"):
        (self.root / "sample.txt").write_bytes(data)
        self.git("add", "sample.txt")
        self.git("commit", "-qm", message)

    def test_clean_history(self):
        self.commit(b"first")
        self.commit(b"second")
        result = scan(self.root)
        self.assertEqual(result["blob_objects_scanned"], 2)
        self.assertEqual(result["commit_objects_scanned"], 2)
        self.assertEqual(result["finding_count"], 0)
        self.assertFalse(result["all_refs_scanned"])

    def test_deleted_credential_still_found(self):
        secret = "gh" + "p_" + "A"*36
        self.commit(secret.encode())
        self.commit(b"removed")
        r = scan(self.root)
        self.assertEqual(r["finding_count"], 1)
        self.assertEqual(r["findings"][0]["rule"], "github-token")
        self.assertNotIn(secret, str(r))

    def test_commit_message_redacted(self):
        secret = "AI" + "za" + "a"*35
        self.commit(b"clean", secret)
        r = scan(self.root)
        self.assertEqual(r["finding_count"], 1)
        self.assertNotIn(secret, str(r))

    def test_binary_not_silently_skipped(self):
        self.commit(b"\x00binary")
        r = scan(self.root)
        self.assertEqual(r["unscanned_objects"], 1)
        self.assertEqual(r["finding_count"], 1)

    def test_budget_not_silently_skipped(self):
        self.commit(b"sample")
        with patch("verify_history_security.MAX_BYTES", 1):
            r = scan(self.root)
        self.assertEqual(r["unscanned_objects"], 2)
        self.assertEqual(r["finding_count"], 2)

    def test_shallow_marker_refused(self):
        self.commit(b"sample")
        head = self.git("rev-parse", "HEAD")
        (self.root / ".git" / "shallow").write_bytes(head)
        with self.assertRaisesRegex(ValueError, "shallow"):
            scan(self.root)


if __name__ == "__main__":
    unittest.main()
