import hashlib
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch
from apk_entry_inventory import inspect


class ApkInventoryTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.apk = Path(d.name) / "fixture.apk"

    def make(self, extra=(), required=True):
        with zipfile.ZipFile(self.apk, "w") as archive:
            for name, data in ([("AndroidManifest.xml", b"fixture"), ("classes.dex", b"code")]
                               if required else []) + list(extra):
                archive.writestr(name, data)

    def test_hashes_and_notice_candidates(self):
        self.make([("META-INF/LICENSE.txt", b"notice")])
        r = inspect(self.apk, "lab")
        self.assertEqual(r["apk_sha256"], hashlib.sha256(self.apk.read_bytes()).hexdigest())
        self.assertEqual(r["entry_count"], 3)
        self.assertEqual(r["notice_candidate_paths"], ["META-INF/LICENSE.txt"])
        self.assertEqual(r["entries"][-1]["sha256"], hashlib.sha256(b"code").hexdigest())
        self.assertFalse(r["release_approved"])
        self.assertFalse(r["dependency_attribution_verified"])

    def test_missing_required(self):
        self.make([("unrelated", b"x")], False)
        with self.assertRaisesRegex(ValueError, "missing required"):
            inspect(self.apk, "road")

    def test_duplicate_entries(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.make([("classes.dex", b"duplicate")])
        with self.assertRaisesRegex(ValueError, "invalid APK"):
            inspect(self.apk, "lab")

    def test_unsafe_names(self):
        for name in ("../outside", "/absolute", "assets/../outside", "assets\\file"):
            with self.subTest(name=name):
                self.make([(name, b"x")])
                with self.assertRaisesRegex(ValueError, "unsafe APK"):
                    inspect(self.apk, "lab")

    def test_entry_budget(self):
        self.make()
        with patch("apk_entry_inventory.MAX_ENTRY", 1):
            with self.assertRaisesRegex(ValueError, "entry budget"):
                inspect(self.apk, "lab")

    def test_total_budget(self):
        self.make()
        with patch("apk_entry_inventory.MAX_TOTAL", 1):
            with self.assertRaisesRegex(ValueError, "uncompressed APK budget"):
                inspect(self.apk, "lab")

    def test_unknown_flavor(self):
        self.make()
        with self.assertRaisesRegex(ValueError, "unknown debug flavor"):
            inspect(self.apk, "release")


if __name__ == "__main__":
    unittest.main()
