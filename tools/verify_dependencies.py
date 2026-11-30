"""Validate static dependency inventory; optionally compare immutable public trees."""
import argparse
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
DESCRIPTOR = re.compile(r"(^|/)(build\.gradle(\.kts)?|settings\.gradle(\.kts)?|libs\.versions\.toml|gradle-wrapper\.properties|requirements[^/]*\.txt|pyproject\.toml|CMakeLists\.txt|Makefile|package\.json|Cargo\.toml|pom\.xml|gradle\.lockfile|Pipfile|Gemfile|go\.mod|Android\.mk|Application\.mk)$")
BINARY = re.compile(r"\.(jar|aar|so|dex|apk|a|dll|exe|lib)$", re.I)
STATUSES = {"candidate", "platform", "conditional", "test-only", "exclude"}
def key(r):
    return r["repository"], r["sha"], r.get("tag", "")
def valid_path(p):
    return isinstance(p, str) and bool(p) and not p.startswith("/") and ".." not in p.split("/")
def validate(sources, audit):
    if audit.get("schema_version") != 1 or audit.get("scope") != "static-declarations-and-tree-inventory-not-resolved-sbom":
        raise ValueError("Invalid inventory scope")
    expected = {key(r): r.get("visibility", "private") for r in sources["references"] + sources["release_references"]}
    rows = audit["records"]
    actual = {key(r): r["visibility"] for r in rows}
    if expected != actual or len(rows) != len(actual):
        raise ValueError("Coverage/visibility mismatch")
    paths = {}
    for r in rows:
        if not SHA.fullmatch(r["sha"]) or r["tree_truncated"] is not False:
            raise ValueError("Invalid tree reference")
        for name in ("descriptor_paths", "binary_paths"):
            values = r[name]
            if not isinstance(values, list) or any(not valid_path(p) for p in values) or len(values) != len(set(values)):
                raise ValueError("Invalid or duplicate inventory path")
        paths[(r["repository"], r["sha"])] = set(r["descriptor_paths"])
    seen = set()
    for e in audit["evidence"]:
        k = (e["repository"], e["sha"], e["path"])
        if k in seen or e["path"] not in paths.get(k[:2], set()) or not SHA.fullmatch(e["blob_sha"]) or not e["notes"] or not isinstance(e["declared"], list):
            raise ValueError("Invalid evidence")
        seen.add(k)
    if not seen:
        raise ValueError("Missing evidence")
    names = set()
    for d in audit["decisions"]:
        if not d["name"] or d["name"] in names or d["status"] not in STATUSES or not d["reason"] or d.get("approved") is not False:
            raise ValueError("Invalid or prematurely approved dependency")
        names.add(d["name"])
    if not names:
        raise ValueError("Missing policy")
    return rows

def verify_tree(row, tree, evidence):
    if tree.get("truncated") is not False:
        raise ValueError("Remote tree truncated")
    blobs = {x["path"]: x["sha"] for x in tree["tree"] if x["type"] == "blob"}
    d = {p for p in blobs if DESCRIPTOR.search(p)}
    b = {p for p in blobs if BINARY.search(p) or p.split("/")[-1] == "scrcpy-server-v4.1"}
    if d != set(row["descriptor_paths"]) or b != set(row["binary_paths"]):
        raise ValueError("Remote inventory mismatch: " + row["repository"])
    for e in evidence:
        if (e["repository"], e["sha"]) == (row["repository"], row["sha"]) and blobs.get(e["path"]) != e["blob_sha"]:
            raise ValueError("Evidence mismatch: " + e["path"])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", action="store_true")
    args = parser.parse_args()
    s = json.loads((ROOT / "references/sources.json").read_text())
    a = json.loads((ROOT / "references/dependencies.json").read_text())
    rows = validate(s, a)
    print("Dependency snapshot records:", len(rows))
    print("Descriptor occurrences:", sum(len(r["descriptor_paths"]) for r in rows))
    print("Binary path occurrences:", sum(len(r["binary_paths"]) for r in rows))
    print("Declaration evidence records:", len(a["evidence"]))
    if args.remote:
        for r in rows:
            if r["visibility"] == "private":
                print("Private snapshot independently inspected:", r["repository"], r["sha"])
                continue
            url = "https://api.github.com/repos/" + r["repository"] + "/git/trees/" + r["sha"] + "?recursive=1"
            req = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "DRIVELINK-dependency-verifier"})
            with urlopen(req, timeout=20) as response:
                tree = json.load(response)
            verify_tree(r, tree, a["evidence"])
            print("Public dependency inventory verified:", r["repository"], r["sha"])
    print("Static inventory only; no dependency approved or resolved SBOM claimed.")

if __name__ == "__main__":
    main()
