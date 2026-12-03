"""Compare missing script classpath evidence without executing candidate plugins."""
import json
import sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[2]/"android"),str(Path(__file__).resolve().parents[1]/"toolchain-upgrade")]
from verify_dependency_coverage import read_metadata, verify_missing, safe_segment
from dependency_review import coordinate, osv_scan

ROOTS={"org.jetbrains.kotlin:kotlin-stdlib:2.3.20",
       "org.jetbrains.kotlin:kotlin-reflect:2.3.20",
       "org.jetbrains:annotations:13.0"}

def validate(observation,pins):
    items=observation["components"]
    if observation["status"]!="OBSERVED_NOT_APPROVED" or len(items)!=len(set(items)) or not ROOTS<=set(items) or len(items)>30:
        raise ValueError("unexpected missing-dependency graph")
    keys={coordinate(c) for c in items}
    if any(k[0] not in ("org.jetbrains.kotlin","org.jetbrains") for k in pins):
        raise ValueError("unexpected metadata group")
    seen=set()
    for row in observation["artifacts"]:
        key=(*coordinate(row["coordinate"]),safe_segment(row["name"]))
        if key in seen or key[:3] not in keys or pins.get(key)!=row["sha256"]:
            raise ValueError("artifact not covered by candidate metadata")
        seen.add(key)
    if not keys<={k[:3] for k in seen} or not keys<={k[:3] for k in pins}:
        raise ValueError("incomplete missing-dependency evidence")
    return sorted(pins.items())

def main():
    obs,xml,out=map(Path,sys.argv[1:])
    observation=json.loads(obs.read_text())
    pins=read_metadata(xml)
    entries=validate(observation,pins)
    result={"status":"NOT_APPROVED","matched":0,"total":len(entries),"components":observation["components"],
            "evidence":[],"advisory_status":"NOT_COMPLETED"}
    def save(): out.write_text(json.dumps(result,indent=2)+"\n")
    save()
    for key,digest in entries:
        result["evidence"].append(verify_missing(key,digest))
        result["matched"]+=1
        save()
    keys=sorted({k[:3] for k in pins})
    found=osv_scan(keys)
    result["flagged"]={":".join(k):v for k,v in found.items() if v}
    result["advisory_status"]="REVIEW_REQUIRED" if result["flagged"] else "NO_MATCHES_REPORTED"
    save()
    print("Missing dependency comparison:",result["matched"],"/",result["total"],"flagged:",len(result["flagged"]),"; NOT APPROVED")
    if result["flagged"]:
        raise SystemExit("Advisory review required")

if __name__=="__main__":
    main()
