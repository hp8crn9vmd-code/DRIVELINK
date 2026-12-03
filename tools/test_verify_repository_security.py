import unittest
import subprocess
import tempfile
from pathlib import Path
from verify_repository_security import credential_findings, workflow_findings, WRITER, sensitive_path, scan

PIN = "a" * 40
WORKFLOW = """name: Example
on:
  pull_request:
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@""" + PIN + """
        with:
          persist-credentials: false
"""


class RepositorySecurityTests(unittest.TestCase):
    def test_detect_private_key_header(self):
        self.assertEqual(credential_findings("x\n-----BEGIN " + "PRIVATE KEY-----"),
                         [("private-key-header", 2)])

    def test_detect_token_shapes(self):
        for prefix, tail, name in (
            ("gh" + "p_", "A" * 36, "github-token"),
            ("github_" + "pat_", "a" * 60, "github-token"),
            ("AK" + "IA", "A" * 16, "aws-access-key-id"),
            ("AI" + "za", "a" * 35, "google-api-key"),
            ("xox" + "b-", "a" * 24, "slack-token"),
        ):
            with self.subTest(name=name):
                self.assertEqual(credential_findings(prefix + tail), [(name, 1)])

    def test_hash_and_placeholders_not_credentials(self):
        self.assertEqual(credential_findings("sha256: " + "a"*64 + "\n" +
            "token: github.token\n" + "gh" + "p_example"), [])

    def test_sensitive_filenames(self):
        for name in ("android/release.JKS", "nested/.env.production",
                     "credentials.json", "id_ed25519", "key.properties",
                     "signing.properties", "local.properties", "test.p12", "cert.PEM"):
            with self.subTest(name=name):
                self.assertTrue(sensitive_path(name))
        for name in ("android/gradle.properties", "docs/KEY_MANAGEMENT.md",
                     "android/verification-metadata.xml", ".gitignore"):
            self.assertFalse(sensitive_path(name))

    def test_forced_tracked_sensitive_filename_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                subprocess.run(["git", "-C", str(root), *args], check=True,
                               capture_output=True)
            git("init", "-q")
            workflow = root / ".github/workflows/example.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_text(WORKFLOW, encoding="utf-8")
            (root / ".gitignore").write_text("*.jks\n", encoding="utf-8")
            (root / "release.jks").write_text("synthetic placeholder", encoding="utf-8")
            git("add", ".github", ".gitignore")
            self.assertEqual(scan(root)["finding_count"], 0)
            git("add", "-f", "release.jks")
            findings = scan(root)["findings"]
            self.assertEqual(findings, [{"path": "release.jks", "line": 0,
                                        "rule": "prohibited-sensitive-filename"}])

    def test_read_only_workflow(self):
        self.assertEqual(workflow_findings(".github/workflows/example.yml", WORKFLOW), [])

    def test_inline_permission_value_is_rejected(self):
        self.assertIn("permission-block-shape", workflow_findings("x", WORKFLOW.replace(
            "permissions:\n  contents: read", "permissions: read-all")))

    def test_missing_permissions(self):
        self.assertIn("missing-read-permissions", workflow_findings("x", WORKFLOW.replace(
            "permissions:\n  contents: read\n", "")))

    def test_write_and_override(self):
        self.assertIn("write-permission", workflow_findings("x", WORKFLOW.replace(
            "contents: read", "contents: write")))
        self.assertIn("permission-block-shape", workflow_findings("x", WORKFLOW.replace(
            "    steps:", "    permissions:\n      contents: write\n    steps:")))

    def test_unpinned_action(self):
        self.assertIn("unreviewed-or-unpinned-action", workflow_findings("x", WORKFLOW.replace(PIN, "v4")))

    def test_checkout_credential_retention(self):
        self.assertIn("checkout-credentials-not-disabled", workflow_findings("x", WORKFLOW.replace(
            "persist-credentials: false", "persist-credentials: true")))

    def test_privileged_event(self):
        self.assertIn("privileged-event", workflow_findings("x", WORKFLOW.replace(
            "pull_request:", "pull_request_target:")))

    def test_writer_exception_not_general(self):
        self.assertEqual(workflow_findings(WRITER, WORKFLOW), ["historical-writer-changed"])

    def test_event_interpolation(self):
        self.assertIn("event-expression-needs-review", workflow_findings("x", WORKFLOW +
            "      - run: echo " + "$" + "{{ github.event.issue.title }}\n"))


if __name__ == "__main__":
    unittest.main()
