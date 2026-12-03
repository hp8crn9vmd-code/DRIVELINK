"""Scan reachable HEAD history for the same five credential patterns.

Never print raw object content, commit messages, author names or paths.
No fetch, no rewrite, no scan of other refs or dangling objects.
"""
import json
import re
import subprocess
from pathlib import Path
from verify_repository_security import ROOT, MAX_BYTES, credential_findings

OID = re.compile(rb"[a-f0-9]{40}")
MAX_OBJECTS = 50000
MAX_TOTAL_BYTES = 256 * 1024 * 1024
BATCH = 32


def git(root, *args, data=None):
    p = subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                       input=data, capture_output=True, timeout=60)
    if p.returncode:
        raise ValueError("git command failed")
    return p.stdout


def scan(root=ROOT):
    root = Path(root)
    if git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("shallow history is incomplete")
    head = git(root, "rev-parse", "--verify", "HEAD").strip()
    if not OID.fullmatch(head):
        raise ValueError("unsupported HEAD object ID")
    ids = git(root, "rev-list", "--objects", "--no-object-names", head.decode("ascii")).splitlines()
    if not ids or len(ids) > MAX_OBJECTS or len(set(ids)) != len(ids) or any(not OID.fullmatch(i) for i in ids):
        raise ValueError("invalid or over-budget history object list")
    headers = git(root, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                  data=b"\n".join(ids)+b"\n").splitlines()
    if len(headers) != len(ids):
        raise ValueError("incomplete object inventory")
    targets = []
    trees = 0
    for oid, line in zip(ids, headers):
        fields = line.split()
        if len(fields) != 3 or fields[0] != oid or not fields[2].isdigit():
            raise ValueError("missing or invalid object")
        kind, size = fields[1], int(fields[2])
        if kind == b"tree":
            trees += 1
        elif kind in (b"blob", b"commit"):
            targets.append((oid, kind, size))
        else:
            raise ValueError("unsupported reachable object type")
    findings = []
    scanned = {"blob": 0, "commit": 0}
    skipped = 0
    total = 0
    ready = []
    for oid, kind, size in targets:
        if size > MAX_BYTES or total + size > MAX_TOTAL_BYTES:
            skipped += 1
            findings.append({"object": oid.decode("ascii"), "rule": "scan-budget-exceeded", "line": 0})
        else:
            ready.append((oid, kind, size))
            total += size
    for start in range(0, len(ready), BATCH):
        batch = ready[start:start+BATCH]
        data = git(root, "cat-file", "--batch", data=b"".join(x[0]+b"\n" for x in batch))
        offset = 0
        for oid, kind, size in batch:
            end = data.find(b"\n", offset)
            if end < 0 or data[offset:end] != b" ".join((oid, kind, str(size).encode("ascii"))):
                raise ValueError("object batch header mismatch")
            offset = end + 1
            payload = data[offset:offset+size]
            offset += size
            if len(payload) != size or data[offset:offset+1] != b"\n":
                raise ValueError("truncated object payload")
            offset += 1
            key = oid.decode("ascii")
            try:
                if b"\0" in payload:
                    raise UnicodeDecodeError("utf-8", payload, 0, 1, "binary")
                value = payload.decode("utf-8")
            except UnicodeDecodeError:
                skipped += 1
                findings.append({"object": key, "rule": "non-utf8-or-binary", "line": 0})
                continue
            scanned[kind.decode("ascii")] += 1
            for rule, line in credential_findings(value):
                findings.append({"object": key, "rule": rule, "line": line})
        if offset != len(data):
            raise ValueError("unexpected trailing batch data")
    if sum(scanned.values()) + skipped != len(targets):
        raise ValueError("incomplete history coverage")
    return {"scope": "HEAD_REACHABLE_BLOBS_AND_COMMITS_FIVE_PATTERNS",
            "head": head.decode("ascii"), "reachable_objects": len(ids),
            "trees_not_content_scanned": trees, "blob_objects_scanned": scanned["blob"],
            "commit_objects_scanned": scanned["commit"], "unscanned_objects": skipped,
            "finding_count": len(findings), "findings": findings,
            "all_refs_scanned": False, "all_secret_formats_covered": False,
            "release_approved": False}


if __name__ == "__main__":
    try:
        result = scan()
    except (ValueError, OSError, subprocess.TimeoutExpired):
        print(json.dumps({"scope": "HEAD_HISTORY_SCAN_INCOMPLETE", "release_approved": False}))
        raise SystemExit(1)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(1 if result["finding_count"] else 0)
