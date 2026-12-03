import hashlib
import tempfile
from unittest.mock import MagicMock, patch
import unittest
from pathlib import Path
from verify_dependency_coverage import (read_metadata, missing_entries, check_url,
    verify_missing, BlockedDownloadDestination, RestrictedRedirect, ROOTS)

class CoverageTests(unittest.TestCase):
    def test_exact_and_subset(self):
        a={("g","n","v","n-v.jar"):"a",("g","m","v","m-v.jar"):"b"}
        self.assertEqual(missing_entries(a,a),{})
        self.assertEqual(missing_entries(a,{next(iter(a)):"a"}),{list(a)[1]:"b"})
    def test_changed_and_new_rejected(self):
        a={("g","n","v","n-v.jar"):"a"}
        for b in ({next(iter(a)):"b"},{("g","x","v","x-v.jar"):"a"}):
            with self.assertRaises(ValueError):
                missing_entries(a,b)
    def test_destinations(self):
        for url in ("http://dl.google.com/a","https://dl.google.com.evil.test/a","https://x@dl.google.com/a","https://evil.test/a"):
            with self.assertRaises(ValueError):
                check_url(url)
        self.assertEqual(check_url("https://dl.google.com/a"),"https://dl.google.com/a")
    def test_reject_empty_policy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"metadata.xml"
            p.write_text('<verification-metadata xmlns="https://schema.gradle.org/dependency-verification"><configuration><verify-metadata>false</verify-metadata></configuration><components/></verification-metadata>')
            with self.assertRaises(ValueError):
                read_metadata(p)

    def test_redirect_rejection_uses_only_next_fixed_root(self):
        key = ("g", "a", "1", "a-1.jar")
        data = b"pinned artifact"
        digest = hashlib.sha256(data).hexdigest()
        with self.assertRaises(BlockedDownloadDestination):
            RestrictedRedirect().redirect_request(None, None, 302, "", {}, "https://evil.test/a")
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.geturl.return_value = ROOTS[1] + "g/a/1/a-1.jar"
        response.read.side_effect = [data, b""]
        with patch("verify_dependency_coverage.build_opener") as factory:
            opener = factory.return_value
            opener.open.side_effect = [BlockedDownloadDestination("blocked"), response]
            result = verify_missing(key, digest)
            self.assertEqual(result["sha256"], digest)
            self.assertEqual([c.args[0].full_url for c in opener.open.call_args_list],
                             [root + "g/a/1/a-1.jar" for root in ROOTS[:2]])

    def test_all_blocked_redirects_fail_closed_with_coordinate(self):
        with patch("verify_dependency_coverage.build_opener") as factory:
            opener = factory.return_value
            opener.open.side_effect = BlockedDownloadDestination("blocked")
            with self.assertRaisesRegex(ValueError, "g:a:1:a-1.jar"):
                verify_missing(("g", "a", "1", "a-1.jar"), "0" * 64)
            self.assertEqual(opener.open.call_count, len(ROOTS))

    def test_hash_mismatch_does_not_try_other_roots(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.geturl.return_value = ROOTS[0] + "g/a/1/a-1.jar"
        response.read.side_effect = [b"wrong bytes", b""]
        with patch("verify_dependency_coverage.build_opener") as factory:
            opener = factory.return_value
            opener.open.return_value = response
            with self.assertRaisesRegex(ValueError, "download hash mismatch"):
                verify_missing(("g", "a", "1", "a-1.jar"), "0" * 64)
            self.assertEqual(opener.open.call_count, 1)

    def test_canonical_central_fallback_after_blocked_redirects(self):
        key = ("org.jetbrains.kotlin", "kotlin-compiler-embeddable", "2.4.0",
               "kotlin-compiler-embeddable-2.4.0.jar")
        relative = "org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.0/kotlin-compiler-embeddable-2.4.0.jar"
        data = b"fixed verified bytes"
        digest = hashlib.sha256(data).hexdigest()
        self.assertEqual(ROOTS[-1], "https://repo1.maven.org/maven2/")
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.geturl.return_value = ROOTS[-1] + relative
        response.read.side_effect = [data, b""]
        with patch("verify_dependency_coverage.build_opener") as factory:
            opener = factory.return_value
            opener.open.side_effect = [BlockedDownloadDestination("blocked")] * (len(ROOTS)-1) + [response]
            self.assertEqual(verify_missing(key, digest)["sha256"], digest)
            self.assertEqual([call.args[0].full_url for call in opener.open.call_args_list],
                             [root + relative for root in ROOTS])
        for url in ("https://github.com/any/artifact", "https://repo1.maven.org.evil.test/maven2/a",
                    "http://repo1.maven.org/maven2/a", "https://repo1.maven.org/other/a"):
            with self.assertRaises(BlockedDownloadDestination):
                check_url(url)
