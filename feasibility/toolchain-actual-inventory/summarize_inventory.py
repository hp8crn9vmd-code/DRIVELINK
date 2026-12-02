"""Summarize real configuration gaps; never interpret inventory success as build success."""
import json
import sys
from pathlib import Path

def summarize(report):
    if report.get("status")!="INVENTORIED_NOT_APPROVED":
        raise ValueError("incomplete inventory")
    rows=report["configurations"]
    names=[r["configuration"] for r in rows]
    if not rows or len(set(names))!=len(names):
        raise ValueError("missing or duplicate configurations")
    missing={}
    blocked=[]
    for row in rows:
        name=row["configuration"]
        if row["unresolved"] or row["outsideReviewedPins"] or row["error"]:
            blocked.append(name)
        for dep in row["unresolved"]:
            missing.setdefault(dep["requested"],set()).add(name)
        for coord in row["outsideReviewedPins"]:
            missing.setdefault(coord,set()).add(name)
    return {"status":"REVIEW_REQUIRED_NOT_APPROVED",
            "configuration_count":len(rows),"blocked_configurations":sorted(blocked),
            "requested_or_unreviewed":{k:sorted(v) for k,v in sorted(missing.items())},
            "errors":[{"configuration":r["configuration"],"error":r["error"]} for r in rows if r["error"]],
            "scope_limit":"Named resolvable configurations only; detached or task-created configurations may remain."}

if __name__=="__main__":
    source,out=map(Path,sys.argv[1:])
    result=summarize(json.loads(source.read_text()))
    out.write_text(json.dumps(result,indent=2)+"\n")
    print("Actual inventory summary:",result["configuration_count"],"configurations;",
          len(result["blocked_configurations"]),"blocked;",len(result["requested_or_unreviewed"]),"distinct unresolved/unreviewed requests")
