"""Authenticated public pinned GitHub API requests; never follow redirects."""
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPRedirectHandler, build_opener

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def public_request(url):
    if not re.fullmatch(r"https://api\.github\.com/repos/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/(?:commits/[0-9a-f]{40}|git/trees/[0-9a-f]{40}\?recursive=1)",url):
        raise ValueError("invalid pinned public API URL")
    headers={"Accept":"application/vnd.github+json","User-Agent":"DRIVELINK-source-audit"}
    token=os.environ.get("DRIVELINK_AUDIT_TOKEN")
    if token:
        headers["Authorization"]="Bearer "+token
    return Request(url,headers=headers)

def open_pinned(request,timeout=20):
    opener=build_opener(NoRedirect())
    for attempt in range(3):
        try:
            return opener.open(request,timeout=timeout)
        except HTTPError as error:
            try:
                limited = error.code == 429 or (error.code == 403 and (error.headers.get('X-RateLimit-Remaining') == '0' or error.headers.get('Retry-After') is not None))
                if attempt == 2 or not (limited or error.code in (500,502,503,504)):
                    raise
                delay = 2**attempt
                retry = error.headers.get('Retry-After')
                if retry is not None:
                    if not re.fullmatch(r'[0-9]{1,10}',retry) or int(retry)>10:
                        raise
                    delay=max(delay,int(retry))
                if limited and error.headers.get('X-RateLimit-Remaining') == '0':
                    reset=error.headers.get('X-RateLimit-Reset','')
                    if not re.fullmatch(r'[0-9]{1,12}',reset):
                        raise
                    delay=max(delay,int(reset)-time.time()+1)
                if delay>10:
                    raise
            finally:
                error.close()
            time.sleep(delay)
        except (URLError, TimeoutError):
            if attempt==2:
                raise
            time.sleep(2**attempt)
