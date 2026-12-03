"""Bounded retry of Maven Central rate limiting, never a verification bypass."""
import re
import subprocess
import sys
import time

COMMAND = (
    "gradle", "-p", "android", "--no-daemon", "--no-build-cache",
    "--no-configuration-cache", "--max-workers=2",
    "--dependency-verification", "strict", "verifyActiveClasspath",
    ":app:assembleLabDebug", ":app:assembleRoadDebug", ":app:lintLabDebug",
    ":app:lintRoadDebug", ":app:testLabDebugUnitTest", ":app:testRoadDebugUnitTest",
)
# Each attempt uses the same cold-start job-local Gradle home. No forced refresh
# of downloads already resolved during a previous failed attempt.
DELAYS = (30, 60)
RATE_LIMIT = re.compile(
    r"^\s*> Could not (?:GET|HEAD) 'https://repo\.maven\.apache\.org/maven2/"
    r"[^'\s]+'\. Received status code 429 from server: Too Many Requests\s*$"
)
REQUEST = re.compile(r"\bCould not (?:GET|HEAD)\b")
BLOCK = re.compile(
    r"dependency verification failed|verification failed|checksum|"
    r"signature verification|untrusted artifact|task .* failed|"
    r"^\s*> Task\s|multiple failures|could not compile",
    re.IGNORECASE,
)


def classify(lines):
    """Only retry an unambiguous pre-task classpath resolution rate limit."""
    classpath_failure = False
    rate_limit = False
    other_request = False
    blocked = False
    for line in lines:
        if "Could not resolve all artifacts for configuration 'classpath'." in line:
            classpath_failure = True
        if RATE_LIMIT.fullmatch(line):
            rate_limit = True
        elif REQUEST.search(line):
            other_request = True
        if BLOCK.search(line):
            blocked = True
    return classpath_failure and rate_limit and not other_request and not blocked


def execute(command):
    # Stream ordinary CI output and retain only finite classifier state.
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace") as process:
        def lines():
            assert process.stdout is not None
            for line in process.stdout:
                print(line, end="", flush=True)
                yield line
        retryable = classify(lines())
        return process.wait(), retryable


def run(executor=execute, sleeper=time.sleep):
    for attempt in range(len(DELAYS) + 1):
        code, retryable = executor(COMMAND)
        if code == 0:
            return 0
        if code < 0 or not retryable or attempt == len(DELAYS):
            return code
        delay = DELAYS[attempt]
        print(f"Maven Central classpath HTTP 429; strict retry in {delay}s", flush=True)
        sleeper(delay)
    raise AssertionError("unreachable")


if __name__ == "__main__":
    result = run()
    sys.exit(result if result >= 0 else 128 - result)
