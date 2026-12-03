import unittest
from retry_resolution import retryable

def edge(message="Could not GET 'https://repo.maven.apache.org/maven2/a.pom'. Received status code 429 from server: Too Many Requests",
         kind="org.gradle.internal.resource.transport.http.HttpErrorStatusCodeException"):
    return {"causes":[{"type":kind,"message":message}]}

class RetryResolutionTests(unittest.TestCase):
    def test_all_edges_rate_limited(self):
        self.assertTrue(retryable({"status":"INCOMPLETE","unresolved":[edge(),edge()]}))
    def test_mixed_causes_rejected(self):
        self.assertFalse(retryable({"status":"INCOMPLETE","unresolved":[edge(),edge("No matching variant","VariantException")]}))
    def test_other_hosts_statuses_rejected(self):
        for msg in ("https://evil.test Received status code 429 from server",
                    "https://repo.maven.apache.org/maven2/a Received status code 404 from server",
                    "Checksum mismatch https://repo.maven.apache.org/maven2/a"):
            with self.subTest(msg=msg):
                self.assertFalse(retryable({"status":"INCOMPLETE","unresolved":[edge(msg)]}))
    def test_missing_or_malformed_evidence(self):
        for report in (None,{},{"status":"INCOMPLETE","unresolved":[]},
                       {"status":"INCOMPLETE","unresolved":[{"causes":[]}]},
                       {"status":"RESOLVED_METADATA_ONLY","unresolved":[edge()]}):
            self.assertFalse(retryable(report))
