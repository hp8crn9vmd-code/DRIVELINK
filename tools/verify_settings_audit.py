"""Validate settings audit coverage and evidence; not Android runtime tests."""
import argparse
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
AREAS = {"storage", "ui", "capability", "application", "measurement"}
REVIEWS = {"direct-selected", "same-commit-as-desktop", "docs-only-excluded", "same-commit-as-carlife", "same-commit-as-carprojection", "release-selected"}

def key(r):
    return r["repository"], r["sha"], r.get("tag", "")

def validate(sources, audit):
    if audit.get("schema_version") != 1 or audit.get("scope") != "selected-static-settings-path-audit":
        raise ValueError("Wrong audit scope")
    expected = {key(r): r.get("visibility", "private") for r in sources["references"] + sources["release_references"]}
    rows = audit["records"]
    actual = {key(r): r["visibility"] for r in rows}
    if actual != expected or len(rows) != len(actual):
        raise ValueError("Coverage or visibility mismatch")
    pairs = {(r["repository"], r["sha"]): r for r in rows}
    for r in rows:
        if not SHA.fullmatch(r["sha"]) or r["review"] not in REVIEWS:
            raise ValueError("Invalid reference")
        if r["review"].startswith("same-commit-") and not any(
            other["sha"] == r["sha"] and other["review"] == "direct-selected"
            and other["repository"] != r["repository"] for other in rows
        ):
            raise ValueError("Missing matching reviewed commit")
    seen = set()
    reviewed = set()
    areas = set()
    for e in audit["evidence"]:
        k = (e["repository"], e["sha"], e["path"])
        if k in seen or k[:2] not in pairs or not SHA.fullmatch(e["blob_sha"]) or not e["observation"] or e["area"] not in AREAS:
            raise ValueError("Invalid evidence")
        if not e["path"] or e["path"].startswith("/") or ".." in e["path"].split("/"):
            raise ValueError("Invalid path")
        seen.add(k)
        reviewed.add(k[:2])
        areas.add(e["area"])
    for r in rows:
        if r["review"] in {"direct-selected", "release-selected"} and (r["repository"], r["sha"]) not in reviewed:
            raise ValueError("Missing evidence for reviewed reference")
    if areas != AREAS:
        raise ValueError("Missing audit area")
    ids = set()
    case_areas = set()
    for c in audit["cases"]:
        if not re.fullmatch(r"S[0-9]{2}", c["id"]) or c["id"] in ids or c["area"] not in AREAS or not c["scenario"] or not c["expected"] or c["status"] != "planned-not-executed":
            raise ValueError("Invalid or prematurely passed test case")
        ids.add(c["id"])
        case_areas.add(c["area"])
    if case_areas != AREAS:
        raise ValueError("Missing planned test area")
    return rows

def verify_tree(tree, evidence):
    if tree.get("truncated") is not False:
        raise ValueError("Truncated tree")
    blobs = {x["path"]: x["sha"] for x in tree["tree"] if x["type"] == "blob"}
    for e in evidence:
        if blobs.get(e["path"]) != e["blob_sha"]:
            raise ValueError("Evidence blob mismatch: " + e["path"])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", action="store_true")
    args = parser.parse_args()
    s = json.loads((ROOT / "references/sources.json").read_text())
    a = json.loads((ROOT / "references/settings-audit.json").read_text())
    rows = validate(s, a)
    print("Settings audit reference records:", len(rows))
    print("Pinned settings evidence records:", len(a["evidence"]))
    print("Planned device/implementation test cases:", len(a["cases"]))
    if args.remote:
        for r in rows:
            evidence = [e for e in a["evidence"] if (e["repository"], e["sha"]) == (r["repository"], r["sha"])]
            if not evidence:
                continue
            if r["visibility"] == "private":
                print("Private settings evidence requires authorized verification:", r["repository"], r["sha"])
                continue
            url = "https://api.github.com/repos/" + r["repository"] + "/git/trees/" + r["sha"] + "?recursive=1"
            req = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "DRIVELINK-settings-audit"})
            with urlopen(req, timeout=20) as response:
                verify_tree(json.load(response), evidence)
            print("Public settings evidence verified:", r["repository"], len(evidence))
    print("Static audit only; Settings runtime tests NOT RUN.")

if __name__ == "__main__":
    main()
