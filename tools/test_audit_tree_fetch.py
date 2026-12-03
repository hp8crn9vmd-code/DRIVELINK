import io
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from audit_tree_fetch import fetch_public_tree

class SharedTreeFetchTests(unittest.TestCase):
    def setUp(self):
        self.row = {"repository":"a/b","sha":"a"*40,"visibility":"public"}
        self.tree = {"sha":"b"*40,"truncated":False,"tree":[]}
    def test_same_pin_fetched_once(self):
        with tempfile.TemporaryDirectory() as root, patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":root}), patch("audit_tree_fetch.urlopen", return_value=io.BytesIO(json.dumps(self.tree).encode())) as fetch:
            self.assertEqual(fetch_public_tree(self.row), self.tree)
            self.assertEqual(fetch_public_tree(self.row), self.tree)
            self.assertEqual(fetch.call_count, 1)
    def test_distinct_pins_not_reused(self):
        with tempfile.TemporaryDirectory() as root, patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":root}), patch("audit_tree_fetch.urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(self.tree).encode())) as fetch:
            fetch_public_tree(self.row)
            fetch_public_tree(dict(self.row, sha="b"*40))
            self.assertEqual(fetch.call_count, 2)
    def test_private_rejected(self):
        with patch("audit_tree_fetch.urlopen") as fetch:
            with self.assertRaises(ValueError):
                fetch_public_tree(dict(self.row, visibility="private"))
            fetch.assert_not_called()
    def test_truncated_not_cached(self):
        with tempfile.TemporaryDirectory() as root, patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":root}), patch("audit_tree_fetch.urlopen", side_effect=[io.BytesIO(b'{"truncated":true,"tree":[]}'), io.BytesIO(json.dumps(self.tree).encode())]) as fetch:
            with self.assertRaises(ValueError):
                fetch_public_tree(self.row)
            self.assertEqual(fetch_public_tree(self.row), self.tree)
            self.assertEqual(fetch.call_count, 2)

    def test_duplicate_and_malformed_entries(self):
        valid = {"path": "src/file.py", "mode": "100644", "type": "blob", "sha": "c"*40}
        for entries in ([valid, valid], [dict(valid, path="../outside")],
                        [dict(valid, path="/absolute")], [dict(valid, path="a//b")],
                        [dict(valid, sha="bad")], [dict(valid, mode="160000")],
                        [dict(valid, mode="unknown", type=None)],
                        [None]):
            with self.subTest(entries=entries), patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":""}), patch(
                    "audit_tree_fetch.urlopen", return_value=io.BytesIO(json.dumps(dict(self.tree, tree=entries)).encode())):
                with self.assertRaises(ValueError):
                    fetch_public_tree(self.row)

    def test_byte_and_entry_limits(self):
        valid = {"path": "a", "mode": "100644", "type": "blob", "sha": "c"*40}
        with patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":""}):
            with patch("audit_tree_fetch.MAX_BYTES", 16), patch("audit_tree_fetch.urlopen", return_value=io.BytesIO(b"x"*17)):
                with self.assertRaisesRegex(ValueError, "byte budget"):
                    fetch_public_tree(self.row)
            with patch("audit_tree_fetch.MAX_ENTRIES", 0), patch("audit_tree_fetch.urlopen",
                    return_value=io.BytesIO(json.dumps(dict(self.tree, tree=[valid])).encode())):
                with self.assertRaisesRegex(ValueError, "entry budget"):
                    fetch_public_tree(self.row)

    def test_cache_request_binding(self):
        with tempfile.TemporaryDirectory() as root, patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":root}), patch(
                "audit_tree_fetch.urlopen", return_value=io.BytesIO(json.dumps(self.tree).encode())) as fetch:
            fetch_public_tree(self.row)
            path = next(Path(root).glob("*.json"))
            data = json.loads(path.read_text())
            data["url"] += "-wrong"
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "request mismatch"):
                fetch_public_tree(self.row)
            self.assertEqual(fetch.call_count, 1)

    def test_cache_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as root, patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":root}), patch(
                "audit_tree_fetch.urlopen", return_value=io.BytesIO(json.dumps(self.tree).encode())) as fetch:
            fetch_public_tree(self.row)
            path = next(Path(root).glob("*.json"))
            other = Path(root) / "other"
            path.rename(other)
            path.symlink_to(other)
            with self.assertRaisesRegex(ValueError, "Unsafe tree cache entry"):
                fetch_public_tree(self.row)
            self.assertEqual(fetch.call_count, 1)

    def test_valid_tree_and_gitlink_modes(self):
        entries = [{"path": "src", "mode": "040000", "type": "tree", "sha": "c"*40},
                   {"path": "src/a", "mode": "100755", "type": "blob", "sha": "d"*40},
                   {"path": "link", "mode": "120000", "type": "blob", "sha": "e"*40},
                   {"path": "module", "mode": "160000", "type": "commit", "sha": "f"*40}]
        expected = dict(self.tree, tree=entries)
        with patch.dict("os.environ", {"DRIVELINK_JOB_TREE_CACHE":""}), patch(
                "audit_tree_fetch.urlopen", return_value=io.BytesIO(json.dumps(expected).encode())):
            self.assertEqual(fetch_public_tree(self.row), expected)
