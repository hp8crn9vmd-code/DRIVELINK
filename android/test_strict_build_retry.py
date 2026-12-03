import unittest
from unittest.mock import Mock
from strict_build_retry import COMMAND, DELAYS, classify, run

RATE = "   > Could not GET 'https://repo.maven.apache.org/maven2/a/b/1/b-1.module'. Received status code 429 from server: Too Many Requests"
ROOT = " > Could not resolve all artifacts for configuration 'classpath'."


class StrictBuildRetryTest(unittest.TestCase):
    def test_exact_rate_limit_only(self):
        self.assertTrue(classify([ROOT, RATE]))
        self.assertFalse(classify([RATE]))
        self.assertFalse(classify([ROOT, RATE.replace("repo.maven.apache.org", "example.org")]))
        self.assertFalse(classify([ROOT, RATE.replace("429", "503")]))

    def test_security_or_test_failure_never_retried(self):
        for line in ("Dependency verification failed", "checksum mismatch",
                     "> Task :app:testLabDebugUnitTest FAILED", "Task :app:lint failed"):
            self.assertFalse(classify([ROOT, RATE, line]))

    def test_other_download_failure_never_retried(self):
        self.assertFalse(classify([ROOT, RATE, RATE.replace("429", "404")]))

    def test_success_and_nonretryable_stop(self):
        for code in (0, 1, -15):
            executor = Mock(return_value=(code, code < 0))
            sleep = Mock()
            self.assertEqual(code, run(executor, sleep))
            executor.assert_called_once_with(COMMAND)
            sleep.assert_not_called()

    def test_retry_preserves_exact_strict_command(self):
        executor = Mock(side_effect=[(1, True), (0, False)])
        sleep = Mock()
        self.assertEqual(0, run(executor, sleep))
        self.assertEqual([call.args[0] for call in executor.call_args_list], [COMMAND, COMMAND])
        sleep.assert_called_once_with(30)
        self.assertEqual(COMMAND[COMMAND.index("--dependency-verification")+1], "strict")
        self.assertNotIn("--refresh-dependencies", COMMAND)
        self.assertIn("--max-workers=2", COMMAND)
        self.assertIn("--no-build-cache", COMMAND)
        self.assertIn("--no-configuration-cache", COMMAND)
        self.assertNotIn("--offline", COMMAND)
        self.assertNotIn("--write-verification-metadata", COMMAND)

    def test_exhaustion_fails_closed(self):
        executor = Mock(return_value=(1, True))
        sleep = Mock()
        self.assertEqual(1, run(executor, sleep))
        self.assertEqual(3, executor.call_count)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], list(DELAYS))


if __name__ == "__main__":
    unittest.main()
