"""Independent candidate artifact comparison; observed hashes are NOT approved pins."""
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"android"))
from verify_dependency_coverage import read_metadata, verify_missing, safe_segment
from dependency_review import coordinate
EXPECTED="433bc4275426c212157df136f520bdd2bf10d009f605c485eca761abfedd68cd"

def validate(graph, records, metadata):
    items=graph["components"]
    if graph.get("status")!="OBSERVED_NOT_APPROVED" or len(items)!=112 or len(set(items))!=112:
        raise ValueError("unexpected candidate graph")
    if hashlib.sha256(("\n".join(sorted(items))+"\n").encode()).hexdigest()!=EXPECTED:
        raise ValueError("candidate component graph changed; re-review required")
    keys={coordinate(v) for v in items}
    seen=set()
    for row in records:
        key=(*coordinate(row["coordinate"]),safe_segment(row["name"]))
        if key in seen or key[:3] not in keys or metadata.get(key)!=row["sha256"]:
            raise ValueError("artifact not covered by observed metadata")
        seen.add(key)
    if not seen or not keys<={k[:3] for k in metadata}:
        raise ValueError("incomplete candidate coverage")
    # Metadata may contain parent POMs or BOMs not selected as runtime components.
    return sorted(metadata.items())

def main():
    graph,records,xml,out=map(Path,sys.argv[1:])
    metadata=read_metadata(xml)
    entries=validate(json.loads(graph.read_text()),json.loads(records.read_text()),metadata)
    report={"status":"NOT_APPROVED","total":len(entries),"matched":0,"evidence":[]}
    out.write_text(json.dumps(report,indent=2)+"\n")
    for key,digest in entries:
        evidence=verify_missing(key,digest)
        report["evidence"].append(evidence)
        report["matched"]+=1
        out.write_text(json.dumps(report,indent=2)+"\n")
    report["comparison"]="MATCHED_INDEPENDENT_DOWNLOADS"
    out.write_text(json.dumps(report,indent=2)+"\n")
    print("Candidate independent artifact matches:",report["matched"],"/",report["total"],"; NOT APPROVED")
if __name__=="__main__":
    main()
