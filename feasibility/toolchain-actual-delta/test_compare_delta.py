import json
import unittest
from pathlib import Path
from compare_delta import normalize, validate_requests

class DeltaTests(unittest.TestCase):
    def test_normalize_strict_version(self):
        self.assertEqual(normalize("g:a:{strictly 2.4.0}"),("g","a","2.4.0"))
        with self.assertRaises(ValueError):
            normalize("g:a:{strictly 2.4.0 or 3.0.0}")
    def test_exact_actual_requests(self):
        spec=json.loads(Path(__file__).with_name("coverage.json").read_text())
        values=[v[0] for v in spec["scopes"].values()]
        requests={v:["app:example"] for v in values}
        strict="org.jetbrains.kotlin:kotlin-build-tools-impl:2.4.0"
        requests[strict.replace(":2.4.0",":{strictly 2.4.0}")]=requests.pop(strict)
        gaps={"status":"REVIEW_REQUIRED_NOT_APPROVED","configuration_count":61,
              "blocked_configurations":[str(i) for i in range(16)],"errors":[],
              "requested_or_unreviewed":requests}
        validate_requests(spec,gaps)
        del requests[next(iter(requests))]
        with self.assertRaises(ValueError):
            validate_requests(spec,gaps)
