"""Verify full passive coverage; reuse known hashes and compare only new artifacts."""
import hashlib
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"android"),str(ROOT/"feasibility/toolchain-license"),str(ROOT/"feasibility/toolchain-upgrade")]
from verify_dependency_coverage import read_metadata, verify_missing, PIN, safe_segment
from dependency_review import coordinate, osv_scan
from review_poms import load_evidence

def roots_for(value):
    return coordinate(value.split("@")[0].rsplit(":",1)[0] if value.count(":")==3 else value)

def validate(spec,obs,pins,known):
    if spec["status"]!="UNAPPROVED_PASSIVE_COVERAGE" or obs["status"]!="OBSERVED_NOT_APPROVED" or obs["failures"]:
        raise ValueError("incomplete observation")
    if set(obs["scopes"])!=set(spec["scopes"]):
        raise ValueError("scope coverage mismatch")
    if not pins or len(pins)>2000:
        raise ValueError("unexpected pin count")
    for key,digest in pins.items():
        if key in known and known[key]!=digest:
            raise ValueError("known artifact changed: "+":".join(key))
    keys={k[:3] for k in pins}
    for name,scope in obs["scopes"].items():
        components=scope["components"]
        selected={coordinate(v) for v in components}
        if not selected or len(selected)!=len(components) or not selected<=keys:
            raise ValueError("incomplete scope components: "+name)
        # Explicit roots may be conflict-resolved to a different version in a combined scope.
        # Individual embedded scopes and all single-root scopes must retain exact versions.
        roots={roots_for(v) for v in spec["scopes"][name]}
        if len(roots)==1 and not roots<=selected:
            raise ValueError("single-root version changed: "+name)
        if not {k[:2] for k in roots}<={k[:2] for k in selected}:
            raise ValueError("root missing: "+name)
        seen=set()
        for row in scope["artifacts"]:
            key=(*coordinate(row["coordinate"]),safe_segment(row["name"]))
            if key in seen or key[:3] not in selected or pins.get(key)!=row["sha256"]:
                raise ValueError("unmatched artifact: "+name)
            seen.add(key)
        if not seen:
            raise ValueError("empty artifact scope: "+name)
    if "lintTools" in obs["scopes"]:
        required={"org.apache.httpcomponents:httpclient:4.5.14","org.apache.httpcomponents:httpmime:4.5.14"}
        actual=set(obs["scopes"]["lintTools"]["components"])
        if not required<=actual or any(c.startswith(("org.apache.httpcomponents:httpclient:","org.apache.httpcomponents:httpmime:")) and c not in required for c in actual):
            raise ValueError("patched HTTP versions not selected in lint")
    return sorted(pins.items())

def main():
    spec,obs,xml,prior,baseline,out=map(Path,sys.argv[1:])
    if hashlib.sha256(baseline.read_bytes()).hexdigest()!=PIN:
        raise ValueError("baseline digest mismatch")
    previous,_,_=load_evidence(prior)
    known=read_metadata(baseline)
    for key,digest in previous.items():
        if key in known and known[key]!=digest:
            raise ValueError("prior evidence disagrees with baseline")
        known[key]=digest
    pins=read_metadata(xml)
    observation=json.loads(obs.read_text())
    entries=validate(json.loads(spec.read_text()),observation,pins,known)
    report={"status":"NOT_APPROVED","total":len(entries),"known_matches":0,"new_matches":0,"new_evidence":[],
            "scope_counts":{k:len(v["components"]) for k,v in observation["scopes"].items()},
            "advisory_status":"NOT_COMPLETED"}
    def save(): out.write_text(json.dumps(report,indent=2)+"\n")
    save()
    for key,digest in entries:
        if known.get(key)==digest:
            report["known_matches"]+=1
        else:
            report["new_evidence"].append(verify_missing(key,digest))
            report["new_matches"]+=1
        save()
    advisories=osv_scan(sorted({k[:3] for k in pins}))
    report["flagged"]={":".join(k):v for k,v in advisories.items() if v}
    report["advisory_status"]="REVIEW_REQUIRED" if report["flagged"] else "NO_MATCHES_REPORTED"
    save()
    print("Coverage comparison:",report["known_matches"],"known +",report["new_matches"],"new /",report["total"],"flagged:",len(report["flagged"]),"; NOT APPROVED")
    if report["flagged"]:
        raise SystemExit("Unresolved advisories; do not publish candidate repository")

if __name__=="__main__":
    main()
