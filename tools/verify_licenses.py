"""Fail-closed audit inventory checks; not a legal compliance scanner."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
LICENSES = {
    "GPL-3.0 (version text; file-level designation pending)": "hold-copyleft",
    "Apache-2.0": "conditional-permissive",
    "MIT": "conditional-permissive",
    "NOASSERTION": "no-copy",
}

def key(item):
    return item["repository"], item["sha"], item.get("tag", "")

def validate(sources, audit):
    if audit.get("schema_version") != 1 or audit.get("product_license") != "undecided" or audit.get("policy") != "no-import-until-component-review":
        raise ValueError("Unexpected audit policy")
    expected = {key(r) for r in sources["references"] + sources["release_references"]}
    records = audit["records"]
    actual = {key(r) for r in records}
    if expected != actual or len(records) != len(actual):
        raise ValueError("Audit coverage mismatch or duplicate")
    for record in records:
        if not SHA.fullmatch(record["sha"]):
            raise ValueError("Invalid source SHA")
        license_id = record["license"]
        if license_id not in LICENSES or record["decision"] != LICENSES[license_id]:
            raise ValueError("Invalid license decision")
        if record.get("code_import_approved") is not False:
            raise ValueError("Import approval prohibited by audit policy")
        if license_id == "NOASSERTION":
            if record["license_path"] is not None or record["license_blob"] is not None:
                raise ValueError("Unknown license cannot assert evidence")
        elif record["license_path"] != "LICENSE" or not SHA.fullmatch(record["license_blob"] or ""):
            raise ValueError("Missing license evidence")
    return len(records)

def main():
    sources = json.loads((ROOT / "references/sources.json").read_text(encoding="utf-8"))
    audit = json.loads((ROOT / "references/licenses.json").read_text(encoding="utf-8"))
    print("License inventory records verified:", validate(sources, audit))
    print("No code imports approved; metadata check is not legal clearance.")

if __name__ == "__main__":
    main()
