"""Query candidate selected metadata coordinates without running candidate code."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"android"))
from dependency_review import coordinate, osv_scan

def main():
    path,out=map(Path,sys.argv[1:])
    graph=json.loads(path.read_text())
    if graph.get("status")!="OBSERVED_NOT_APPROVED":
        raise ValueError("wrong graph status")
    items=graph["components"]
    if not isinstance(items,list) or not 0<len(items)<=2000 or len(items)!=len(set(items)):
        raise ValueError("invalid graph size or duplicates")
    required={"com.android.tools.build:gradle:9.3.1","org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.21"}
    if not required<=set(items):
        raise ValueError("expected selected versions missing")
    keys=sorted(coordinate(v) for v in items)
    report={"status":"NOT_APPROVED","advisory_status":"NOT_COMPLETED","components":len(keys)}
    out.write_text(json.dumps(report,indent=2)+"\n")
    found=osv_scan(keys)
    report.update(advisory_status="REVIEW_REQUIRED" if any(found.values()) else "NO_MATCHES_REPORTED",
                  flagged={":".join(k):v for k,v in found.items() if v})
    out.write_text(json.dumps(report,indent=2)+"\n")
    print("Candidate metadata coordinates:",len(keys),"Flagged:",len(report["flagged"]))
if __name__=="__main__":
    main()
