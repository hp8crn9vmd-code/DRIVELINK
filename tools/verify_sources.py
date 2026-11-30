"""Validate candidate reference manifest and optionally check immutable public GitHub commits."""
import argparse
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]

def validate(data):
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported manifest schema")
    if data.get("selection_status") not in {"pending-owner-confirmation", "confirmed"}:
        raise ValueError("Invalid selection status")
    refs = data.get("references")
    if not isinstance(refs, list) or not refs:
        raise ValueError("Missing references")
    seen = set()
    for ref in refs:
        repo = ref["repository"]
        if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo) or repo.lower() in seen:
            raise ValueError("Invalid or duplicate repository")
        seen.add(repo.lower())
        if ref.get("visibility") not in {"public", "private"}:
            raise ValueError("Invalid repository visibility")
        if not re.fullmatch(r"[0-9a-f]{40}", ref["sha"]):
            raise ValueError("Commit must be a full lowercase SHA")
        if not ref["branch"] or not ref["role"]:
            raise ValueError("Missing branch or role")
    for ref in refs:
        if ref.get('upstream') and ref['upstream'].lower() not in seen:
            raise ValueError('Unpinned fork parent')
    releases = data.get('release_references', [])
    for release in releases:
        if release['repository'].lower() not in seen or not release['tag']:
            raise ValueError('Invalid release repository or tag')
        if not re.fullmatch(r'[0-9a-f]{40}', release['sha']):
            raise ValueError('Invalid release commit SHA')
        if not re.fullmatch(r'[0-9a-f]{64}', release['sha256']) or release['size'] <= 0:
            raise ValueError('Invalid release asset digest or size')
    return refs

def verify_remote(ref):
    url = "https://api.github.com/repos/" + ref["repository"] + "/commits/" + ref["sha"]
    request = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "DRIVELINK-source-verifier"})
    with urlopen(request, timeout=20) as response:
        actual = json.load(response)["sha"]
    if actual != ref["sha"]:
        raise ValueError("Remote commit mismatch: " + ref["repository"])
    print("Verified remote:", ref["repository"], actual)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", action="store_true")
    args = parser.parse_args()
    data = json.loads((ROOT / "references/sources.json").read_text(encoding="utf-8"))
    refs = validate(data)
    print("Valid candidate pins:", len(refs))
    if args.remote:
        for ref in refs:
            if ref["visibility"] == "private":
                print("Private reference: remote CI check skipped; requires authorized independent verification:", ref["repository"])
                continue
            verify_remote(ref)
    print("Selection status:", data["selection_status"])
    print("Release metadata records:", len(data.get("release_references", [])))
    print("Private release metadata and binary bytes require separate verification; CI does not approve task 01.01.")

if __name__ == "__main__":
    main()
