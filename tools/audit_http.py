"""Bounded retries for public GitHub API reads; never convert failures to success."""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

def fetch_json(url):
    if not url.startswith("https://api.github.com/repos/"):
        raise ValueError("Unexpected API endpoint")
    request = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "DRIVELINK-source-audit"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                return json.load(response)
        except HTTPError as exc:
            limited = exc.code == 429 or (exc.code == 403 and (
                exc.headers.get("X-RateLimit-Remaining") == "0" or exc.headers.get("Retry-After") is not None))
            if attempt == 2 or not (limited or exc.code in (500, 502, 503, 504)):
                raise
            delay = 2 ** attempt
            retry = exc.headers.get("Retry-After")
            if retry is not None:
                if not retry.isdecimal() or int(retry) > 10:
                    raise
                delay = max(delay, int(retry))
            if limited and exc.headers.get("X-RateLimit-Remaining") == "0":
                reset = exc.headers.get("X-RateLimit-Reset", "")
                if not reset.isdecimal():
                    raise
                wait = int(reset) - time.time()
                if wait > 10:
                    raise
                delay = max(delay, wait + 1)
            if delay > 10:
                raise
            exc.close()
            time.sleep(delay)
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
