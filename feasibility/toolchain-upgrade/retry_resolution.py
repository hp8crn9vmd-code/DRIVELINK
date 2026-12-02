"""Retry isolated metadata resolution once, only for the diagnosed Central HTTP 429."""
import json
import subprocess
import sys
import time
from pathlib import Path

def retryable(report):
    if not isinstance(report, dict) or report.get("status") != "INCOMPLETE":
        return False
    edges = report.get("unresolved")
    if not isinstance(edges, list) or not edges:
        return False
    def central_429(edge):
        if not isinstance(edge, dict):
            return False
        causes = edge.get("causes")
        if not isinstance(causes, list) or not causes:
            return False
        cause = causes[-1]
        if not isinstance(cause, dict):
            return False
        msg = cause.get("message", "")
        return (cause.get("type", "").endswith(".HttpErrorStatusCodeException")
                and isinstance(msg, str)
                and "https://repo.maven.apache.org/maven2/" in msg
                and "Received status code 429 from server" in msg)
    return all(central_429(edge) for edge in edges)

def run(command, project, destination, sleep=time.sleep):
    diagnostic = project / "resolution-diagnostics.json"
    for attempt in (1, 2):
        diagnostic.unlink(missing_ok=True)
        log = destination / f"candidate-resolution-attempt-{attempt}.log"
        with log.open("w", encoding="utf-8") as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=False)
        print(log.read_text(encoding="utf-8", errors="replace"), flush=True)
        if diagnostic.is_file():
            data = diagnostic.read_bytes()
            (destination / f"candidate-resolution-diagnostics-attempt-{attempt}.json").write_bytes(data)
            try:
                report = json.loads(data)
            except (ValueError, UnicodeError):
                report = None
        else:
            report = None
        if result.returncode == 0:
            return 0
        if attempt == 2 or not retryable(report):
            return result.returncode
        print("Central HTTP 429 on every unresolved edge; one bounded retry after 60s.", flush=True)
        sleep(60)
    raise AssertionError("unreachable")

if __name__ == "__main__":
    project, destination = map(Path, sys.argv[1:3])
    raise SystemExit(run(sys.argv[3:], project, destination))
