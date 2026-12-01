"""Authenticated public pinned GitHub API requests; never follow redirects."""
import os
import re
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
    return build_opener(NoRedirect()).open(request,timeout=timeout)
