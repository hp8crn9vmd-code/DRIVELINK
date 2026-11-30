"""Check structural audit coverage and optionally re-enumerate public pinned trees."""
import argparse
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
EXT = {"kt", "java", "cpp", "cc", "c", "h", "hpp", "proto", "py", "rs", "go"}
def key(r):
    return r["repository"], r["sha"], r.get("tag", "")

def validate(sources, audit):
    if audit.get("schema_version") != 1 or audit.get("scope") != "complete-recursive-tree-inventory-and-selected-architecture-evidence" or set(audit["source_extensions"]) != EXT:
        raise ValueError("Invalid audit schema or scope")
    expected = {key(r): r.get("visibility", "private") for r in sources["references"] + sources["release_references"]}
    rows = audit["records"]
    actual = {key(r): r["visibility"] for r in rows}
    if expected != actual or len(rows) != len(actual):
        raise ValueError("Snapshot coverage or visibility mismatch")
    for r in rows:
        if not SHA.fullmatch(r["sha"]) or r["tree_truncated"] is not False or not r["family"]:
            raise ValueError("Invalid snapshot")
        counts = [r["source_extension_files"], r["files"], r["entries"]]
        if any(type(c) is not int or c < 0 for c in counts) or counts != sorted(counts):
            raise ValueError("Invalid tree counts")
    pairs = {(r["repository"], r["sha"]) for r in rows}
    seen = set()
    for e in audit["evidence"]:
        k = (e["repository"], e["sha"], e["path"])
        if k in seen or k[:2] not in pairs or not SHA.fullmatch(e["blob_sha"]) or not e["observation"]:
            raise ValueError("Unpinned or duplicate evidence")
        if not e["path"] or e["path"].startswith("/") or ".." in e["path"].split("/"):
            raise ValueError("Invalid evidence path")
        seen.add(k)
    if not seen:
        raise ValueError("Missing evidence")
    return rows

def fetch_tree(r):
    url = "https://api.github.com/repos/" + r["repository"] + "/git/trees/" + r["sha"] + "?recursive=1"
    req = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "DRIVELINK-architecture-verifier"})
    with urlopen(req, timeout=20) as response:
        return json.load(response)

def verify_tree(r, tree, evidence):
    if tree.get("truncated") is not False:
        raise ValueError("Remote tree truncated")
    entries = tree["tree"]
    files = [x for x in entries if x["type"] == "blob"]
    code = [x for x in files if Path(x["path"]).suffix.lower().lstrip(".") in EXT]
    if (len(entries), len(files), len(code)) != (r["entries"], r["files"], r["source_extension_files"]):
        raise ValueError("Remote tree counts differ: " + r["repository"])
    blobs = {x["path"]: x["sha"] for x in files}
    for e in evidence:
        if (e["repository"], e["sha"]) == (r["repository"], r["sha"]) and blobs.get(e["path"]) != e["blob_sha"]:
            raise ValueError("Evidence blob mismatch: " + e["path"])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", action="store_true")
    args = parser.parse_args()
    sources = json.loads((ROOT / "references/sources.json").read_text(encoding="utf-8"))
    audit = json.loads((ROOT / "references/architecture.json").read_text(encoding="utf-8"))
    rows = validate(sources, audit)
    print("Structural snapshot records:", len(rows))
    print("Pinned evidence records:", len(audit["evidence"]))
    if args.remote:
        for r in rows:
            if r["visibility"] == "private":
                print("Private snapshot checked separately:", r["repository"], r["sha"])
                continue
            verify_tree(r, fetch_tree(r), audit["evidence"])
            print("Public tree verified:", r["repository"], r["sha"])
    print("Structural evidence only; no runtime compatibility claim.")

if __name__ == "__main__":
    main()
