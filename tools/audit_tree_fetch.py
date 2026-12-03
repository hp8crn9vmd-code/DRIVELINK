"""Share validated immutable public tree responses only within a single CI job."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from audit_http import public_request, open_pinned as urlopen

MAX_BYTES = 8 * 1024 * 1024
MAX_ENTRIES = 100000
SHA = re.compile(r"[0-9a-f]{40}")
MODE_TYPES = {"040000": "tree", "100644": "blob", "100755": "blob",
              "120000": "blob", "160000": "commit"}


def _read_json(stream):
    data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("GitHub tree exceeds byte budget")
    return json.loads(data)


def _validate(tree):
    if (not isinstance(tree, dict) or tree.get("truncated") is not False
            or not isinstance(tree.get("sha"), str) or not SHA.fullmatch(tree["sha"])
            or not isinstance(tree.get("tree"), list)):
        raise ValueError("Invalid or truncated GitHub tree")
    if len(tree["tree"]) > MAX_ENTRIES:
        raise ValueError("GitHub tree exceeds entry budget")
    seen = set()
    for row in tree["tree"]:
        if not isinstance(row, dict):
            raise ValueError("Invalid tree entry")
        path, mode, kind, sha = (row.get(k) for k in ("path", "mode", "type", "sha"))
        if (not isinstance(path, str) or any(p in ("", ".", "..") for p in path.split("/"))
                or "\0" in path or path in seen
                or not isinstance(mode, str) or mode not in MODE_TYPES or MODE_TYPES[mode] != kind
                or not isinstance(sha, str) or not SHA.fullmatch(sha)):
            raise ValueError("Invalid or duplicate tree entry")
        seen.add(path)
    return tree


def fetch_public_tree(row):
    repo, sha = row["repository"], row["sha"]
    if (row.get("visibility") != "public"
            or not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo)
            or any(p in (".", "..") for p in repo.split("/"))
            or not SHA.fullmatch(sha)):
        raise ValueError("Expected pinned public reference")
    url = f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1"
    cache_dir = os.environ.get("DRIVELINK_JOB_TREE_CACHE")
    path = None
    if cache_dir:
        root = Path(cache_dir)
        root.mkdir(parents=True, exist_ok=True)
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Unsafe tree cache directory")
        path = root / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        if path.is_symlink():
            raise ValueError("Unsafe tree cache entry")
        if path.exists():
            if not path.is_file():
                raise ValueError("Invalid tree cache entry")
            with path.open("rb") as stream:
                cached = _read_json(stream)
            if not isinstance(cached, dict) or cached.get("url") != url:
                raise ValueError("Tree cache request mismatch")
            return _validate(cached.get("tree"))
    request = public_request(url)
    with urlopen(request, timeout=20) as response:
        tree = _validate(_read_json(response))
    if path is not None:
        # The envelope prevents accidental cross-request reuse; it does not
        # authenticate a hostile cache writer. CI uses a fresh job-local dir.
        data = json.dumps({"url": url, "tree": tree}, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")
        if len(data) > MAX_BYTES:
            raise ValueError("Tree cache exceeds byte budget")
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(data)
            tmp.replace(path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
    return tree
