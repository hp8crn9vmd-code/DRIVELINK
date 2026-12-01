import io
import json
import tempfile
import unittest
from unittest.mock import patch
from audit_tree_fetch import fetch_public_tree

class SharedTreeFetchTests(unittest.TestCase):
    def setUp(self):
        self.row = {"repository":"a/b","sha":"a"*40,"visibility":"public"}
        self.tree = {"truncated":False,"tree":[]}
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
