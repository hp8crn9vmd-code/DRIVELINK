"""Check consolidated phase-01 evidence without asserting runtime feasibility."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
REPORTS = ["SOURCE_AUDIT.md","LICENSE_AUDIT.md","SOURCE_ARCHITECTURE_AUDIT.md","DEPENDENCY_AUDIT.md","USB_CONNECTION_AUDIT.md","MEDIA_DISPLAY_AUDIT.md","SETTINGS_AUDIT.md"]
MANIFESTS = ["sources","licenses","architecture","dependencies","usb-audit","media-audit","settings-audit"]

def blob(path):
    data = path.read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def validate(audit, root=ROOT):
    if audit.get("schema_version") != 1 or audit.get("scope") != "phase-01-static-diagnostic-consolidation" or not SHA.fullmatch(audit["baseline_commit"]):
        raise ValueError("Invalid consolidation scope")
    if audit.get("feasibility_status") != "not-proven" or audit.get("imports_approved") is not False or audit.get("hardware_tests_executed") is not False:
        raise ValueError("Premature feasibility/import/runtime claim")
    tasks = audit["tasks"]
    if len(tasks) != 7:
        raise ValueError("Missing audit tasks")
    total_evidence = total_cases = 0
    for i, task in enumerate(tasks):
        if (task["task"], task["report"], task["manifest"]) != (f"01.0{i+1}", REPORTS[i], f"references/{MANIFESTS[i]}.json"):
            raise ValueError("Incorrect task evidence path")
        for name in ("report", "manifest"):
            if blob(root / task[name]) != task[name+"_blob"]:
                raise ValueError("Baseline blob mismatch: " + task[name])
        source = json.loads((root / task["manifest"]).read_text(encoding="utf-8"))
        records = len(source["references"])+len(source["release_references"]) if i == 0 else len(source["records"])
        evidence = len(source.get("evidence", []))
        cases = source.get("cases", [])
        if records != 15 or (task["records"],task["evidence"],task["planned_cases"]) != (records,evidence,len(cases)):
            raise ValueError("Incorrect audit counts")
        if any(c["status"] != "planned-not-executed" for c in cases):
            raise ValueError("Unexpected runtime test claim")
        total_evidence += evidence
        total_cases += len(cases)
    counts = {}
    for r in json.loads((root / tasks[1]["manifest"]).read_text())["records"]:
        counts[r["decision"]] = counts.get(r["decision"], 0) + 1
    if audit["totals"] != {"snapshots":15,"evidence_occurrences":total_evidence,"planned_cases":total_cases,"license_decisions":counts}:
        raise ValueError("Incorrect totals")
    risks = audit["risks"]
    if {r["id"] for r in risks} != {f"R{i:02}" for i in range(1,13)} or len(risks) != 12:
        raise ValueError("Risk coverage mismatch")
    for r in risks:
        if r["severity"] not in {"critical","high","medium"} or r["status"] != "open" or not r["risk"] or not r["gate"] or not r["stop_rule"] or not r["source_tasks"] or not set(r["source_tasks"]) <= {t["task"] for t in tasks}:
            raise ValueError("Invalid risk")
    gates = audit["feasibility_gates"]
    if len(gates) != 8 or {g["id"] for g in gates} != {f"F{i:02}" for i in range(1,9)}:
        raise ValueError("Missing feasibility gate")
    if any(g["status"] != "not-executed" or not g["name"] or not g["acceptance"] for g in gates):
        raise ValueError("Premature gate result")
    return audit["totals"]

def main():
    audit = json.loads((ROOT / "references/phase-01-diagnostics.json").read_text())
    print("Consolidated audit totals:", validate(audit))
    print("Open risks:", len(audit["risks"]))
    print("Feasibility gates not executed:", len(audit["feasibility_gates"]))
    print("Phase 02 feasibility NOT PROVEN; no hardware test claimed.")

if __name__ == "__main__":
    main()
