"""Share successful immutable public tree responses only within a single CI job."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

def _validate(tree):
    if not isinstance(tree, dict) or tree.get("truncated") is not False or not isinstance(tree.get("tree"), list):
        raise ValueError("Invalid or truncated GitHub tree")
    return tree

def fetch_public_tree(row):
    repo, sha = row["repository"], row["sha"]
    if row.get("visibility") != "public" or not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Expected pinned public reference")
    url = f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1"
    cache_dir = os.environ.get("DRIVELINK_JOB_TREE_CACHE")
    path = None
    if cache_dir:
        root = Path(cache_dir)
        root.mkdir(parents=True, exist_ok=True)
        path = root / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        if path.is_file():
            return _validate(json.loads(path.read_text(encoding="utf-8")))
    request = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "DRIVELINK-source-audit"})
    with urlopen(request, timeout=20) as response:
        tree = _validate(json.load(response))
    if path is not None:
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                json.dump(tree, stream)
            tmp.replace(path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    return tree
