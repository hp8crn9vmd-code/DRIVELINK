import hashlib
import io
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch
from dependency_review import SCOPES
from runtime_notice_inventory import inspect_notices, pinned_jar, review


def archive(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as jar:
        for name, data in entries:
            jar.writestr(name, data)
    return buf.getvalue()


class RuntimeNoticeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cache = Path(directory.name)
        self.key = ("g", "n", "1")
        self.data = archive([("META-INF/LICENSE.txt", b"notice"),
                             ("x/License.class", b"not notice")])
        self.path = self.cache / "g/n/1/hash/n-1.jar"
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(self.data)
        self.pins = {(*self.key, "n-1.jar"): hashlib.sha256(self.data).hexdigest()}

    def test_pinned_notice_hash(self):
        data, digest = pinned_jar(self.key, self.pins, self.cache)
        self.assertEqual(digest, self.pins[(*self.key, "n-1.jar")])
        result = inspect_notices(data)
        self.assertEqual(result["notice_candidates"], [{"path": "META-INF/LICENSE.txt",
            "bytes": 6, "sha256": hashlib.sha256(b"notice").hexdigest()}])

    def test_missing_pin(self):
        with self.assertRaisesRegex(ValueError, "not pinned"):
            pinned_jar(self.key, {}, self.cache)

    def test_changed_jar(self):
        self.path.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            pinned_jar(self.key, self.pins, self.cache)

    def test_no_notice_is_explicit(self):
        self.assertEqual(inspect_notices(archive([("A.class", b"code")]))["notice_status"],
                         "NO_FILENAME_MATCHES")

    def test_duplicate_entry(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            data = archive([("LICENSE", b"one"), ("LICENSE", b"two")])
        with self.assertRaisesRegex(ValueError, "invalid JAR"):
            inspect_notices(data)

    def test_unsafe_notice(self):
        with self.assertRaisesRegex(ValueError, "unsafe notice"):
            inspect_notices(archive([("../LICENSE", b"one")]))

    def test_notice_budget(self):
        with patch("runtime_notice_inventory.MAX_NOTICE", 1):
            with self.assertRaisesRegex(ValueError, "budget"):
                inspect_notices(self.data)

    def test_resolved_review_does_not_promote_missing_pom(self):
        graph = {scope: {"components": ["g:n:1"], "direct": ["g:n:1"]} for scope in SCOPES}
        report = review(graph, self.pins, self.cache)
        self.assertEqual(report["resolved_components"], 1)
        self.assertEqual(report["records"][0]["usage"], "APP_RUNTIME_CANDIDATE")
        self.assertEqual(report["records"][0]["pom_license"]["status"], "NO_PINNED_POM")
        self.assertFalse(report["release_approved"])
        self.assertFalse(report["notice_completeness_verified"])


if __name__ == "__main__":
    unittest.main()
