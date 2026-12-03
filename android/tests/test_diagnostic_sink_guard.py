import pathlib
import sys
import tempfile
import unittest

ANDROID = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANDROID))
from diagnostic_sink_guard import FLAVORS, PRIVATE_STORAGE, inspect_source, scan_tree


class DiagnosticSinkGuardTests(unittest.TestCase):
    def test_runtime_sources(self):
        self.assertEqual([], scan_tree(ANDROID / "app" / "src"))

    def test_logging_import_alias_and_calls(self):
        for source in ("import android.util.Log as Other",
                       "System . out.println(secret)",
                       "exception.printStackTrace ()",
                       "println(secret)", "import java.util.logging.Logger"):
            with self.subTest(source=source):
                self.assertTrue(inspect_source("lab/Example.kt", source))

    def test_export_network_and_disk(self):
        for source in ("Intent.ACTION_SEND_MULTIPLE", "ClipboardManager",
                       "HttpURLConnection", "FileOutputStream(file)",
                       "file.writeText(secret)", "getSharedPreferences(name, 0)",
                       "setTextIsSelectable(true)"):
            with self.subTest(source=source):
                self.assertTrue(inspect_source("road/Example.java", source))

    def test_reviewed_storage_is_narrow(self):
        source = "import android.util.AtomicFile\nimport java.security.KeyStore"
        self.assertEqual([], inspect_source(PRIVATE_STORAGE, source))
        self.assertEqual(2, len(inspect_source("lab/other/AndroidLocalHints.kt", source)))
        self.assertTrue(inspect_source(PRIVATE_STORAGE, "println(secret)"))

    def test_safe_typed_events_and_disabled_selection(self):
        self.assertEqual([], inspect_source("lab/Example.kt",
            "journal.record(DiagnosticEvent.USB_EMPTY)\nsetTextIsSelectable(false)"))

    def test_findings_do_not_include_payload(self):
        secret = "private-phone-message-token"
        findings = inspect_source("lab/Example.kt", "\nprintln(\"" + secret + "\")")
        self.assertEqual([("direct logging", 2)], findings)
        self.assertNotIn(secret, str(findings))

    def test_all_flavors_scanned_and_missing_flavor_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for flavor in FLAVORS:
                folder = root / flavor
                folder.mkdir()
                (folder / "Example.kt").write_text("println(secret)", encoding="utf-8")
            self.assertEqual(3, len(scan_tree(root)))
            (root / "road" / "Example.kt").unlink()
            with self.assertRaises(ValueError):
                scan_tree(root)


if __name__ == "__main__":
    unittest.main()
