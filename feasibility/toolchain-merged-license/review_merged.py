"""License declaration and notice evidence for the merged candidate, not legal clearance."""
import collections
import hashlib
import json
import sys
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"feasibility/toolchain-full-trial"),str(ROOT/"feasibility/toolchain-license")]
from merge_stage import merge_prepare,merge_verify,DELTA_SMALL
from stage import SMALL_SHA,sha,read_metadata,bounded_read
from offline_license import load_pom,trace,notices
from verified_repository import relative

def selected_from(archive,expected):
    if sha(archive)!=expected:
        raise ValueError("observation archive digest mismatch")
    with zipfile.ZipFile(archive) as z:
        obs=json.loads(bounded_read(z,"coverage-observation.json"))
    if obs["status"]!="OBSERVED_NOT_APPROVED" or obs["failures"]:
        raise ValueError("incomplete observation")
    return {c for scope in obs["scopes"].values() for c in scope["components"]}

def collect(pins,maven,selected):
    poms={}
    jars=collections.defaultdict(list)
    all_coords={":".join(k[:3]) for k in pins}
    if not selected<=all_coords:
        raise ValueError("selected coordinates outside reviewed pins")
    for key,digest in sorted(pins.items()):
        path=maven/relative(key)
        if key[3].endswith(".pom"):
            if key[:3] in poms:
                raise ValueError("duplicate pinned POM")
            poms[key[:3]]=load_pom(path,key[:3],digest)
        elif key[3].endswith(".jar"):
            jars[key[:3]].append({"artifact":key[3],"notices":notices(path)})
    rows=[{"coordinate":":".join(key),"selected":":".join(key) in selected,
           "pom_license":trace(key,poms),"jars":jars[key]} for key in sorted({k[:3] for k in pins})]
    selected_rows=[r for r in rows if r["selected"]]
    counts=lambda items:dict(collections.Counter(r["pom_license"]["status"] for r in items))
    return {"status":"REVIEW_REQUIRED_NOT_APPROVED","pins":len(pins),"coordinates":len(rows),"selected":len(selected_rows),
            "pom_status_all":counts(rows),"pom_status_selected":counts(selected_rows),
            "jar_count":sum(len(r["jars"]) for r in rows),
            "jars_with_notice_entries":sum(bool(j["notices"]) for r in rows for j in r["jars"]),
            "records":rows}

def main():
    small,raw,delta_small,delta_raw,maven,trial,out=map(Path,sys.argv[1:])
    merge_prepare(small,raw,delta_small,delta_raw,maven,trial)
    selected=selected_from(small,SMALL_SHA)|selected_from(delta_small,DELTA_SMALL)
    pins=read_metadata(trial/"gradle/verification-metadata.xml")
    if len(pins)!=542 or len({k[:3] for k in pins})!=310 or len(selected)!=234:
        raise ValueError("merged license review scope changed")
    result=collect(pins,maven,selected)
    merge_verify(maven,trial)
    out.write_text(json.dumps(result,indent=2)+"\n")
    print("Merged license evidence:",json.dumps({k:v for k,v in result.items() if k!="records"},sort_keys=True))
if __name__=="__main__":
    main()
